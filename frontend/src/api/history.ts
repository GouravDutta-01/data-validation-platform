export interface RunSummary {
  id: number;
  run_type: "TRANSFORMATION" | "RECONCILIATION";
  mapping_name: string;
  status: "PASS" | "FAIL";
  created_at: string;
  duration_ms: number;
  source_file: string | null;
  target_file: string | null;
  summary: Record<string, number>;
}

export interface RunDetail extends RunSummary {
  report: Record<string, unknown>;
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    throw new Error(`Server returned ${res.status} ${res.statusText}`);
  }
  return (await res.json()) as T;
}

export async function listRuns(runType?: string): Promise<RunSummary[]> {
  const qs = runType ? `?run_type=${encodeURIComponent(runType)}` : "";
  return handle<RunSummary[]>(await fetch(`/api/history/runs${qs}`));
}

export async function getRun(id: number): Promise<RunDetail> {
  return handle<RunDetail>(await fetch(`/api/history/runs/${id}`));
}

export async function deleteRun(id: number): Promise<void> {
  await handle<{ deleted: boolean }>(
    await fetch(`/api/history/runs/${id}`, { method: "DELETE" })
  );
}
