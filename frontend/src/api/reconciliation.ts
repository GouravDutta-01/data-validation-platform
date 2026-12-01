export interface MappingIssue {
  location: string;
  message: string;
}

export interface ReconQuery {
  check_type: string;
  target_column: string | null;
  name: string;
  sql: string;
}

export interface ReconSqlResponse {
  valid: boolean;
  queries: ReconQuery[];
  errors: MappingIssue[];
}

export interface MetricDiff {
  metric: string;
  source: unknown;
  target: unknown;
  difference: number | null;
  match: boolean;
}

export interface CheckResult {
  check_type: string;
  target_column: string | null;
  name: string;
  status: "PASS" | "FAIL";
  metrics: MetricDiff[];
  mismatch_count: number;
  mismatched_values: Record<string, unknown>[];
}

export interface ReconReport {
  mapping_name: string;
  status: "PASS" | "FAIL";
  total_checks: number;
  passed_checks: number;
  failed_checks: number;
  checks: CheckResult[];
}

export interface ReconRunResponse {
  valid: boolean;
  report: ReconReport | null;
  errors: MappingIssue[];
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    throw new Error(`Server returned ${res.status} ${res.statusText}`);
  }
  return (await res.json()) as T;
}

export async function generateReconSql(mapping: unknown): Promise<ReconSqlResponse> {
  const res = await fetch("/api/reconciliation/generate-sql", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(mapping),
  });
  return handle<ReconSqlResponse>(res);
}

export async function runReconciliation(
  mappingText: string,
  sourceFile: File,
  targetFile: File
): Promise<ReconRunResponse> {
  const form = new FormData();
  form.append("mapping_json", mappingText);
  form.append("source_file", sourceFile);
  form.append("target_file", targetFile);
  const res = await fetch("/api/reconciliation/run", {
    method: "POST",
    body: form,
  });
  return handle<ReconRunResponse>(res);
}
