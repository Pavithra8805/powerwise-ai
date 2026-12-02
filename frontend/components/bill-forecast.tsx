"use client";

import { useEffect, useState, type FormEvent } from "react";
import { BadgeDollarSign, Calculator, Save, TrendingUp } from "lucide-react";
import { ForecastChart } from "@/components/forecast-chart";
import { MetricCard } from "@/components/metric-card";
import { api } from "@/lib/api";
import type { Forecast, Tariff } from "@/types/energy";

function formatAmount(value: number) {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function BillForecast() {
  const [tariff, setTariff] = useState<Tariff | null>(null);
  const [forecast, setForecast] = useState<Forecast | null>(null);
  const [rate, setRate] = useState("");
  const [fixed, setFixed] = useState("0");
  const [additional, setAdditional] = useState("0");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const savedTariff = await api.tariff();
        if (!active) return;
        setTariff(savedTariff);
        if (savedTariff.configured) {
          setRate(String(savedTariff.rate_per_kwh));
          setFixed(String(savedTariff.fixed_charge ?? 0));
          setAdditional(String(savedTariff.additional_charges ?? 0));
          const currentForecast = await api.forecast();
          if (active) setForecast(currentForecast);
        }
      } catch (caught) {
        if (active) setError(caught instanceof Error ? caught.message : "Could not load tariff settings.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  async function saveTariff(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setStatus("");
    try {
      const saved = await api.saveTariff({
        rate_per_kwh: Number(rate),
        fixed_charge: Number(fixed || 0),
        additional_charges: Number(additional || 0),
      });
      setTariff(saved);
      setForecast(await api.forecast());
      setStatus("Tariff saved. Forecast updated using the recorded readings.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save your tariff.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-5">
      <section className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
        <div className="mb-5 flex items-center gap-3">
          <span className="rounded-xl bg-blue-50 p-2.5 text-blue-700">
            <Calculator size={19} aria-hidden="true" />
          </span>
          <div>
            <h2 className="font-semibold text-slate-900">Your electricity tariff</h2>
            <p className="mt-1 text-sm text-slate-500">
              Estimates use your configured rate and billing charges. No default rate is assumed.
            </p>
          </div>
        </div>
        <form onSubmit={saveTariff} className="space-y-4">
          <div className="grid gap-3 md:grid-cols-3">
            <label className="space-y-1.5 text-sm font-medium text-slate-700">
              Rate per kWh
              <input
                type="number"
                required
                min="0.0001"
                max="100000"
                step="any"
                value={rate}
                onChange={(event) => setRate(event.target.value)}
                placeholder="Enter your rate"
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5"
              />
            </label>
            <label className="space-y-1.5 text-sm font-medium text-slate-700">
              Fixed monthly charge
              <input
                type="number"
                min="0"
                max="1000000"
                step="any"
                value={fixed}
                onChange={(event) => setFixed(event.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5"
              />
            </label>
            <label className="space-y-1.5 text-sm font-medium text-slate-700">
              Other monthly charges
              <input
                type="number"
                min="0"
                max="1000000"
                step="any"
                value={additional}
                onChange={(event) => setAdditional(event.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5"
              />
            </label>
          </div>
          <p className="text-xs leading-5 text-slate-500">
            Enter amounts in your billing currency. The calculation applies one per-kWh rate plus the two monthly charges; tiered tariffs, taxes, and billing-period adjustments are not included.
          </p>
          {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
          {status && <p role="status" className="text-sm text-emerald-700">{status}</p>}
          <button
            type="submit"
            disabled={saving || loading}
            className="flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Save size={16} aria-hidden="true" />
            {saving ? "Saving…" : "Save tariff & update forecast"}
          </button>
        </form>
      </section>

      {error && !tariff && (
        <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</p>
      )}
      {loading ? (
        <div className="grid gap-4 sm:grid-cols-3" aria-label="Loading forecast">
          {[0, 1, 2].map((item) => <div key={item} className="h-36 animate-pulse rounded-2xl bg-slate-200" />)}
        </div>
      ) : tariff?.configured && forecast ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              label="Measured this month"
              value={`${forecast.current_period_consumption_kwh.toFixed(1)} kWh`}
              detail={`${forecast.elapsed_days} calendar days elapsed; based only on recorded readings`}
              icon={BadgeDollarSign}
              tone="blue"
            />
            <MetricCard
              label="Projected monthly use"
              value={`${forecast.predicted_monthly_consumption_kwh.toFixed(1)} kWh`}
              detail={`${forecast.forecast_additional_consumption_kwh.toFixed(1)} kWh forecast for ${forecast.remaining_days} remaining days`}
              icon={TrendingUp}
              tone="green"
            />
            <MetricCard
              label="Estimated monthly bill"
              value={formatAmount(forecast.estimated_monthly_bill)}
              detail="In the same currency as your configured tariff"
              icon={Calculator}
              tone="orange"
            />
            <MetricCard
              label="vs. previous month"
              value={forecast.change_percent === null ? "—" : `${Math.abs(forecast.change_percent).toFixed(1)}%`}
              detail={forecast.previous_month_consumption_kwh === 0
                ? "No recorded readings for the previous calendar month"
                : `${forecast.change_percent !== null && forecast.change_percent > 0 ? "Higher" : "Lower"} projected usage than last month`}
              icon={TrendingUp}
              tone="blue"
            />
          </div>
          <section className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
            <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="font-semibold text-slate-900">Monthly consumption forecast</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Solid line is recorded use; dashed line is forecast daily consumption.
                </p>
              </div>
              <span className="rounded-lg bg-amber-50 px-2.5 py-1.5 text-xs font-medium text-amber-800">
                {forecast.forecast_method === "linear_regression" ? "Linear regression" : "Historical average"} · {forecast.training_days} observed days
              </span>
            </div>
            <ForecastChart data={forecast.daily} />
            <div className="mt-3 flex flex-wrap gap-5 text-xs text-slate-500">
              <span className="flex items-center gap-2"><span className="h-0.5 w-4 bg-blue-600" />Measured data</span>
              <span className="flex items-center gap-2"><span className="h-0.5 w-4 border-t-2 border-dashed border-amber-600" />Forecast data</span>
            </div>
          </section>
          <p className="rounded-xl border border-amber-100 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-900">
            {forecast.disclaimer}
          </p>
        </>
      ) : !loading && !error ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white px-5 py-6 text-sm text-slate-600">
          Configure your per-kWh rate to generate a bill forecast. No tariff or bill amount is fabricated.
        </div>
      ) : null}
    </div>
  );
}
