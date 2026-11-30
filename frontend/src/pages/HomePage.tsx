import { useEffect, useState } from "react";
import { Alert, Card, CardContent, Chip, CircularProgress, Stack, Typography } from "@mui/material";
import { getHealth, type HealthResponse } from "../api/client";

export default function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getHealth()
      .then(setHealth)
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <Stack spacing={2}>
      <Typography variant="h4">Welcome</Typography>
      <Typography color="text.secondary">
        Two engines: Transformation Validation and Source-to-Target Reconciliation.
      </Typography>

      <Card>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            Backend status
          </Typography>

          {error && <Alert severity="error">Backend unreachable: {error}</Alert>}
          {!error && !health && <CircularProgress size={24} />}

          {health && (
            <Stack spacing={1}>
              <Stack direction="row" spacing={1}>
                <Chip
                  label={`API: ${health.status}`}
                  color={health.status === "ok" ? "success" : "warning"}
                />
                <Chip
                  label={`DuckDB ${health.duckdb.version ?? ""}`}
                  color={health.duckdb.ok ? "success" : "error"}
                />
                <Chip
                  label={`SQLite ${health.sqlite.version ?? ""}`}
                  color={health.sqlite.ok ? "success" : "error"}
                />
              </Stack>
              <Typography variant="body2" color="text.secondary">
                {health.app} v{health.version}
              </Typography>
            </Stack>
          )}
        </CardContent>
      </Card>
    </Stack>
  );
}
