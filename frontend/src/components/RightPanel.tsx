import { useMemo } from 'react';
import { FileSearchIcon, CircleAlertIcon, ShieldCheck, Link } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { Badge } from '@/components/ui/badge';
import type { Counter } from './RightHeader';
import type { CitationPayload } from '@/services/FileService';
import { SelectedPatch } from './SelectedPatch';
interface LegalAnomaly {
  id: string;
  status: string;
  issue_description: string;
  original_clause : string;
  legal_citation: string;
  legal_citation_url?: string;
  severity: 'high' | 'medium' | 'low' | 'none';
  recommended_fix: string;
  confidence : number;
}

interface RightPanelProps {
  selectedDocumentId: string | null;
  selectedCounter: Counter;
  citations: CitationPayload[];
  selectedPatches: Record<string, boolean>;
  onSelectedPatchesChange: (selectedPatches: Record<string, boolean>) => void;
}

const parseCitation = (citation: CitationPayload): LegalAnomaly | null => {
  try {
    const severity = citation.severity;
    if (
      typeof citation.chunk_id !== 'string' ||
      typeof citation.issues !== 'string' ||
      typeof citation.reference_document_name !== 'string' ||
      typeof citation.recommended_fix !== 'string' || 
      typeof citation.confidence !== 'number' || 
      typeof citation.original_clause !== 'string' || 
      (severity !== 'high' && severity !== 'medium' && severity !== 'low' && severity !== 'none')
    ) {
      return null;
    }

    return {
      id: citation.chunk_id,
      status: typeof citation.compliance_status === 'string' ? citation.compliance_status : 'issue_found',
      issue_description: citation.issues,
      original_clause:citation.original_clause,
      legal_citation: citation.reference_document_name,
      legal_citation_url: citation.source_link,
      severity,
      recommended_fix: citation.recommended_fix,
      confidence : citation.confidence * 100
    };
  } catch (error) {
    console.error('Failed to normalize citation', error);
    return null;
  }
};

export function RightPanel({
  selectedDocumentId,
  selectedCounter,
  citations,
  selectedPatches,
  onSelectedPatchesChange,
}: RightPanelProps) {
  const realCitationReport = useMemo(
    () => citations.map(parseCitation).filter((issue): issue is LegalAnomaly => issue !== null),
    [citations],
  );

  const visibleIssues = useMemo(
    () => realCitationReport.filter((issue) =>
      selectedCounter === 'all' ||
      (selectedCounter === 'highRisk' && issue.severity === 'high') ||
      issue.severity === selectedCounter,
    ),
    [realCitationReport, selectedCounter],
  );

  const selectedPatchCount = useMemo(
    () => Object.entries(selectedPatches).filter(
      ([id, isSelected]) => isSelected && visibleIssues.some((issue) => issue.id === id && issue.severity !== 'none'),
    ).length,
    [selectedPatches, visibleIssues],
  );

  const anomaliesDetected = visibleIssues.length;

  const handleToggleFix = (id: string) => {
    onSelectedPatchesChange({
      ...selectedPatches,
      [id]: !selectedPatches[id],
    });
  };

  if (!selectedDocumentId) {
    return (
      <div className="flex min-h-0 flex-1 items-center justify-center p-6">
        <div className="flex max-w-sm flex-col items-center rounded-xl border border-dashed border-slate-200 bg-white px-6 py-8 text-center shadow-xs">
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
            <FileSearchIcon className="h-5 w-5" />
          </div>
          <h3 className="text-sm font-semibold text-slate-900">
            No Analysis yet
          </h3>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-500">
            Select a document and click Run to detect compliance anomalies and generate remediation patches.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="mt-1 flex min-h-0 flex-1 flex-col justify-between gap-1 overflow-hidden">
      <div className="modern-scrollbar flex flex-1 flex-col gap-4 overflow-y-auto p-2">
        {visibleIssues.map((issue) => (
          <Card
            key={issue.id}
            className={
              selectedPatches[issue.id]
                ? 'bg-white overflow-visible p-0'
                : 'bg-white shadow-sm overflow-visible p-0'
            }
          >
            <CardHeader className="flex flex-row items-center justify-between space-y-0 bg-slate-100/40 p-2">
              <div className="w-full flex items-center gap-3">
                {issue.severity !== 'none' && (
                  <>
                    <Checkbox
                      id={issue.id}
                      checked={!!selectedPatches[issue.id]}
                      onCheckedChange={() => handleToggleFix(issue.id)}
                      className="bg-white"
                    />
                    <div>
                      <CardTitle className="flex items-center text-sm font-bold text-slate-800 gap-4">
                        Apply Automatic Patch
                      </CardTitle>
                    </div>
                  </>
                )}
                <div>
                  { issue.severity == 'none' && (
                    <span>                      
                      <Badge className="ml-2 bg-emerald-100 text-emerald-700"><ShieldCheck size={16} /> No Risk</Badge>
                    </span>
                  )}
                  { issue.severity !== 'none' && (
                    <Badge
                      className={
                        issue.severity === 'high'
                          ? 'small bg-red-100 text-red-700'
                          : 'small bg-amber-100 text-amber-700'
                      }
                    >
                      {issue.severity}
                    </Badge>

                  )}

                </div>
                <Badge className="ml-auto bg-emerald-100 text-emerald-700">
                  {issue.confidence.toFixed(0)}% confidence
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="flex flex-col gap-3 p-4 pt-0 text-sm items-start">
              <CardDescription className="flex items-center text-xs text-slate-400 space-x-2">
                <span className="text-slate-500 font-medium">Grounded in:</span>
                <a
                  className="inline-flex items-center text-indigo-600 hover:text-indigo-800 font-semibold bg-indigo-50/70 px-2 py-0.5 rounded border border-indigo-200/60"
                  href={issue.legal_citation_url}
                  rel="noopener noreferrer"
                  target="_blank"
                >
                  <span className='mr-2'>{issue.legal_citation}</span> <Link size={12} />
                </a>
              </CardDescription>
              <div className="rounded-lg border border-dashed border-gray-300 bg-gray-60/40 p-3.5 w-full">
                <div className="text-[11px] font-bold tracking-wider mb-1 flex items-center">
                  Original Clause:
                </div>
                <p className="text-xs text-slate-700 leading-relaxed text-left">
                  {issue.original_clause}
                </p>
              </div>
              {issue.severity !== 'none' && (<div className="rounded-lg border border-dashed border-rose-300 bg-rose-50/40 p-3.5 w-full">
                <div className="text-[11px] font-bold tracking-wider text-rose-900 mb-1 flex items-center">
                  <CircleAlertIcon  size={16} /> <span className='px-2'>The Problem:</span>
                </div>
                <p className="text-xs text-slate-700 leading-relaxed text-left">
                  {issue.issue_description}
                </p>
              </div>)}
              {issue.severity !== 'none' && (
                <div className="rounded-lg border border-indigo-200 bg-indigo-50/30 p-3.5 w-full">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[11px] font-bold tracking-wider text-indigo-900">
                      Proposed Remidiation Amendment:
                    </span>
                  </div>
                  <div className="diff-add text-xs text-left">{issue.recommended_fix}</div>
                  {/* <div className="p-3 bg-white rounded border border-slate-200 text-xs text-slate-700 font-mono leading-relaxed space-y-2">
                  </div> */}
                </div>
              )}
            </CardContent>
          </Card>
        ))}
        {visibleIssues.length === 0 && (
          <div className="rounded-lg border border-dashed border-slate-200 bg-white p-6 text-center text-xs text-slate-500">
            No patches found for this counter.
          </div>
        )}
      </div>
      <SelectedPatch
        selectedDocumentId={selectedDocumentId}
        selectedPatches={selectedPatchCount}
        anomaliesDetected={anomaliesDetected}
      />
      {/* <div className='flex flex-col justify-center gap-4'>
      </div> */}
    </div>
  );
}
