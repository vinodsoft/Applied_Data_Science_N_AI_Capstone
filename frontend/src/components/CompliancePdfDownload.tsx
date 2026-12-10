import { Button } from "@/components/ui/button";
import type { CitationPayload } from "@/services/FileService";
import { FileDownIcon } from "lucide-react";

interface CompliancePdfDownloadProps {
  disabled?: boolean;
  compliances: CitationPayload[];
}

export function CompliancePdfDownload({ disabled = false, compliances }: CompliancePdfDownloadProps) {
  const escapeHtml = (value: unknown) => String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");

  const handleDownload = () => {
    if (compliances.length === 0) return;

    const counts = compliances.reduce(
      (totals, item) => {
        if (item.severity === "high" || item.severity === "medium" || item.severity === "low" || item.severity === "none") {
          totals[item.severity] += 1;
        }
        return totals;
      },
      { high: 0, medium: 0, low: 0, none: 0 },
    );

    const complianceSections = compliances
      .filter((item) => item.severity === "high" || item.severity === "medium" || item.severity === "low" || item.severity === "none")
      .map((item, index) => {
      const normalizedSeverity = item.severity === "none" ? "No Risk" : (item.severity || "Unknown");
      const severity = escapeHtml(normalizedSeverity);
      const severityColor = item.severity === "high"
        ? "#dc2626"
        : item.severity === "medium"
          ? "#d97706"
          : item.severity === "low"
            ? "#059669"
            : item.severity === "none"
              ? "#22c55e"
              : "#64748b";

      return `
        <section class="compliance">
          <div class="compliance-header">
            <h2>${index + 1}. Compliance finding</h2>
            <span class="severity" style="color:${severityColor};background:${severityColor}15">${severity}</span>
          </div>
          ${item.severity !== "none" ? `<div class="field"><div class="label">Issue</div><p>${escapeHtml(item.issues)}</p></div>` : ""}
          <div class="field"><div class="label">Original clause</div><p>${escapeHtml(item.original_clause)}</p></div>
          <div class="field"><div class="label">Legal citation</div><p>${escapeHtml(item.reference_document_name)}</p></div>
          ${item.severity !== "none" ? `<div class="field"><div class="label">Recommended remediation</div><p>${escapeHtml(item.recommended_fix)}</p></div>` : ""}
          <div class="meta">
            <span>Confidence: ${Math.round(item.confidence * 100)}%</span>
          </div>
        </section>`;
    }).join("");

    const printDocument = window.open("", "_blank", "width=900,height=700");
    if (!printDocument) return;

    printDocument.document.open();
    printDocument.document.write(`<!doctype html>
      <html>
        <head>
          <meta charset="utf-8" />
          <title>Contract Compliance Details</title>
          <style>
            * { box-sizing: border-box; }
            body { margin: 0; background: #fff; color: #0f172a; font-family: Arial, Helvetica, sans-serif; }
            .report { width: 210mm; min-height: 297mm; margin: 0 auto; background: #fff; }
            .header { border-bottom: 1px solid #e2e8f0; padding: 22px 28px; }
            .eyebrow { color: #4f46e5; font-size: 11px; font-weight: 700; letter-spacing: 1.8px; text-transform: uppercase; }
            h1 { margin: 8px 0 4px; font-size: 24px; }
            .subtitle { color: #64748b; font-size: 13px; }
            .content { padding: 24px 28px; }
            .cards { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin-bottom: 18px; }
            .card { border: 1px solid #e2e8f0; border-radius: 12px; padding: 12px; }
            .card-label { color: #64748b; font-size: 11px; font-weight: 700; }
            .card-value { margin-top: 7px; font-size: 18px; font-weight: 700; }
            .compliance { border: 1px solid #e2e8f0; border-radius: 14px; padding: 16px; margin-top: 12px; break-inside: avoid; }
            .compliance-header { display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #f1f5f9; padding-bottom: 10px; }
            h2 { margin: 0; font-size: 14px; }
            .severity { border-radius: 999px; padding: 5px 9px; font-size: 10px; font-weight: 700; text-transform: uppercase; }
            .field { margin-top: 10px; }
            .label { color: #64748b; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .5px; }
            p { margin: 5px 0 0; color: #334155; font-size: 12px; line-height: 1.55; }
            .meta { display: flex; justify-content: space-between; margin-top: 12px; border-top: 1px solid #f1f5f9; padding-top: 9px; color: #64748b; font-size: 11px; }
            @page { size: A4; margin: 0; }
            @media print { body { -webkit-print-color-adjust: exact; print-color-adjust: exact; } }
          </style>
        </head>
        <body>
          <main class="report">
            <header class="header">
              <div class="eyebrow">Compliance report</div>
              <h1>All compliance findings</h1>
              <div class="subtitle">Detailed contract analysis and remediation report</div>
            </header>
            <div class="content">
              <div class="cards">
                <div class="card"><div class="card-label">Total findings</div><div class="card-value">${compliances.length}</div></div>
                <div class="card"><div class="card-label">High risk</div><div class="card-value" style="color:#dc2626">${counts.high}</div></div>
                <div class="card"><div class="card-label">Medium risk</div><div class="card-value" style="color:#d97706">${counts.medium}</div></div>
                <div class="card"><div class="card-label">Low risk</div><div class="card-value" style="color:#059669">${counts.low}</div></div>
                <div class="card"><div class="card-label">No Risk</div><div class="card-value" style="color:#22c55e">${counts.none}</div></div>
              </div>
              ${complianceSections}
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
    <Button variant="outline" className="cursor-pointer" disabled={disabled} onClick={handleDownload}>
      <FileDownIcon />
      <span className="text-xs">Download Compliance</span>
    </Button>
  );
}
