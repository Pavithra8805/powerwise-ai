"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  BarChart3,
  Calculator,
  Bolt,
  CheckCircle2,
  Clock3,
  Database,
  FileDown,
  Home,
  Info,
  Lightbulb,
  SlidersHorizontal,
  RefreshCw,
  Upload,
} from "lucide-react";
import { ConsumptionChart } from "@/components/consumption-chart";
import { CsvImport } from "@/components/csv-import";
import { AnomaliesPanel } from "@/components/anomalies-panel";
import { BillForecast } from "@/components/bill-forecast";
import { EnergyReport } from "@/components/energy-report";
import { MetricCard } from "@/components/metric-card";
import { RecommendationsPanel } from "@/components/recommendations-panel";
import { ReadingForm } from "@/components/reading-form";
import { SavingsSimulator } from "@/components/savings-simulator";
import { api } from "@/lib/api";
import type { MeterReading, Overview } from "@/types/energy";

type Section =
  | "overview"
  | "analytics"
  | "anomalies"
  | "forecast"
  | "simulator"
  | "readings"
  | "recommendations"
  | "reports";
type DashboardData = { overview: Overview; readings: MeterReading[] };

const ranges = [7, 30, 90] as const;

const sectionTitles: Record<Section, string> = {
  overview: "Energy overview",
  analytics: "Energy analytics",
  anomalies: "Anomaly detection",
  forecast: "Bill forecast",
  simulator: "Savings simulator",
  readings: "Readings & imports",
  recommendations: "Usage recommendations",
  reports: "Reports & export",
};

const sectionDescriptions: Record<Section, string> = {
  overview: "Understand how your household electricity use changes over time.",
  analytics: "Review measured daily usage and historical period comparisons.",
  anomalies: "Find unusual consumption patterns in your recorded readings.",
  forecast: "Estimate month-end usage and bill using your configured tariff.",
  simulator: "Compare current appliance use with a scenario you choose.",
  readings: "Add meter readings or bring in your data from a CSV file.",
  recommendations: "Review explainable suggestions based on your household's recorded usage.",
  reports: "Download a CSV summary and daily readings for the selected period.",
};

async function fetchDashboardData(days: number): Promise<DashboardData> {
  const [overview, readings] = await Promise.all([
    api.overview(days),
    api.readings(12),
  ]);
  return { overview, readings };
}

function formatDay(value: string) {
  return new Date(`${value}T12:00:00`).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function formatSource(source: MeterReading["source"]) {
  return source === "demo" ? "Demo data" : source === "csv" ? "CSV import" : "Manual";
}

export function Dashboard() {
  const [section, setSection] = useState<Section>("overview");
  const [days, setDays] = useState<number>(30);
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);

  const loadData = useCallback(async (background = false) => {
    if (background) setRefreshing(true);
    else setLoading(true);
    setError("");
    try {
      setData(await fetchDashboardData(days));
      setUpdatedAt(new Date());
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load energy data.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [days]);

  useEffect(() => {
    let active = true;
    fetchDashboardData(days)
      .then((nextData) => {
        if (active) {
          setData(nextData);
          setUpdatedAt(new Date());
          setError("");
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(caught instanceof Error ? caught.message : "Could not load energy data.");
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

  const maxDay = useMemo(
    () => data?.overview.daily.reduce((max, item) => Math.max(max, item.consumption_kwh), 0) ?? 0,
    [data],
  );

  const navigation: Array<{ id: Section; label: string; icon: typeof Home }> = [
    { id: "overview", label: "Overview", icon: Home },
    { id: "analytics", label: "Energy analytics", icon: BarChart3 },
    { id: "anomalies", label: "Anomaly detection", icon: AlertTriangle },
    { id: "forecast", label: "Bill forecast", icon: Calculator },
    { id: "simulator", label: "Savings simulator", icon: SlidersHorizontal },
    { id: "readings", label: "Readings & imports", icon: Database },
    { id: "recommendations", label: "Recommendations", icon: Lightbulb },
    { id: "reports", label: "Reports & export", icon: FileDown },
  ];

  return (
    <div className="min-h-screen md:flex">
      <aside className="flex shrink-0 flex-col bg-[var(--navy)] text-white md:sticky md:top-0 md:h-screen md:w-[250px]">
        <div className="flex items-center gap-3 px-5 py-5 md:px-6 md:py-7">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/20 text-blue-300">
            <Bolt size={22} fill="currentColor" aria-hidden="true" />
          </span>
          <div>
            <p className="text-[15px] font-semibold tracking-wide">PowerWise</p>
            <p className="text-[11px] text-slate-400">ENERGY INTELLIGENCE</p>
          </div>
        </div>
        <nav aria-label="Main navigation" className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col md:px-3 md:py-4">
          <p className="hidden px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500 md:block">
            Workspace
          </p>
          {navigation.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setSection(id)}
              aria-current={section === id ? "page" : undefined}
              className={`flex shrink-0 items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm transition ${
                section === id
                  ? "bg-blue-500/15 font-medium text-blue-200"
                  : "text-slate-300 hover:bg-white/5 hover:text-white"
              }`}
            >
              <Icon size={17} aria-hidden="true" />
              {label}
            </button>
          ))}
        </nav>
        <div className="mt-auto hidden px-5 pb-6 md:block">
          <div className="rounded-xl border border-white/10 bg-white/5 p-4">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-200">
              <CheckCircle2 size={15} className="text-emerald-400" aria-hidden="true" />
              Demo workspace
            </div>
            <p className="mt-2 text-xs leading-5 text-slate-400">
              Sample readings are labelled and can be replaced with your own data.
            </p>
          </div>
        </div>
      </aside>

      <main className="min-w-0 flex-1">
        <header className="sticky top-0 z-10 flex min-h-[72px] items-center justify-between border-b border-[var(--line)] bg-white/95 px-5 backdrop-blur md:px-8">
          <div className="flex min-w-0 items-center gap-2 text-sm text-slate-500">
            <span className="hidden sm:inline">Household</span>
            <span className="font-semibold text-slate-800">
              {data?.overview.household_name ?? "Demo household"}
            </span>
          </div>
          <div className="flex items-center gap-3">
            {updatedAt && (
              <span className="hidden items-center gap-1.5 text-xs text-slate-500 lg:flex">
                <Clock3 size={14} aria-hidden="true" />
                Updated {updatedAt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
              </span>
            )}
            <button
              type="button"
              onClick={() => void loadData(true)}
              disabled={refreshing}
              aria-label="Refresh dashboard data"
              className="flex h-9 items-center gap-2 rounded-lg border border-slate-200 px-3 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              <RefreshCw size={15} className={refreshing ? "animate-spin" : ""} aria-hidden="true" />
              <span className="hidden sm:inline">Refresh</span>
            </button>
          </div>
        </header>

        <div className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6 md:px-8 md:py-8">
          <div className="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <p className="text-sm font-medium text-blue-700">HOUSEHOLD ENERGY</p>
              <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 md:text-[28px]">
                {sectionTitles[section]}
              </h1>
              <p className="mt-1 text-sm text-slate-500">{sectionDescriptions[section]}</p>
            </div>
            {(section === "overview" || section === "analytics" || section === "recommendations" || section === "reports") && (
              <div className="flex w-fit items-center gap-1 rounded-xl border border-slate-200 bg-white p-1">
                {ranges.map((range) => (
                  <button
                    key={range}
                    type="button"
                    onClick={() => {
                      if (range !== days) setRefreshing(true);
                      setDays(range);
                    }}
                    aria-pressed={days === range}
                    className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      days === range ? "bg-slate-900 text-white" : "text-slate-500 hover:bg-slate-100"
                    }`}
                  >
                    {range} days
                  </button>
                ))}
              </div>
            )}
          </div>

          {data?.overview.demo_data && (
            <div className="mb-5 flex items-start gap-3 rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900">
              <Activity className="mt-0.5 shrink-0 text-blue-700" size={17} aria-hidden="true" />
              <p>
                <span className="font-semibold">Demonstration data:</span> synthetic readings are shown to make the dashboard useful immediately. They are not actual meter measurements.
              </p>
            </div>
          )}

          {error && (
            <div role="alert" className="mb-5 flex flex-col gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800 sm:flex-row sm:items-center sm:justify-between">
              <p>{error}</p>
              <button
                type="button"
                onClick={() => void loadData()}
                className="w-fit rounded-lg border border-red-200 bg-white px-3 py-2 font-semibold hover:bg-red-100"
              >
                Try again
              </button>
            </div>
          )}

          {loading && !data ? (
            <div className="space-y-5" aria-label="Loading dashboard">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                {Array.from({ length: 4 }, (_, index) => (
                  <div key={index} className="h-36 animate-pulse rounded-2xl bg-slate-200" />
                ))}
              </div>
              <div className="h-[390px] animate-pulse rounded-2xl bg-slate-200" />
            </div>
          ) : !data && !error ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-14 text-center">
              <Database className="mx-auto text-slate-400" size={28} aria-hidden="true" />
              <h2 className="mt-3 font-semibold text-slate-800">No readings yet</h2>
              <p className="mt-1 text-sm text-slate-500">Add a reading or import a CSV to start exploring your energy use.</p>
            </div>
          ) : data ? (
            <>
              {(section === "overview" || section === "analytics") && (
                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                  <MetricCard
                    label={`Consumption · ${days} days`}
                    value={`${data.overview.total_consumption_kwh.toLocaleString(undefined, { maximumFractionDigits: 1 })} kWh`}
                    detail={`${data.overview.reading_count} readings in the selected period`}
                    icon={Bolt}
                    tone="blue"
                  />
                  <MetricCard
                    label="Daily average"
                    value={`${data.overview.average_daily_kwh.toFixed(1)} kWh`}
                    detail="Average across the selected calendar days"
                    icon={Activity}
                    tone="green"
                  />
                  <MetricCard
                    label="vs. previous period"
                    value={data.overview.change_percent === null ? "—" : `${Math.abs(data.overview.change_percent).toFixed(1)}%`}
                    detail={data.overview.change_percent === null
                      ? "No previous-period readings to compare"
                      : `${data.overview.change_percent > 0 ? "Higher" : data.overview.change_percent < 0 ? "Lower" : "Unchanged"} than the previous ${days} days`}
                    icon={data.overview.change_percent !== null && data.overview.change_percent > 0 ? ArrowUpRight : ArrowDownRight}
                    tone={data.overview.change_percent !== null && data.overview.change_percent > 0 ? "orange" : "green"}
                  />
                  <MetricCard
                    label="Highest daily use"
                    value={`${maxDay.toFixed(1)} kWh`}
                    detail="Peak recorded day in this selected period"
                    icon={BarChart3}
                    tone="orange"
                  />
                </div>
              )}

              {(section === "overview" || section === "analytics") && (
                <section className="mt-5 rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
                  <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <h2 className="font-semibold text-slate-900">Consumption trend</h2>
                      <p className="mt-1 text-xs text-slate-500">Daily electricity consumption · kilowatt-hours (kWh)</p>
                    </div>
                    <span className="rounded-lg bg-blue-50 px-2.5 py-1.5 text-xs font-medium text-blue-700">
                      {days}-day view
                    </span>
                  </div>
                  {data.overview.reading_count === 0 ? (
                    <div className="flex h-[280px] flex-col items-center justify-center text-center">
                      <BarChart3 className="text-slate-300" size={32} aria-hidden="true" />
                      <p className="mt-3 text-sm font-medium text-slate-700">No readings in this period</p>
                      <p className="mt-1 text-xs text-slate-500">Add readings or choose a wider date range.</p>
                    </div>
                  ) : <ConsumptionChart data={data.overview.daily} />}
                  <div className="mt-3 flex items-center gap-2 text-xs text-slate-500">
                    <span className="h-2.5 w-2.5 rounded-full bg-blue-600" aria-hidden="true" />
                    Daily consumption
                    {data.overview.previous_period_kwh > 0 && (
                      <span className="ml-auto">Previous period: {data.overview.previous_period_kwh.toFixed(1)} kWh</span>
                    )}
                  </div>
                </section>
              )}

              {section === "overview" && (
                <section className="mt-5 rounded-2xl border border-[var(--line)] bg-white shadow-sm">
                  <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4 sm:px-6">
                    <div>
                      <h2 className="font-semibold text-slate-900">Recent readings</h2>
                      <p className="mt-1 text-xs text-slate-500">Latest meter records, including their source</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSection("readings")}
                      className="text-sm font-semibold text-blue-700 hover:text-blue-800"
                    >
                      Manage data
                    </button>
                  </div>
                  <ReadingTable readings={data.readings.slice(0, 5)} />
                </section>
              )}

              {section === "readings" && (
                <div className="grid gap-5 xl:grid-cols-[0.9fr_1.1fr]">
                  <section className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
                    <div className="mb-5 flex items-center gap-3">
                      <span className="rounded-xl bg-blue-50 p-2.5 text-blue-700"><Database size={18} aria-hidden="true" /></span>
                      <div>
                        <h2 className="font-semibold text-slate-900">Add a reading</h2>
                        <p className="text-xs text-slate-500">Enter your household meter data</p>
                      </div>
                    </div>
                    <ReadingForm onAdded={() => void loadData(true)} />
                  </section>
                  <section className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
                    <div className="mb-5 flex items-center gap-3">
                      <span className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700"><Upload size={18} aria-hidden="true" /></span>
                      <div>
                        <h2 className="font-semibold text-slate-900">Import from CSV</h2>
                        <p className="text-xs text-slate-500">Review valid and duplicate rows before saving</p>
                      </div>
                    </div>
                    <CsvImport onImported={() => void loadData(true)} />
                  </section>
                  <section className="overflow-hidden rounded-2xl border border-[var(--line)] bg-white shadow-sm xl:col-span-2">
                    <div className="border-b border-slate-100 px-5 py-4 sm:px-6">
                      <h2 className="font-semibold text-slate-900">Latest meter records</h2>
                    </div>
                    <ReadingTable readings={data.readings} />
                  </section>
                </div>
              )}

              {section === "analytics" && (
                <section className="mt-5 rounded-2xl border border-blue-100 bg-blue-50/70 p-5 sm:p-6">
                  <h2 className="font-semibold text-slate-900">How to read this view</h2>
                  <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
                    Each point is the total of readings recorded on that UTC calendar day. Days without readings are shown as zero, not estimated. The period comparison uses the same number of calendar days immediately before the selected range.
                  </p>
                </section>
              )}

              {section === "anomalies" && <AnomaliesPanel />}

              {section === "recommendations" && <RecommendationsPanel days={days} />}

              {section === "reports" && <EnergyReport days={days} />}

              {section === "forecast" && <BillForecast />}

              {section === "simulator" && (
                <SavingsSimulator onConfigureTariff={() => setSection("forecast")} />
              )}
            </>
          ) : null}
          <footer className="mt-8 flex items-center justify-center gap-2 pb-3 text-xs text-slate-400">
            <Info size={13} aria-hidden="true" />
            Measured data, forecasts, anomaly signals, and simulations are labelled separately.
          </footer>
        </div>
      </main>
    </div>
  );
}

function ReadingTable({ readings }: { readings: MeterReading[] }) {
  if (readings.length === 0) {
    return (
      <div className="px-6 py-10 text-center">
        <Database className="mx-auto text-slate-300" size={25} aria-hidden="true" />
        <p className="mt-2 text-sm font-medium text-slate-700">No readings to display</p>
        <p className="mt-1 text-xs text-slate-500">Your imported or manually added readings will appear here.</p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-left text-sm">
        <thead className="bg-slate-50 text-xs font-medium uppercase tracking-wide text-slate-500">
          <tr>
            <th className="px-5 py-3 sm:px-6">Reading date</th>
            <th className="px-5 py-3">Consumption</th>
            <th className="px-5 py-3 sm:px-6">Source</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {readings.map((reading) => (
            <tr key={reading.id}>
              <td className="px-5 py-3.5 text-slate-700 sm:px-6">{formatDay(reading.timestamp.slice(0, 10))}</td>
              <td className="px-5 py-3.5 font-medium text-slate-900">{reading.consumption_kwh.toFixed(2)} kWh</td>
              <td className="px-5 py-3.5 sm:px-6">
                <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                  reading.source === "demo" ? "bg-blue-50 text-blue-700" : reading.source === "csv" ? "bg-violet-50 text-violet-700" : "bg-emerald-50 text-emerald-700"
                }`}>
                  {formatSource(reading.source)}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
