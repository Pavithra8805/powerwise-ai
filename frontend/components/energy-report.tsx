import { Download, FileText } from "lucide-react";
import { api } from "@/lib/api";

export function EnergyReport({ days }: { days: number }) {
  return (
    <section className="rounded-2xl border border-[var(--line)] bg-white p-5 shadow-sm sm:p-6">
      <div className="flex items-start gap-3">
        <span className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700">
          <FileText size={19} aria-hidden="true" />
        </span>
        <div>
          <h2 className="font-semibold text-slate-900">Energy usage CSV</h2>
          <p className="mt-1 text-sm leading-6 text-slate-600">
            Export a {days}-day summary and daily readings for your household. The file includes period
            totals and comparison fields for further analysis.
          </p>
        </div>
      </div>
      <a
        href={api.energyReportUrl(days)}
        className="mt-5 inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-700"
      >
        <Download size={16} aria-hidden="true" />
        Download CSV
      </a>
      <p className="mt-4 text-xs leading-5 text-slate-500">
        Days without recorded meter readings have blank consumption values; they are not reported as
        zero-use measurements.
      </p>
    </section>
  );
}
