"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  Plus,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import type { ApplianceInput, Simulation, Tariff } from "@/types/energy";

type EditableAppliance = ApplianceInput & { id: string };
type NumericApplianceField =
  | "power_rating_watts"
  | "quantity"
  | "current_hours_per_day"
  | "simulated_hours_per_day";

function createAppliance(): EditableAppliance {
  return {
    id: crypto.randomUUID(),
    name: "",
    power_rating_watts: 100,
    quantity: 1,
    current_hours_per_day: 1,
    simulated_hours_per_day: 1,
  };
}

function formatAmount(value: number) {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function SavingsSimulator({ onConfigureTariff }: { onConfigureTariff: () => void }) {
  const [tariff, setTariff] = useState<Tariff | null>(null);
  const [appliances, setAppliances] = useState<EditableAppliance[]>([]);
  const [daysPerMonth, setDaysPerMonth] = useState(30);
  const [result, setResult] = useState<Simulation | null>(null);
  const [loadingTariff, setLoadingTariff] = useState(true);
  const [calculating, setCalculating] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.tariff()
      .then((savedTariff) => {
        if (active) setTariff(savedTariff);
      })
      .catch((caught: unknown) => {
        if (active) setError(caught instanceof Error ? caught.message : "Could not load tariff settings.");
      })
      .finally(() => {
        if (active) setLoadingTariff(false);
      });
    return () => {
      active = false;
    };
  }, []);

  function updateName(index: number, name: string) {
    setAppliances((current) =>
      current.map((appliance, position) =>
        position === index ? { ...appliance, name } : appliance,
      ),
    );
    setResult(null);
  }

  function updateNumber(index: number, field: NumericApplianceField, value: string) {
    const number = value === "" ? 0 : Number(value);
    setAppliances((current) =>
      current.map((appliance, position) => {
        if (position !== index) return appliance;
        switch (field) {
          case "power_rating_watts":
            return { ...appliance, power_rating_watts: number };
          case "quantity":
            return { ...appliance, quantity: number };
          case "current_hours_per_day":
            return { ...appliance, current_hours_per_day: number };
          case "simulated_hours_per_day":
            return { ...appliance, simulated_hours_per_day: number };
        }
      }),
    );
    setResult(null);
  }

  async function calculate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setCalculating(true);
    try {
      const inputs = appliances.map((appliance) => ({
        name: appliance.name,
        power_rating_watts: appliance.power_rating_watts,
        quantity: appliance.quantity,
        current_hours_per_day: appliance.current_hours_per_day,
        simulated_hours_per_day: appliance.simulated_hours_per_day,
      }));
      setResult(await api.simulate(inputs, daysPerMonth));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not calculate the savings simulation.");
    } finally {
      setCalculating(false);
    }
  }

  return (
    <div className="space-y-5">
      <section className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700">
              <SlidersHorizontal size={19} aria-hidden="true" />
            </span>
            <div>
              <h2 className="font-semibold text-slate-900">Appliance usage scenario</h2>
              <p className="mt-1 text-sm text-slate-500">
                Compare current daily hours with the scenario you want to test.
              </p>
            </div>
          </div>
          <label className="space-y-1 text-xs font-medium text-slate-600">
            Days per month
            <input
              type="number"
              min="1"
              max="31"
              required
              value={daysPerMonth}
              onChange={(event) => {
                setDaysPerMonth(Number(event.target.value));
                setResult(null);
              }}
              className="block w-28 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-800"
            />
          </label>
        </div>

        <form onSubmit={calculate} className="space-y-4">
          {appliances.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 px-5 py-8 text-center">
              <p className="text-sm font-medium text-slate-700">Add an appliance to build a scenario</p>
              <p className="mt-1 text-xs text-slate-500">
                Use the appliance label, rated power, quantity, and daily hours from your own assumptions.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {appliances.map((appliance, index) => (
                <fieldset key={appliance.id} className="rounded-xl border border-slate-200 p-4">
                  <legend className="sr-only">Appliance {index + 1}</legend>
                  <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
                    <label className="space-y-1 text-xs font-medium text-slate-600">
                      Appliance
                      <input
                        type="text"
                        required
                        maxLength={80}
                        value={appliance.name}
                        onChange={(event) => updateName(index, event.target.value)}
                        placeholder="e.g. Ceiling fan"
                        className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-800"
                      />
                    </label>
                    <NumberField
                      label="Power rating (W)"
                      value={appliance.power_rating_watts}
                      min="0.01"
                      max="100000"
                      step="any"
                      onChange={(value) => updateNumber(index, "power_rating_watts", value)}
                    />
                    <NumberField
                      label="Quantity"
                      value={appliance.quantity}
                      min="1"
                      max="100"
                      step="1"
                      onChange={(value) => updateNumber(index, "quantity", value)}
                    />
                    <NumberField
                      label="Current hours/day"
                      value={appliance.current_hours_per_day}
                      min="0"
                      max="24"
                      step="0.25"
                      onChange={(value) => updateNumber(index, "current_hours_per_day", value)}
                    />
                    <div className="flex items-end gap-2">
                      <div className="min-w-0 flex-1">
                        <NumberField
                          label="Scenario hours/day"
                          value={appliance.simulated_hours_per_day}
                          min="0"
                          max="24"
                          step="0.25"
                          onChange={(value) => updateNumber(index, "simulated_hours_per_day", value)}
                        />
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setAppliances((current) => current.filter((item) => item.id !== appliance.id));
                          setResult(null);
                        }}
                        aria-label={`Remove ${appliance.name || `appliance ${index + 1}`}`}
                        className="mb-0.5 rounded-lg border border-slate-200 p-2 text-slate-500 hover:bg-red-50 hover:text-red-700"
                      >
                        <Trash2 size={16} aria-hidden="true" />
                      </button>
                    </div>
                  </div>
                </fieldset>
              ))}
            </div>
          )}

          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => {
                setAppliances((current) => [...current, createAppliance()]);
                setResult(null);
              }}
              className="flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Plus size={16} aria-hidden="true" />
              Add appliance
            </button>
            <button
              type="submit"
              disabled={calculating || loadingTariff || appliances.length === 0 || !tariff?.configured}
              className="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {calculating ? "Calculating…" : "Calculate scenario"}
            </button>
          </div>
        </form>

        {!loadingTariff && tariff && !tariff.configured && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3">
            <p className="text-sm text-amber-900">Set your household tariff to calculate estimated costs.</p>
            <button
              type="button"
              onClick={onConfigureTariff}
              className="text-sm font-semibold text-amber-900 underline underline-offset-2"
            >
              Configure tariff
            </button>
          </div>
        )}
        {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
      </section>

      {result && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <ResultCard label="Current use" value={`${result.current_consumption_kwh.toFixed(1)} kWh`} />
            <ResultCard label="Scenario use" value={`${result.simulated_consumption_kwh.toFixed(1)} kWh`} />
            <ResultCard
              label="Energy difference"
              value={`${result.consumption_savings_kwh > 0 ? "−" : result.consumption_savings_kwh < 0 ? "+" : ""}${Math.abs(result.consumption_savings_kwh).toFixed(1)} kWh`}
            />
            <ResultCard
              label="Estimated cost difference"
              value={`${result.estimated_cost_savings > 0 ? "−" : result.estimated_cost_savings < 0 ? "+" : ""}${formatAmount(Math.abs(result.estimated_cost_savings))}`}
            />
          </div>
          <section className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
            <div className="mb-4">
              <h2 className="font-semibold text-slate-900">Before-and-after monthly estimate</h2>
              <p className="mt-1 text-xs text-slate-500">
                Calculated from appliance ratings, quantities, usage assumptions, and your configured per-kWh rate.
              </p>
            </div>
            <div className="h-[240px] w-full" role="img" aria-label="Monthly current and simulated appliance consumption comparison">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={[
                    { period: "Current", consumption: result.current_consumption_kwh },
                    { period: "Scenario", consumption: result.simulated_consumption_kwh },
                  ]}
                  margin={{ top: 12, right: 12, left: 0, bottom: 0 }}
                >
                  <CartesianGrid vertical={false} stroke="#e9edf3" strokeDasharray="4 4" />
                  <XAxis dataKey="period" tickLine={false} axisLine={false} />
                  <YAxis tickLine={false} axisLine={false} unit=" kWh" width={54} />
                  <Tooltip formatter={(value) => [`${Number(value).toFixed(2)} kWh`, "Consumption"]} />
                  <Bar dataKey="consumption" fill="#2563eb" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-3 flex flex-wrap gap-3 text-sm text-slate-600">
              <p>Current cost: {formatAmount(result.current_estimated_cost)}</p>
              <p>Scenario cost: {formatAmount(result.simulated_estimated_cost)}</p>
              {result.estimated_cost_savings >= 0
                ? <ArrowDownRight className="text-emerald-700" aria-label="Estimated cost decrease" size={18} />
                : <ArrowUpRight className="text-orange-700" aria-label="Estimated cost increase" size={18} />}
              <span className="text-xs text-slate-500">Amounts use your billing currency.</span>
            </div>
          </section>
          <p className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm leading-6 text-blue-900">
            {result.disclaimer}
          </p>
        </>
      )}
    </div>
  );
}

function NumberField({
  label,
  value,
  min,
  max,
  step,
  onChange,
}: {
  label: string;
  value: number;
  min: string;
  max: string;
  step: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block space-y-1 text-xs font-medium text-slate-600">
      {label}
      <input
        type="number"
        required
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-800"
      />
    </label>
  );
}

function ResultCard({ label, value }: { label: string; value: string }) {
  return (
    <article className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 text-2xl font-semibold tracking-tight text-slate-900">{value}</p>
      <p className="mt-3 text-xs text-slate-500">Scenario estimate</p>
    </article>
  );
}
