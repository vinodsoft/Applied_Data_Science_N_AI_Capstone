export { cn } from "cn"

export interface ComplianceReport {
  summary: {
    overall_risk_level: string;
    compliance_score: number;
    executive_summary: string;
    priority_actions: string[];
  };
  stats: {
    total_clauses: number;
    issues_found: number;
    high: number;
    medium: number;
    low: number;
    none: number;
  };
}

export const parseComplianceReport = (text: string): ComplianceReport | null => {
  try {
    const trimmed = text.trim();
    const unwrapped = trimmed
      .replace(/^```(?:json)?\s*/i, '')
      .replace(/\s*```$/, '');
    const outer = JSON.parse(unwrapped) as Record<string, unknown>;
    console.log(`parseComplianceReport outer:`, outer);
    let parsed: Partial<ComplianceReport>;
    if (typeof outer.summary === 'object' && outer.summary !== null) {
      const summaryValue = outer.summary as Record<string, unknown>;
      if (typeof summaryValue.overall_risk_level !== 'undefined' || typeof summaryValue.executive_summary !== 'undefined') {
        parsed = outer as Partial<ComplianceReport>;
      } else if ('stats' in summaryValue) {
        parsed = {
          summary: {
            overall_risk_level: 'unknown',
            compliance_score: 0,
            executive_summary: typeof summaryValue.summary === 'string' ? summaryValue.summary : '',
            priority_actions: [],
          },
          stats: summaryValue.stats as ComplianceReport['stats'],
        };
      } else {
        parsed = outer as Partial<ComplianceReport>;
      }
    } else if (typeof outer.report === 'object' && outer.report !== null) {
      parsed = outer.report as Partial<ComplianceReport>;
    } else if (typeof outer.message === 'object' && outer.message !== null) {
      parsed = outer.message as Partial<ComplianceReport>;
    } else if (typeof outer.data === 'object' && outer.data !== null) {
      const data = outer.data as Record<string, unknown>;
      parsed = (data.report && typeof data.report === 'object'
        ? data.report
        : data) as Partial<ComplianceReport>;
    } else {
      return null;
    }

    if (!parsed?.summary || !parsed?.stats) {
      return null;
    }

    const summary = parsed.summary;
    const stats = parsed.stats;

    return {
      summary: {
        overall_risk_level: String(summary.overall_risk_level ?? "unknown"),
        compliance_score: typeof summary.compliance_score === "number" ? summary.compliance_score : 0,
        executive_summary: String(summary.executive_summary ?? ""),
        priority_actions: Array.isArray(summary.priority_actions)
          ? summary.priority_actions.map(String)
          : [],
      },
      stats: {
        total_clauses: typeof stats.total_clauses === "number" ? stats.total_clauses : 0,
        issues_found: typeof stats.issues_found === "number" ? stats.issues_found : 0,
        high: typeof stats.high === "number" ? stats.high : 0,
        medium: typeof stats.medium === "number" ? stats.medium : 0,
        low: typeof stats.low === "number" ? stats.low : 0,
        none: typeof stats.none === "number" ? stats.none : 0,
      },
    };
  } catch {
    return null;
  }
};