"use client";

import { useState } from "react";
import { FileUp } from "lucide-react";
import { api } from "@/lib/api";
import type { CsvImportResult, CsvPreview } from "@/types/energy";

type CsvImportProps = {
  onImported: () => void;
};

export function CsvImport({ onImported }: CsvImportProps) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<CsvPreview | null>(null);
  const [result, setResult] = useState<CsvImportResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handlePreview() {
    if (!file) return;
    setError("");
    setResult(null);
    setBusy(true);
    try {
      setPreview(await api.previewCsv(file));
    } catch (caught) {
      setPreview(null);
      setError(caught instanceof Error ? caught.message : "Could not validate this CSV.");
    } finally {
      setBusy(false);
    }
  }

  async function handleImport() {
    if (!file || !preview || preview.valid_count === 0) return;
    setError("");
    setBusy(true);
    try {
      const imported = await api.importCsv(file);
      setResult(imported);
      setPreview(null);
      setFile(null);
      onImported();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not import this CSV.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <p className="text-sm leading-6 text-slate-600">
        Upload a UTF-8 CSV with <code className="rounded bg-slate-100 px-1 py-0.5 text-xs">timestamp, household_id, consumption_kwh</code>.
      </p>
      <div className="flex flex-col gap-3 sm:flex-row">
        <label className="flex min-h-11 flex-1 cursor-pointer items-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 px-3 py-2 text-sm text-slate-600 hover:bg-slate-100">
          <FileUp size={17} aria-hidden="true" />
          <span className="truncate">{file?.name ?? "Choose a .csv file (max 5 MB)"}</span>
          <input
            type="file"
            accept=".csv,text/csv"
            className="sr-only"
            onChange={(event) => {
              setFile(event.target.files?.[0] ?? null);
              setPreview(null);
              setResult(null);
              setError("");
            }}
          />
        </label>
        <button
          type="button"
          disabled={!file || busy}
          onClick={handlePreview}
          className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? "Checking…" : "Preview file"}
        </button>
      </div>

      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      {preview && (
        <div className="rounded-xl bg-slate-50 p-4">
          <p className="text-sm font-semibold text-slate-800">
            {preview.valid_count} valid reading{preview.valid_count === 1 ? "" : "s"} ready
          </p>
          {preview.preview.length > 0 && (
            <ul className="mt-2 space-y-1 text-xs text-slate-600">
              {preview.preview.slice(0, 3).map((reading, index) => (
                <li key={`${reading.timestamp}-${index}`}>
                  {reading.timestamp} · {reading.consumption_kwh} kWh
                </li>
              ))}
            </ul>
          )}
          {preview.invalid_rows.length + preview.duplicate_rows.length > 0 && (
            <div className="mt-2 space-y-1 text-xs text-amber-800">
              <p>{preview.invalid_rows.length} invalid and {preview.duplicate_rows.length} duplicate row(s) will be skipped.</p>
              {[...preview.invalid_rows, ...preview.duplicate_rows].slice(0, 5).map((issue, index) => (
                <p key={`${issue.row}-${index}`}>Row {issue.row}: {issue.reason}</p>
              ))}
            </div>
          )}
          <button
            type="button"
            disabled={busy || preview.valid_count === 0}
            onClick={handleImport}
            className="mt-3 rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busy ? "Importing…" : "Confirm import"}
          </button>
        </div>
      )}
      {result && (
        <div role="status" className="space-y-1 text-sm text-emerald-700">
          <p>Imported {result.imported_count} reading(s). Skipped {result.invalid_rows.length} invalid and {result.duplicate_rows.length} duplicate row(s).</p>
          {[...result.invalid_rows, ...result.duplicate_rows].slice(0, 5).map((issue, index) => (
            <p key={`${issue.row}-${index}`} className="text-xs text-amber-800">Row {issue.row}: {issue.reason}</p>
          ))}
        </div>
      )}
    </div>
  );
}
