import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  MenuItem,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import { deleteRun, getRun, listRuns, type RunDetail, type RunSummary } from "../api/history";

function summaryText(r: RunSummary): string {
  const s = r.summary;
  if (r.run_type === "TRANSFORMATION") {
    return `fields failed ${s.failed_fields ?? 0}/${s.total_fields ?? 0}, missing ${s.missing_in_target ?? 0}, extra ${s.extra_in_target ?? 0}`;
  }
  return `checks failed ${s.failed_checks ?? 0}/${s.total_checks ?? 0}`;
}

export default function HistoryPage() {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<RunDetail | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setRuns(await listRuns(filter || undefined));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  const open = async (id: number) => {
    try {
      setDetail(await getRun(id));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const remove = async (id: number) => {
    try {
      await deleteRun(id);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <Box sx={{ display: "flex", flexDirection: "column", gap: 3 }}>
      <Typography variant="h4">Execution History</Typography>

      <Paper sx={{ p: 2, display: "flex", flexDirection: "column", gap: 2 }}>
        <Box sx={{ display: "flex", gap: 2, alignItems: "center" }}>
          <TextField
            select
            size="small"
            label="Run type"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            sx={{ minWidth: 220 }}
          >
            <MenuItem value="">All</MenuItem>
            <MenuItem value="TRANSFORMATION">Transformation</MenuItem>
            <MenuItem value="RECONCILIATION">Reconciliation</MenuItem>
          </TextField>
          <Button variant="outlined" onClick={load}>
            Refresh
          </Button>
        </Box>

        {error && <Alert severity="error">{error}</Alert>}
        {runs.length === 0 && !error && (
          <Typography variant="body2">No runs yet. Run a validation or reconciliation first.</Typography>
        )}

        {runs.length > 0 && (
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>ID</TableCell>
                <TableCell>Type</TableCell>
                <TableCell>Mapping</TableCell>
                <TableCell>Status</TableCell>
                <TableCell>Summary</TableCell>
                <TableCell>Files</TableCell>
                <TableCell>Time (UTC)</TableCell>
                <TableCell align="right">ms</TableCell>
                <TableCell />
              </TableRow>
            </TableHead>
            <TableBody>
              {runs.map((r) => (
                <TableRow key={r.id} hover>
                  <TableCell>{r.id}</TableCell>
                  <TableCell>{r.run_type}</TableCell>
                  <TableCell>{r.mapping_name}</TableCell>
                  <TableCell>
                    <Chip
                      size="small"
                      label={r.status}
                      color={r.status === "PASS" ? "success" : "error"}
                    />
                  </TableCell>
                  <TableCell>{summaryText(r)}</TableCell>
                  <TableCell>
                    {r.source_file ?? "-"} / {r.target_file ?? "-"}
                  </TableCell>
                  <TableCell>{r.created_at.replace("T", " ").slice(0, 19)}</TableCell>
                  <TableCell align="right">{r.duration_ms}</TableCell>
                  <TableCell>
                    <Button size="small" onClick={() => open(r.id)}>
                      View
                    </Button>
                    <Button size="small" color="error" onClick={() => remove(r.id)}>
                      Delete
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Paper>

      <Dialog open={detail !== null} onClose={() => setDetail(null)} maxWidth="md" fullWidth>
        <DialogTitle>
          Run #{detail?.id} - {detail?.run_type} - {detail?.mapping_name}
        </DialogTitle>
        <DialogContent dividers>
          <Box component="pre" sx={{ m: 0, fontSize: 12, whiteSpace: "pre-wrap" }}>
            {detail ? JSON.stringify(detail.report, null, 2) : ""}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDetail(null)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
