"use client";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";

type ReadingFormProps = {
  onAdded: () => void;
};

function localDateTimeValue() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}T${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
}

export function ReadingForm({ onAdded }: ReadingFormProps) {
  const [date, setDate] = useState("");
  const [consumption, setConsumption] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSaving(true);
    try {
      await api.addReading(new Date(date).toISOString(), Number(consumption));
      setConsumption("");
      onAdded();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not save this reading.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="space-y-1.5 text-sm font-medium text-slate-700">
          Reading date & time
          <input
            type="datetime-local"
            required
            value={date}
            onFocus={() => {
              if (!date) setDate(localDateTimeValue());
            }}
            onChange={(event) => setDate(event.target.value)}
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-slate-800"
          />
        </label>
        <label className="space-y-1.5 text-sm font-medium text-slate-700">
          Consumption (kWh)
          <input
            type="number"
            min="0"
            max="100000"
            step="0.01"
            required
            value={consumption}
            onChange={(event) => setConsumption(event.target.value)}
            placeholder="e.g. 8.75"
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-slate-800"
          />
        </label>
      </div>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <button
        type="submit"
        disabled={saving}
        className="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {saving ? "Saving…" : "Add meter reading"}
      </button>
    </form>
  );
}
