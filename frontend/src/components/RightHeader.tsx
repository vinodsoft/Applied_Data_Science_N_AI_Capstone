import { useCallback, useEffect, useRef, useState } from "react";
import LegalReasoningPopover, { type Message } from "./LegalReasoningPopover";
import { ComplianceReportDialog } from "./ComplianceReportDialog";
import { Button } from "@/components/ui/button";
import { Sparkles, Square } from "lucide-react";
import { FileService } from "@/services/FileService";
import type { CitationPayload } from "@/services/FileService";
import { parseCitationPayload } from "@/services/FileService";
import { parseComplianceReport, type ComplianceReport } from "@/lib/utils.ts";

interface RightHeaderProps {
  selectedDocumentId: string | null;
  onCounterChange: (counter: Counter) => void;
  onCitation: (message: CitationPayload) => void;
  onAnalysisStart: () => void;
  onRegisterAnalysisCancel: (cancel: () => void) => void;
  onRegisterSelectionReset: (reset: () => void) => void;
}

export type Counter = "all" | "highRisk" | "medium" | "low" | "none";

interface CitationCounts {
  all: number;
  highRisk: number;
  medium: number;
  low: number;
  none: number;
}

const getCitationMessage = (text: string): CitationPayload | null => {
  const citationenc: Record<string, unknown> | null = parseCitationPayload(text);
  if (citationenc) {
    const message = citationenc.message && typeof citationenc.message === "object"
      ? citationenc.message as CitationPayload
      : null;
    return message;
  }
  return null;
}

const getCitationSeverity = (citation: CitationPayload): "high" | "medium" | "low" | "none" | null => {
  if(citation) {
    const severity = citation?.severity || null;
    if(severity) {
      return severity === "high" || severity === "medium" || severity === "low" || severity === "none"
        ? severity
        : null;
    }
  }
  return null;
};

export function RightHeader({ selectedDocumentId, onCounterChange, onCitation, onAnalysisStart, onRegisterAnalysisCancel, onRegisterSelectionReset }: RightHeaderProps) {
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [selectedCounter, setSelectedCounter] = useState<Counter>("all");
  const [messages, setMessages] = useState<Message[]>([]);
  const [citationCounts, setCitationCounts] = useState<CitationCounts>({ all: 0, highRisk: 0, medium: 0, low: 0, none: 0 });
  const [report, setReport] = useState<ComplianceReport | null>(null);
  const [isReportOpen, setIsReportOpen] = useState(false);
  const [burstCounters, setBurstCounters] = useState<Record<Counter, number>>({
    all: 0,
    highRisk: 0,
    medium: 0,
    low: 0,
    none: 0,
  });
  const citationIdsRef = useRef(new Set<string | number>());
  const analyzeAbortControllerRef = useRef<AbortController | null>(null);
  const isInProcess = Boolean(selectedDocumentId) && isAnalyzing;
  const counts = citationCounts;

  const handleStopAnalyze = useCallback(async () => {
    const abortController = analyzeAbortControllerRef.current;
    if (!selectedDocumentId || !abortController || abortController.signal.aborted) {
      return;
    }

    abortController.abort();

    try {
      await FileService.stopActivity({
        document_id: selectedDocumentId,
        activity: "analyse",
      });
    } catch (error) {
      console.error("Failed to stop analysis", error);
    }
  }, [selectedDocumentId]);

  useEffect(() => {
    onRegisterAnalysisCancel(() => {
      void handleStopAnalyze();
    });
    return () => onRegisterAnalysisCancel(() => {});
  }, [handleStopAnalyze, onRegisterAnalysisCancel]);

  const resetMatrixCounters = useCallback(() => {
    citationIdsRef.current.clear();
    setCitationCounts({ all: 0, highRisk: 0, medium: 0, low: 0, none: 0 });
    setBurstCounters({ all: 0, highRisk: 0, medium: 0, low: 0, none: 0 });
    setSelectedCounter("all");
    onCounterChange("all");
  }, [onCounterChange]);

  useEffect(() => {
    onRegisterSelectionReset(resetMatrixCounters);
    return () => onRegisterSelectionReset(() => {});
  }, [onRegisterSelectionReset, resetMatrixCounters]);

  const handleAnalyze = async () => {
    if (!selectedDocumentId) {
      return;
    }

    setMessages([]);
    onAnalysisStart();
    citationIdsRef.current.clear();
    setCitationCounts({ all: 0, highRisk: 0, medium: 0, low: 0, none: 0 });
    setBurstCounters({ all: 0, highRisk: 0, medium: 0, low: 0, none: 0 });
    setSelectedCounter("all");
    onCounterChange("all");
    setIsAnalyzing(true);
    const abortController = new AbortController();
    analyzeAbortControllerRef.current = abortController;

    try {
      await FileService.analyzeDocumentStream(
        selectedDocumentId,
        (streamMessage) => {
          console.log('analyzeDocumentStream streamMessage.......', streamMessage);
          if (streamMessage.type === "complete") {
            const complianceReport = parseComplianceReport(streamMessage.text);
            if (complianceReport) {
              setReport(complianceReport);
              setIsReportOpen(true);
              return;
            }
          }

          if (streamMessage.type === "citation") {
            if (citationIdsRef.current.has(streamMessage.id)) {
              return;
            }
            citationIdsRef.current.add(streamMessage.id);
            const citation = getCitationMessage(streamMessage.text);
            if(citation) {
              const severity = getCitationSeverity(citation);
              console.log('severity', severity);
              if (severity) {
                setCitationCounts((previous) => ({
                  ...previous,
                  all: previous.all + 1,
                  highRisk: previous.highRisk + (severity === "high" ? 1 : 0),
                  medium: previous.medium + (severity === "medium" ? 1 : 0),
                  low: previous.low + (severity === "low" ? 1 : 0),
                  none: previous.none + (severity === "none" ? 1 : 0),
                }));
                setBurstCounters((current) => {
                  const severityCounter: Counter = severity === "high"
                    ? "highRisk"
                    : severity;
                  return {
                    ...current,
                    all: current.all + 1,
                    [severityCounter]: current[severityCounter] + 1,
                  };
                });
              }
              onCitation(citation);
            }
            return;
          }

          const nextMessage: Message = {
            id: streamMessage.id,
            time: streamMessage.time,
            text: streamMessage.text,
            type: streamMessage.type,
          };
          
          setMessages((prev) =>
            prev.some((m) => m.id === nextMessage.id)
              ? prev
              : [nextMessage, ...prev],
          );
        },
        abortController.signal,
      );
    } catch (error) {
      if (abortController.signal.aborted) {
        setMessages((prev) => [
          {
            id: `analyze-stopped-${Date.now()}`,
            time: new Date().toLocaleTimeString("en-GB", { hour12: false }),
            text: "Analysis stopped.",
            type: "success",
          },
          ...prev,
        ]);
      } else {
        setMessages((prev) => [
          {
            id: `analyze-error-${Date.now()}`,
            time: new Date().toLocaleTimeString("en-GB", { hour12: false }),
            text: "Failed to stream analysis results.",
            type: "error",
          },
          ...prev,
        ]);
        console.error("Failed to analyze document", error);
      }
    } finally {
      if (analyzeAbortControllerRef.current === abortController) {
        analyzeAbortControllerRef.current = null;
      }
      setIsAnalyzing(false);
      setMessages([]);
    }
  };

  return (
    <div>
      <div className="h-12 px-5 py-2.5 bg-white/95 text-white flex items-center justify-between border-b border-slate-200 shadow-sm shrink-0">
        <div className="flex items-center space-x-2.5">
          <LegalReasoningPopover
            messages={messages}
            isProcessing={isInProcess}
          />
        </div>
        <div className="flex items-center space-x-2">
          {isAnalyzing ? (
            <Button
              type="button"
              variant="destructive"
              className="cursor-pointer"
              onClick={handleStopAnalyze}
            >
              <Square size={16} /> <span className="text-xs">Stop</span>
            </Button>
          ) : (
            <Button
              type="button"
              className="cursor-pointer"
              disabled={!selectedDocumentId}
              onClick={handleAnalyze}
            >
              <Sparkles size={16} />
              <span className="text-xs">Run</span>
            </Button>
          )}
        </div>
      </div>

      <div className="h-12 bg-white border-b border-slate-200 px-2 flex items-center justify-between shrink-0 sm:px-6">
        <div className="hidden items-center space-x-3 sm:flex">
          <span className="text-xs font-bold tracking-wider text-slate-900">
            Compliance Matrix
          </span>
        </div>

        <div className="min-w-0 flex-1 overflow-x-auto flex items-center space-x-1.5 text-xs lg:justify-end">
          <button
            type="button"
            disabled={counts.all === 0}
            onClick={() => {
              setSelectedCounter("all");
              onCounterChange("all");
            }}
            className={`shrink-0 whitespace-nowrap px-2.5 py-1 rounded-md font-semibold ${
              counts.all === 0
                ? "bg-slate-100 text-slate-400 cursor-not-allowed"
                : selectedCounter === "all"
                  ? "bg-slate-900 text-white shadow-xs"
                  : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            All ({counts.all})
            {burstCounters.all > 0 && (
              <span key={burstCounters.all} className="counter-burst" aria-hidden="true">
                {Array.from({ length: 10 }, (_, index) => <i key={index} style={{ "--spark-index": index } as React.CSSProperties} />)}
              </span>
            )}
          </button>
          <button
            type="button"
            disabled={counts.highRisk === 0}
            onClick={() => {
              setSelectedCounter("highRisk");
              onCounterChange("highRisk");
            }}
            className={`shrink-0 whitespace-nowrap px-2.5 py-1 rounded-md font-medium ${
              counts.highRisk === 0
                ? "text-slate-400 cursor-not-allowed"
                : selectedCounter === "highRisk"
                  ? "bg-slate-900 text-white shadow-xs"
                  : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            High Risk ({counts.highRisk})
            {burstCounters.highRisk > 0 && (
              <span key={burstCounters.highRisk} className="counter-burst" aria-hidden="true">
                {Array.from({ length: 10 }, (_, index) => <i key={index} style={{ "--spark-index": index } as React.CSSProperties} />)}
              </span>
            )}
          </button>
          <button
            type="button"
            disabled={counts.medium === 0}
            onClick={() => {
              setSelectedCounter("medium");
              onCounterChange("medium");
            }}
            className={`shrink-0 whitespace-nowrap px-2.5 py-1 rounded-md font-medium ${
              counts.medium === 0
                ? "text-slate-400 cursor-not-allowed"
                : selectedCounter === "medium"
                  ? "bg-slate-900 text-white shadow-xs"
                  : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            Medium ({counts.medium})
            {burstCounters.medium > 0 && (
              <span key={burstCounters.medium} className="counter-burst" aria-hidden="true">
                {Array.from({ length: 10 }, (_, index) => <i key={index} style={{ "--spark-index": index } as React.CSSProperties} />)}
              </span>
            )}
          </button>
          <button
            type="button"
            disabled={counts.low === 0}
            onClick={() => {
              setSelectedCounter("low");
              onCounterChange("low");
            }}
            className={`shrink-0 whitespace-nowrap px-2.5 py-1 rounded-md font-medium ${
              counts.low === 0
                ? "text-slate-400 cursor-not-allowed"
                : selectedCounter === "low"
                  ? "bg-slate-900 text-white shadow-xs"
                  : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            Low ({counts.low})
            {burstCounters.low > 0 && (
              <span key={burstCounters.low} className="counter-burst" aria-hidden="true">
                {Array.from({ length: 10 }, (_, index) => <i key={index} style={{ "--spark-index": index } as React.CSSProperties} />)}
              </span>
            )}
          </button>
          <button
            type="button"
            disabled={counts.none === 0}
            onClick={() => {
              setSelectedCounter("none");
              onCounterChange("none");
            }}
            className={`shrink-0 whitespace-nowrap px-2.5 py-1 rounded-md font-medium ${
              counts.none === 0
                ? "text-slate-400 cursor-not-allowed"
                : selectedCounter === "none"
                  ? "bg-slate-900 text-white shadow-xs"
                  : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            No Risk ({counts.none})
            {burstCounters.none > 0 && (
              <span key={burstCounters.none} className="counter-burst" aria-hidden="true">
                {Array.from({ length: 10 }, (_, index) => <i key={index} style={{ "--spark-index": index } as React.CSSProperties} />)}
              </span>
            )}
          </button>
        </div>
      </div>

      <ComplianceReportDialog
        open={isReportOpen}
        report={report}
        onOpenChange={setIsReportOpen}
      />
    </div>
  );
}
