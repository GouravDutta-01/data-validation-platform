import { useState } from "react";
import {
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
  generateSql,
  validateTransformation,
  type GenerateSqlResponse,
  type MappingIssue,
  type ValidationReport,
} from "../api/transformation";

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

function SampleRows({ rows }: { rows: Record<string, unknown>[] }) {
  if (rows.length === 0) return null;
  return (
    <Box component="pre" sx={{ m: 0, fontSize: 12, whiteSpace: "pre-wrap" }}>
      {rows
        .slice(0, 5)
        .map((r) => JSON.stringify(r))
        .join("\n")}
    </Box>
  );
}

const row = { display: "flex", flexWrap: "wrap", alignItems: "center", gap: 2 } as const;
const col = { display: "flex", flexDirection: "column", gap: 2 } as const;

export default function TransformationTest() {
  const [mappingText, setMappingText] = useState("");
  const [sourceFile, setSourceFile] = useState<File | null>(null);
  const [targetFile, setTargetFile] = useState<File | null>(null);

  const [sqlResult, setSqlResult] = useState<GenerateSqlResponse | null>(null);
  const [report, setReport] = useState<ValidationReport | null>(null);
  const [errors, setErrors] = useState<MappingIssue[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState<"sql" | "validate" | null>(null);

  const reset = () => {
    setErrors([]);
    setMessage(null);
  };

  const loadMappingFile = async (file: File | undefined) => {
    if (!file) return;
    setMappingText(await file.text());
    setSqlResult(null);
    setReport(null);
    reset();
  };

  const onGenerate = async () => {
    reset();
    setSqlResult(null);
    let parsed: unknown;
    try {
      parsed = JSON.parse(mappingText);
    } catch (e) {
      setMessage(`Mapping is not valid JSON: ${(e as Error).message}`);
      return;
    }
    setBusy("sql");
    try {
      const res = await generateSql(parsed);
      if (res.valid) setSqlResult(res);
      else setErrors(res.errors);
    } catch (e) {
      setMessage((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  const onValidate = async () => {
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
    setBusy("validate");
    try {
      const res = await validateTransformation(mappingText, sourceFile, targetFile);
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
      <Typography variant="h4">Transformation Test</Typography>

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

      {sqlResult && (
        <Paper sx={{ p: 2 }}>
          <Typography variant="h6" gutterBottom>
            Expected SQL
          </Typography>
          <Box
            component="pre"
            sx={{ m: 0, p: 1.5, bgcolor: "grey.100", borderRadius: 1, overflow: "auto", fontSize: 13 }}
          >
            {sqlResult.expected_sql}
          </Box>
        </Paper>
      )}

      <Paper sx={{ p: 2 }}>
        <Box sx={col}>
          <Typography variant="h6">2. Data files and validation</Typography>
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
              onClick={onValidate}
              disabled={busy !== null}
              startIcon={busy === "validate" ? <CircularProgress size={16} /> : undefined}
            >
              Run Validation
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
            </Box>

            <Box sx={{ ...row, gap: 1 }}>
              <Chip label={`Source rows: ${report.source_rows}`} variant="outlined" />
              <Chip label={`Expected rows: ${report.expected_rows}`} variant="outlined" />
              <Chip label={`Target rows: ${report.target_rows}`} variant="outlined" />
              <Chip
                label={`Missing in target: ${report.missing_in_target}`}
                color={report.missing_in_target ? "error" : "default"}
                variant="outlined"
              />
              <Chip
                label={`Extra in target: ${report.extra_in_target}`}
                color={report.extra_in_target ? "error" : "default"}
                variant="outlined"
              />
              <Chip
                label={`Duplicate keys (expected/target): ${report.duplicate_keys_expected}/${report.duplicate_keys_target}`}
                color={
                  report.duplicate_keys_expected || report.duplicate_keys_target
                    ? "error"
                    : "default"
                }
                variant="outlined"
              />
            </Box>

            {report.sample_missing.length > 0 && (
              <Alert severity="error">
                <b>Missing keys (sample):</b>
                <SampleRows rows={report.sample_missing} />
              </Alert>
            )}
            {report.sample_extra.length > 0 && (
              <Alert severity="error">
                <b>Extra keys (sample):</b>
                <SampleRows rows={report.sample_extra} />
              </Alert>
            )}

            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Field</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell align="right">Mismatches</TableCell>
                  <TableCell>Samples (key, expected, actual)</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {report.fields.map((f) => (
                  <TableRow key={f.target_column}>
                    <TableCell>{f.target_column}</TableCell>
                    <TableCell>
                      <Chip
                        size="small"
                        label={f.status}
                        color={f.status === "PASS" ? "success" : "error"}
                      />
                    </TableCell>
                    <TableCell align="right">
                      {f.mismatch_count} / {f.compared_rows}
                    </TableCell>
                    <TableCell>
                      <SampleRows rows={f.samples} />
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
