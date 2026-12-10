import {
  Dialog,
  DialogBackdrop,
  DialogClose,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogPopup,
  DialogPortal,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { AlertTriangle, CheckCircle2, CircleAlert, Download, ShieldCheck, X } from "lucide-react";
import type { ComplianceReport } from "@/lib/utils.ts";

interface ComplianceReportDialogProps {
  open: boolean;
  report: ComplianceReport | null;
  onOpenChange: (open: boolean) => void;
}

export function ComplianceReportDialog({ open, report, onOpenChange }: ComplianceReportDialogProps) {
  const handleDownloadReport = () => {
    if (!report) return;
    
    const escapeHtml = (value: string) => value
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");

    const risk = escapeHtml(report.summary.overall_risk_level);
    const summary = escapeHtml(report.summary.executive_summary || "No summary was provided.");
    const actions = report.summary.priority_actions.length
      ? report.summary.priority_actions.map((action, index) => `
          <li><span class="action-number">${index + 1}</span><span>${escapeHtml(action)}</span></li>
        `).join("")
      : '<li><span>No priority actions provided.</span></li>';
    const riskColor = risk.toLowerCase() === "no risk" ? "#10b981" : (risk.toLowerCase() === "high" ? "#dc2626" : "#d97706");

    const printDocument = window.open("", "_blank", "width=900,height=700");
    if (!printDocument) return;

    printDocument.document.open();
    printDocument.document.write(`<!doctype html>
      <html>
        <head>
          <meta charset="utf-8" />
          <title>Contract Compliance Report</title>
          <style>
            * { box-sizing: border-box; }
            body { margin: 0; background: #fff; color: #0f172a; font-family: Arial, Helvetica, sans-serif; }
            .report { width: 210mm; min-height: 297mm; margin: 0 auto; background: #fff; }
            .header { border-bottom: 1px solid #e2e8f0; padding: 22px 28px; }
            .eyebrow { color: #4f46e5; font-size: 11px; font-weight: 700; letter-spacing: 1.8px; text-transform: uppercase; }
            h1 { margin: 8px 0 4px; font-size: 24px; }
            h2 { margin: 0; font-size: 14px; }
            .subtitle { color: #64748b; font-size: 13px; }
            .content { padding: 24px 28px; }
            .cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
            .severity-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 14px; }
            .severity-item { display: flex; align-items: center; justify-content: space-between; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; }
            .card { border: 1px solid #e2e8f0; border-radius: 14px; padding: 15px; }
            .card-label { color: #64748b; font-size: 12px; font-weight: 700; }
            .card-value { margin-top: 10px; font-size: 20px; font-weight: 700; }
            .summary { margin-top: 16px; border: 1px solid #e2e8f0; border-radius: 14px; background: #f8fafc; padding: 18px; }
            .summary p { margin: 8px 0 0; color: #475569; font-size: 13px; line-height: 1.7; }
            .columns { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin-top: 16px; }
            .section { border: 1px solid #e2e8f0; border-radius: 14px; padding: 18px; }
            .issue-row { display: flex; justify-content: space-between; align-items: center; margin-top: 12px; font-size: 13px; color: #475569; }
            .issue-label { display: flex; align-items: center; gap: 8px; }
            .dot { width: 8px; height: 8px; border-radius: 50%; }
            .issue-footer { margin-top: 12px; border-top: 1px solid #f1f5f9; padding-top: 10px; color: #64748b; font-size: 12px; }
            ol { list-style: none; margin: 12px 0 0; padding: 0; }
            li { display: flex; gap: 10px; margin-top: 9px; color: #475569; font-size: 13px; line-height: 1.5; }
            .action-number { flex: 0 0 22px; width: 22px; height: 22px; border-radius: 50%; background: #eef2ff; color: #4f46e5; text-align: center; line-height: 22px; font-size: 10px; font-weight: 700; }
            @page { size: A4; margin: 0; }
            @media print { body { -webkit-print-color-adjust: exact; print-color-adjust: exact; } }
          </style>
        </head>
        <body>
          <main class="report">
            <header class="header">
              <div class="eyebrow">Compliance report</div>
              <h1>Contract analysis summary</h1>
              <div class="subtitle">Key findings and recommended actions</div>
            </header>
            <div class="content">
              <div class="cards">
                <div class="card"><div class="card-label">Overall risk</div><div class="card-value" style="color:${riskColor};text-transform:capitalize">${risk}</div></div>
                <div class="card"><div class="card-label">Compliance</div><div class="card-value">${report.summary.compliance_score}%</div></div>
                <div class="card"><div class="card-label">Clauses reviewed</div><div class="card-value">${report.stats.total_clauses}</div></div>
              </div>
              <div class="summary"><h2>Executive summary</h2><p>${summary}</p></div>
              <div class="section" style="margin-top:16px">
                <h2>Severity breakdown</h2>
                <div class="severity-grid">
                  <div class="severity-item"><span class="issue-label"><span class="dot" style="background:#ef4444"></span>High</span><strong>${report.stats.high}</strong></div>
                  <div class="severity-item"><span class="issue-label"><span class="dot" style="background:#f59e0b"></span>Medium</span><strong>${report.stats.medium}</strong></div>
                  <div class="severity-item"><span class="issue-label"><span class="dot" style="background:#10b981"></span>Low</span><strong>${report.stats.low}</strong></div>
                  <div class="severity-item"><span class="issue-label"><span class="dot" style="background:#22c55e"></span>No Risk</span><strong>${report.stats.none}</strong></div>
                </div>
                <div class="issue-footer">${report.stats.issues_found} issues found across ${report.stats.total_clauses} clauses</div>
              </div>
              <div class="section" style="margin-top:12px"><h2>Priority actions</h2><ol>${actions}</ol></div>
            </div>
          </main>
        </body>
      </html>`);
    printDocument.document.close();
    printDocument.onload = () => {
      printDocument.focus();
      printDocument.print();
    };
  };
  
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogPortal>
        <DialogBackdrop />
        {report && (
          <DialogPopup className="flex max-h-[86vh] max-w-2xl flex-col overflow-hidden rounded-3xl">
            <div className="shrink-0 border-b border-slate-200 bg-white px-6 py-5">
              <div className="flex items-start justify-between gap-4">
                <DialogHeader className="gap-1">
                  <div className="mb-1 flex items-center gap-2 text-indigo-600">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 ring-1 ring-indigo-100">
                      <ShieldCheck className="h-4 w-4" />
                    </div>
                    <span className="text-[16px] font-bold">Compliance report</span>
                  </div>
                  <DialogDescription>Key findings and recommended actions</DialogDescription>
                </DialogHeader>
                <DialogClose className="h-9 w-9 shrink-0 rounded-full border-none bg-slate-100 p-0 text-slate-500 hover:bg-slate-200">
                  <X className="h-4 w-4" />
                </DialogClose>
              </div>
            </div>
            <div className="modern-scrollbar min-h-0 flex-1 overflow-y-auto p-6">
              <div className="grid gap-4 sm:grid-cols-3">
                <div className="rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm">
                  <div className="mb-3 flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-500">Overall risk</span>
                    {report.summary.overall_risk_level.toLowerCase() === "high" ? (
                      <AlertTriangle className="h-4 w-4 text-red-500" />
                    ) : (
                      <CircleAlert className={`h-4 w-4 ${["low", "no risk"].includes(report.summary.overall_risk_level.toLowerCase()) ? "text-emerald-500" : "text-amber-500"}`} />
                    )}
                  </div>
                  <p className={`text-lg font-bold capitalize ${report.summary.overall_risk_level.toLowerCase() === "high" ? "text-red-600" : ["low", "no risk"].includes(report.summary.overall_risk_level.toLowerCase()) ? "text-emerald-600" : "text-amber-600"}`}>
                    {report.summary.overall_risk_level}
                  </p>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm">
                  <div className="mb-3 flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-500">Compliance</span>
                    <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                  </div>
                  <p className="text-lg font-bold text-slate-900">{report.summary.compliance_score}%</p>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm">
                  <div className="mb-3 flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-500">Clauses reviewed</span>
                    <ShieldCheck className="h-4 w-4 text-indigo-500" />
                  </div>
                  <p className="text-lg font-bold text-slate-900">{report.stats.total_clauses}</p>
                </div>
              </div>

              <div className="mt-5 rounded-2xl border border-slate-200 bg-slate-50/70 p-5 text-left">
                <h3 className="text-sm font-bold text-slate-900">Executive summary</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">{report.summary.executive_summary || "No summary was provided."}</p>
              </div>

              <div className="mt-5 rounded-2xl border border-slate-200 p-5 text-left">
                <h3 className="text-sm font-bold text-slate-900">Severity breakdown</h3>
                <div className="mt-4 grid grid-cols-4 gap-3">
                  {([
                    ["High", report.stats.high, "bg-red-500"],
                    ["Medium", report.stats.medium, "bg-amber-400"],
                    ["Low", report.stats.low, "bg-emerald-500"],
                    ["No Risk", report.stats.none, "bg-green-400"],
                  ] as const).map(([label, count, color]) => (
                    <div key={label} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2.5 text-sm">
                      <span className="flex items-center gap-2 text-slate-600"><span className={`h-2 w-2 rounded-full ${color}`} />{label}</span>
                      <span className="font-bold text-slate-900">{count}</span>
                    </div>
                  ))}
                </div>
                <div className="mt-4 border-t border-slate-100 pt-3 text-xs text-slate-500">
                  {report.stats.issues_found} issues found across {report.stats.total_clauses} clauses
                </div>
              </div>

              <div className="mt-4 w-full rounded-2xl border border-slate-200 p-5 text-left">
                <h3 className="text-sm font-bold text-slate-900">Priority actions</h3>
                {report.summary.priority_actions.length > 0 ? (
                  <ol className="mt-3 space-y-2.5">
                    {report.summary.priority_actions.map((action, index) => (
                      <li key={`${action}-${index}`} className="flex gap-3 text-sm leading-5 text-slate-600">
                        <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-[10px] font-bold text-indigo-600">{index + 1}</span>
                        <span>{action}</span>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="mt-3 text-sm text-slate-500">No priority actions provided.</p>
                )}
              </div>
            </div>

            <DialogFooter className="shrink-0 border-t border-slate-200 bg-slate-50/80 px-6 py-4">
              <DialogClose render={<Button type="button" variant="outline" className="cursor-pointer">Close</Button>} />
              <Button type="button" className="cursor-pointer" onClick={handleDownloadReport}>
                <Download className="h-4 w-4" />
                Download
              </Button>
            </DialogFooter>
          </DialogPopup>
        )}
      </DialogPortal>
    </Dialog>
  );
}
