"use client";

import { useEffect, useState } from "react";
import { Lightbulb, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import type { Recommendation, RecommendationsResponse } from "@/types/energy";

const priorityStyles: Record<Recommendation["priority"], string> = {
  high: "border-red-200 bg-red-50 text-red-800",
  medium: "border-orange-200 bg-orange-50 text-orange-800",
  low: "border-blue-200 bg-blue-50 text-blue-800",
};

const categoryLabels: Record<Recommendation["category"], string> = {
  usage: "Usage trend",
  anomaly: "Unusual pattern",
  data_quality: "Data quality",
};

export function RecommendationsPanel({ days }: { days: number }) {
  const [report, setReport] = useState<RecommendationsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<{ days: number; message: string } | null>(null);

  useEffect(() => {
    let active = true;
    api.recommendations(days)
      .then((result) => {
        if (active) setReport(result);
      })
      .catch((caught: unknown) => {
        if (active) {
          setError({
            days,
            message: caught instanceof Error ? caught.message : "Could not load recommendations.",
          });
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
          setRefreshing(false);
        }
      });
    return () => {
      active = false;
    };
  }, [days]);

  async function refresh() {
    setRefreshing(true);
    setError(null);
    try {
      setReport(await api.recommendations(days));
    } catch (caught) {
      setError({
        days,
        message: caught instanceof Error ? caught.message : "Could not load recommendations.",
      });
    } finally {
      setRefreshing(false);
    }
  }

  return (
    <div className="space-y-5">
      <section className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex gap-3">
            <span className="rounded-xl bg-blue-50 p-2.5 text-blue-700">
              <Lightbulb size={19} aria-hidden="true" />
            </span>
            <div>
              <h2 className="font-semibold text-slate-900">Household usage insights</h2>
              <p className="mt-1 text-sm text-slate-500">
                Clear suggestions based on recorded usage, period changes, and unusual patterns.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => void refresh()}
            disabled={refreshing || loading}
            className="flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw size={15} className={refreshing ? "animate-spin" : ""} aria-hidden="true" />
            Refresh insights
          </button>
        </div>
        {report && (
          <p className="mt-4 text-xs text-slate-500">
            {report.lookback_days}-day analysis · computed locally using transparent rules
          </p>
        )}
      </section>

      {error?.days === days ? (
        <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error.message}
        </p>
      ) : loading || report?.lookback_days !== days ? (
        <div className="space-y-3" aria-label="Loading recommendations">
          <div className="h-32 animate-pulse rounded-2xl bg-slate-200" />
          <div className="h-32 animate-pulse rounded-2xl bg-slate-200" />
        </div>
      ) : report ? (
        <>
          <div className="space-y-3">
            {report.recommendations.map((recommendation) => (
              <RecommendationCard key={recommendation.id} recommendation={recommendation} />
            ))}
          </div>
          <p className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs leading-5 text-slate-600">
            {report.disclaimer}
          </p>
        </>
      ) : null}
    </div>
  );
}

function RecommendationCard({ recommendation }: { recommendation: Recommendation }) {
  return (
    <article className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            {categoryLabels[recommendation.category]}
          </p>
          <h3 className="mt-1 font-semibold text-slate-900">{recommendation.title}</h3>
        </div>
        <span className={`rounded-full border px-2.5 py-1 text-xs font-semibold capitalize ${priorityStyles[recommendation.priority]}`}>
          {recommendation.priority} priority
        </span>
      </div>
      <p className="mt-3 text-sm leading-6 text-slate-600">{recommendation.description}</p>
      <p className="mt-3 text-sm leading-6 text-slate-600">
        <span className="font-semibold text-slate-700">Suggested next step:</span> {recommendation.action}
      </p>
      <p className="mt-2 text-xs leading-5 text-slate-500">
        <span className="font-semibold">Evidence:</span> {recommendation.evidence}
      </p>
    </article>
  );
}
