import { useState } from "react";
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import {
  generateReconSql,
  runReconciliation,
  type CheckResult,
  type MappingIssue,
  type ReconQuery,
  type ReconReport,
} from "../api/reconciliation";

const row = { display: "flex", flexWrap: "wrap", alignItems: "center", gap: 2 } as const;
const col = { display: "flex", flexDirection: "column", gap: 2 } as const;

function fmt(v: unknown): string {
  if (v === null || v === undefined) return "NULL";
  return String(v);
}

function IssueList({ issues }: { issues: MappingIssue[] }) {
  return (
    <Alert severity="error">
      {issues.map((i, idx) => (
        <Typography key={idx} variant="body2">
          <b>{i.location}</b>: {i.message}
        </Typography>
      ))}
    </Alert>
  );
}

function CheckDetails({ check }: { check: CheckResult }) {
  if (check.check_type === "DISTRIBUTION") {
    if (check.mismatched_values.length === 0) return <Typography variant="body2">All value counts match</Typography>;
    return (
      <Box>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>
          {check.mismatch_count} mismatched value(s)
          {check.mismatch_count > check.mismatched_values.length
            ? ` (showing ${check.mismatched_values.length})`
            : ""}
        </Typography>
        {check.mismatched_values.map((v, idx) => (
          <Typography key={idx} variant="body2" sx={{ fontFamily: "monospace" }}>
            {fmt(v.value)}: source={fmt(v.source_count)} target={fmt(v.target_count)}
          </Typography>
        ))}
      </Box>
    );
  }
  return (
    <Box>
      {check.metrics.map((m) => (
        <Typography
          key={m.metric}
          variant="body2"
          sx={{ fontFamily: "monospace", color: m.match ? "text.secondary" : "error.main" }}
        >
          {m.metric}: source={fmt(m.source)} target={fmt(m.target)}
          {!m.match && m.difference !== null ? ` (diff ${m.difference})` : ""}
        </Typography>
      ))}
    </Box>
  );
}

export default function ReconciliationTest() {
  const [mappingText, setMappingText] = useState("");
  const [sourceFile, setSourceFile] = useState<File | null>(null);
  const [targetFile, setTargetFile] = useState<File | null>(null);

  const [queries, setQueries] = useState<ReconQuery[]>([]);
  const [report, setReport] = useState<ReconReport | null>(null);
  const [errors, setErrors] = useState<MappingIssue[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState<"sql" | "run" | null>(null);

  const reset = () => {
    setErrors([]);
    setMessage(null);
  };

  const loadMappingFile = async (file: File | undefined) => {
    if (!file) return;
    setMappingText(await file.text());
    setQueries([]);
    setReport(null);
    reset();
  };

  const onGenerate = async () => {
    reset();
    setQueries([]);
    let parsed: unknown;
    try {
      parsed = JSON.parse(mappingText);
    } catch (e) {
      setMessage(`Mapping is not valid JSON: ${(e as Error).message}`);
      return;
    }
    setBusy("sql");
    try {
      const res = await generateReconSql(parsed);
      if (res.valid) setQueries(res.queries);
      else setErrors(res.errors);
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  const onRun = async () => {
    reset();
    setReport(null);
    if (!mappingText.trim()) {
      setMessage("Please provide a mapping first.");
      return;
    }
    if (!sourceFile || !targetFile) {
      setMessage("Please choose both a source CSV and a target CSV.");
      return;
    }
    setBusy("run");
    try {
      const res = await runReconciliation(mappingText, sourceFile, targetFile);
      if (res.valid && res.report) setReport(res.report);
      else setErrors(res.errors);
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  return (
    <Box sx={{ ...col, gap: 3 }}>
      <Typography variant="h4">Reconciliation</Typography>

      <Paper sx={{ p: 2 }}>
        <Box sx={col}>
          <Box sx={row}>
            <Typography variant="h6" sx={{ flexGrow: 1 }}>
              1. Mapping JSON
            </Typography>
            <Button component="label" variant="outlined" size="small">
              Load JSON file
              <input
                hidden
                type="file"
                accept=".json,application/json"
                onChange={(e) => {
                  loadMappingFile(e.target.files?.[0]);
                  e.target.value = "";
                }}
              />
            </Button>
          </Box>
          <TextField
            multiline
            minRows={10}
            maxRows={22}
            fullWidth
            placeholder="Paste mapping JSON or load a file (e.g. samples/customer_mapping.json)"
            value={mappingText}
            onChange={(e) => setMappingText(e.target.value)}
            slotProps={{ input: { sx: { fontFamily: "monospace", fontSize: 13 } } }}
          />
          <Box>
            <Button
              variant="contained"
              onClick={onGenerate}
              disabled={!mappingText.trim() || busy !== null}
              startIcon={busy === "sql" ? <CircularProgress size={16} /> : undefined}
            >
              Generate SQL
            </Button>
          </Box>
        </Box>
      </Paper>

      {queries.length > 0 && (
        <Paper sx={{ p: 2 }}>
          <Typography variant="h6" gutterBottom>
            Reconciliation SQL ({queries.length} queries)
          </Typography>
          {queries.map((q) => (
            <Accordion key={q.name} disableGutters>
              <AccordionSummary>
                <Typography variant="body2">
                  <b>{q.check_type}</b> {q.target_column ?? ""} ({q.name})
                </Typography>
              </AccordionSummary>
              <AccordionDetails>
                <Box
                  component="pre"
                  sx={{ m: 0, p: 1.5, bgcolor: "grey.100", borderRadius: 1, overflow: "auto", fontSize: 12 }}
                >
                  {q.sql}
                </Box>
              </AccordionDetails>
            </Accordion>
          ))}
        </Paper>
      )}

      <Paper sx={{ p: 2 }}>
        <Box sx={col}>
          <Typography variant="h6">2. Data files and reconciliation</Typography>
          <Box sx={row}>
            <Button component="label" variant="outlined">
              Source CSV
              <input
                hidden
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => setSourceFile(e.target.files?.[0] ?? null)}
              />
            </Button>
            <Typography variant="body2">{sourceFile?.name ?? "no file chosen"}</Typography>
            <Button component="label" variant="outlined">
              Target CSV
              <input
                hidden
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => setTargetFile(e.target.files?.[0] ?? null)}
              />
            </Button>
            <Typography variant="body2">{targetFile?.name ?? "no file chosen"}</Typography>
          </Box>
          <Box>
            <Button
              variant="contained"
              color="secondary"
              onClick={onRun}
              disabled={busy !== null}
              startIcon={busy === "run" ? <CircularProgress size={16} /> : undefined}
            >
              Run Reconciliation
            </Button>
          </Box>
        </Box>
      </Paper>

      {message && <Alert severity="warning">{message}</Alert>}
      {errors.length > 0 && <IssueList issues={errors} />}

      {report && (
        <Paper sx={{ p: 2 }}>
          <Box sx={col}>
            <Box sx={row}>
              <Typography variant="h6">{report.mapping_name}</Typography>
              <Chip
                label={report.status}
                color={report.status === "PASS" ? "success" : "error"}
              />
              <Chip label={`Total checks: ${report.total_checks}`} variant="outlined" />
              <Chip label={`Passed: ${report.passed_checks}`} color="success" variant="outlined" />
              <Chip
                label={`Failed: ${report.failed_checks}`}
                color={report.failed_checks ? "error" : "default"}
                variant="outlined"
              />
            </Box>

            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Check</TableCell>
                  <TableCell>Column</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell>Details</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {report.checks.map((c) => (
                  <TableRow key={c.name} sx={{ verticalAlign: "top" }}>
                    <TableCell>{c.check_type}</TableCell>
                    <TableCell>{c.target_column ?? "-"}</TableCell>
                    <TableCell>
                      <Chip
                        size="small"
                        label={c.status}
                        color={c.status === "PASS" ? "success" : "error"}
                      />
                    </TableCell>
                    <TableCell>
                      <CheckDetails check={c} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Box>
        </Paper>
      )}
    </Box>
  );
}
