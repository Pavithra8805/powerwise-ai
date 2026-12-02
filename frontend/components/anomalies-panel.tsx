"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, Activity, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import type { AnomalyReport } from "@/types/energy";

const severityStyles = {
  high: "border-red-200 bg-red-50 text-red-800",
  medium: "border-orange-200 bg-orange-50 text-orange-800",
  low: "border-amber-200 bg-amber-50 text-amber-800",
};

function formatDate(value: string) {
  return new Date(`${value}T12:00:00`).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function AnomaliesPanel() {
  const [report, setReport] = useState<AnomalyReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [detecting, setDetecting] = useState(false);
  const [error, setError] = useState("");

  async function load(detect = false) {
    setError("");
    if (detect) setDetecting(true);
    else setLoading(true);
    try {
      setReport(await api.anomalies(90, detect));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not analyze consumption readings.");
    } finally {
      setLoading(false);
      setDetecting(false);
    }
  }

  useEffect(() => {
    let active = true;
    api.anomalies(90)
      .then((result) => {
        if (active) setReport(result);
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Could not analyze consumption readings.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-5">
      <section className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex gap-3">
            <span className="rounded-xl bg-orange-50 p-2.5 text-orange-700">
              <Activity size={19} aria-hidden="true" />
            </span>
            <div>
              <h2 className="font-semibold text-slate-900">Consumption pattern scan</h2>
              <p className="mt-1 text-sm text-slate-500">
                Compare recent daily readings against a rolling historical baseline.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void load(true)}
            disabled={detecting}
            className="flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw size={15} className={detecting ? "animate-spin" : ""} aria-hidden="true" />
            {detecting ? "Analyzing…" : "Run detection"}
          </button>
        </div>
        {report && (
          <div className="mt-5 grid gap-3 sm:grid-cols-3">
            <Summary label="Daily records analyzed" value={report.readings_analyzed.toString()} />
            <Summary label="Lookback window" value={`${report.lookback_days} days`} />
            <Summary
              label="Detection method"
              value={report.model_used === "isolation_forest" ? "Isolation Forest" : "Statistical baseline"}
            />
          </div>
        )}
      </section>

      <section className="rounded-2xl border border-[var(--line)] bg-white shadow-sm">
        <div className="border-b border-slate-100 px-5 py-4 sm:px-6">
          <h2 className="font-semibold text-slate-900">Unusual readings</h2>
          <p className="mt-1 text-xs text-slate-500">Detected patterns are prompts to review, not diagnoses.</p>
        </div>
        {error ? (
          <p role="alert" className="px-5 py-5 text-sm text-red-700">{error}</p>
        ) : loading ? (
          <div className="space-y-3 p-5" aria-label="Loading anomaly analysis">
            <div className="h-24 animate-pulse rounded-xl bg-slate-100" />
            <div className="h-24 animate-pulse rounded-xl bg-slate-100" />
          </div>
        ) : report?.anomalies.length ? (
          <div className="divide-y divide-slate-100">
            {report.anomalies.map((anomaly) => (
              <article key={anomaly.date} className="p-5 sm:px-6">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <span className={`mt-0.5 rounded-lg border p-2 ${severityStyles[anomaly.severity]}`}>
                      <AlertTriangle size={17} aria-hidden="true" />
                    </span>
                    <div>
                      <h3 className="font-semibold text-slate-900">{formatDate(anomaly.date)}</h3>
                      <p className="mt-1 text-sm text-slate-600">{anomaly.explanation}</p>
                    </div>
                  </div>
                  <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold capitalize ${severityStyles[anomaly.severity]}`}>
                    {anomaly.severity} deviation
                  </span>
                </div>
                <div className="mt-4 grid gap-3 text-sm sm:grid-cols-3">
                  <div className="rounded-lg bg-slate-50 px-3 py-2">
                    <p className="text-xs text-slate-500">Observed</p>
                    <p className="mt-1 font-semibold text-slate-800">{anomaly.actual_consumption_kwh.toFixed(2)} kWh</p>
                  </div>
                  <div className="rounded-lg bg-slate-50 px-3 py-2">
                    <p className="text-xs text-slate-500">Expected baseline</p>
                    <p className="mt-1 font-semibold text-slate-800">{anomaly.expected_consumption_kwh.toFixed(2)} kWh</p>
                  </div>
                  <div className="rounded-lg bg-slate-50 px-3 py-2">
                    <p className="text-xs text-slate-500">Difference</p>
                    <p className="mt-1 font-semibold text-slate-800">
                      {anomaly.difference_kwh > 0 ? "+" : ""}{anomaly.difference_kwh.toFixed(2)} kWh ({anomaly.deviation_percent > 0 ? "+" : ""}{anomaly.deviation_percent.toFixed(1)}%)
                    </p>
                  </div>
                </div>
                <p className="mt-3 text-sm leading-6 text-slate-600">
                  <span className="font-semibold text-slate-700">Suggested check:</span> {anomaly.suggested_action}
                </p>
              </article>
            ))}
          </div>
        ) : report?.readings_analyzed === 0 ? (
          <div className="px-6 py-12 text-center">
            <Activity className="mx-auto text-slate-300" size={28} aria-hidden="true" />
            <h3 className="mt-3 font-semibold text-slate-800">No readings available for analysis</h3>
            <p className="mt-1 text-sm text-slate-500">
              Add or import meter readings before running anomaly detection.
            </p>
          </div>
        ) : (
          <div className="px-6 py-12 text-center">
            <Activity className="mx-auto text-emerald-500" size={28} aria-hidden="true" />
            <h3 className="mt-3 font-semibold text-slate-800">No unusual readings detected</h3>
            <p className="mt-1 text-sm text-slate-500">
              This result applies only to the available readings in the selected lookback window.
            </p>
          </div>
        )}
      </section>

      <p className="rounded-xl border border-amber-100 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-900">
        An anomaly is an unusual data pattern, not proof of an electrical fault, wasted energy, or a cause. Check the reading and household context before drawing conclusions.
      </p>
    </div>
  );
}

function Summary({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-slate-50 px-4 py-3">
      <p className="text-xs text-slate-500">{label}</p>
      <p className="mt-1 font-semibold text-slate-800">{value}</p>
    </div>
  );
}
