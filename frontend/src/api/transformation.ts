export interface MappingIssue {
  location: string;
  message: string;
}

export interface FieldSql {
  target_column: string;
  expression_sql: string;
}

export interface GenerateSqlResponse {
  valid: boolean;
  expected_sql: string | null;
  fields: FieldSql[];
  errors: MappingIssue[];
}

export interface FieldResult {
  target_column: string;
  compared_rows: number;
  mismatch_count: number;
  status: "PASS" | "FAIL";
  samples: Record<string, unknown>[];
}

export interface ValidationReport {
  mapping_name: string;
  status: "PASS" | "FAIL";
  source_rows: number;
  expected_rows: number;
  target_rows: number;
  missing_in_target: number;
  extra_in_target: number;
  duplicate_keys_expected: number;
  duplicate_keys_target: number;
  fields: FieldResult[];
  sample_missing: Record<string, unknown>[];
  sample_extra: Record<string, unknown>[];
}

export interface ValidateResponse {
  valid: boolean;
  report: ValidationReport | null;
  errors: MappingIssue[];
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    throw new Error(`Server returned ${res.status} ${res.statusText}`);
  }
  return (await res.json()) as T;
}

export async function generateSql(mapping: unknown): Promise<GenerateSqlResponse> {
  const res = await fetch("/api/transformation/generate-sql", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(mapping),
  });
  return handle<GenerateSqlResponse>(res);
}

export async function validateTransformation(
  mappingText: string,
  sourceFile: File,
  targetFile: File
): Promise<ValidateResponse> {
  const form = new FormData();
  form.append("mapping_json", mappingText);
  form.append("source_file", sourceFile);
  form.append("target_file", targetFile);
  const res = await fetch("/api/transformation/validate", {
    method: "POST",
    body: form,
  });
  return handle<ValidateResponse>(res);
}
