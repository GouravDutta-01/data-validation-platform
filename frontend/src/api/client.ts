export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  duckdb: { ok: boolean; version?: string; error?: string };
  sqlite: { ok: boolean; version?: string; path?: string; error?: string };
}

export async function getHealth(): Promise<HealthResponse> {
  const response = await fetch("/api/health");
  if (!response.ok) {
    throw new Error(`Health check failed with HTTP ${response.status}`);
  }
  return (await response.json()) as HealthResponse;
}
