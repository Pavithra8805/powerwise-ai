import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  Bolt,
  FileDown,
  Lightbulb,
  ShieldCheck,
} from "lucide-react";

const weeklyBars = [
  { day: "Mon", height: "38%" },
  { day: "Tue", height: "54%" },
  { day: "Wed", height: "47%" },
  { day: "Thu", height: "72%" },
  { day: "Fri", height: "61%" },
  { day: "Sat", height: "89%" },
  { day: "Sun", height: "68%" },
];

export function LandingPage() {
  return (
    <main className="min-h-screen bg-white text-slate-900">
      <header className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5 lg:px-8">
        <Link href="/" className="flex items-center gap-3" aria-label="PowerWise AI home">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 text-white">
            <Bolt size={21} fill="currentColor" aria-hidden="true" />
          </span>
          <span className="text-lg font-bold tracking-tight">
            PowerWise <span className="text-blue-600">AI</span>
          </span>
        </Link>

        <nav className="hidden items-center gap-8 text-sm font-medium text-slate-600 md:flex" aria-label="Main navigation">
          <Link href="#features" className="transition hover:text-slate-900">Features</Link>
          <Link href="#how-it-works" className="transition hover:text-slate-900">How it works</Link>
        </nav>

        <div className="flex items-center gap-3">
          <Link
            href="/app"
            className="hidden rounded-xl px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 sm:inline-flex"
          >
            Sign in
          </Link>
          <Link
            href="/register"
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700"
          >
            Get started
            <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </div>
      </header>

      <section className="overflow-hidden bg-slate-50">
        <div className="mx-auto grid max-w-7xl items-center gap-14 px-6 py-16 md:py-20 lg:grid-cols-2 lg:px-8 lg:py-24">
          <div className="max-w-2xl">
            <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-blue-100 bg-white px-3.5 py-2 text-sm font-medium text-blue-800 shadow-sm">
              <span className="h-2 w-2 rounded-full bg-emerald-500" aria-hidden="true" />
              A clearer view of home energy
            </div>
            <h1 className="text-4xl font-bold leading-tight tracking-tight text-slate-950 sm:text-5xl lg:text-6xl">
              Make every kilowatt-hour{" "}
              <span className="text-blue-600">work smarter.</span>
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-8 text-slate-600">
              Turn household meter readings into clear usage patterns, bill
              forecasts, and practical ways to save.
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link
                href="/register"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700"
              >
                Create your account
                <ArrowRight size={17} aria-hidden="true" />
              </Link>
              <Link
                href="/app"
                className="inline-flex items-center justify-center rounded-xl border border-slate-200 bg-white px-5 py-3 text-sm font-semibold text-slate-700 transition hover:border-slate-300 hover:bg-slate-50"
              >
                Sign in
              </Link>
            </div>
            <div className="mt-7 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-slate-500">
              <span className="inline-flex items-center gap-2">
                <ShieldCheck size={16} className="text-emerald-600" aria-hidden="true" />
                Private household workspace
              </span>
              <span>Import your own readings</span>
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-xl">
            <div className="absolute -left-8 top-12 h-32 w-32 rounded-full bg-blue-200/60 blur-3xl" aria-hidden="true" />
            <div className="absolute -right-5 bottom-8 h-36 w-36 rounded-full bg-emerald-100/80 blur-3xl" aria-hidden="true" />
            <div className="relative rounded-3xl border border-slate-200 bg-white p-5 shadow-xl shadow-slate-900/5 sm:p-7">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="text-sm font-medium text-slate-500">Illustrative preview</p>
                  <h2 className="mt-1 text-xl font-bold tracking-tight text-slate-900">Your energy overview</h2>
                </div>
                <span className="rounded-lg bg-blue-50 p-2.5 text-blue-700">
                  <BarChart3 size={20} aria-hidden="true" />
                </span>
              </div>
              <div className="mt-7 grid grid-cols-2 gap-3">
                <div className="rounded-2xl bg-slate-50 p-4">
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Weekly usage</p>
                  <p className="mt-2 text-2xl font-bold text-slate-900">128 <span className="text-sm font-semibold text-slate-500">kWh</span></p>
                </div>
                <div className="rounded-2xl bg-emerald-50 p-4">
                  <p className="text-xs font-medium uppercase tracking-wide text-emerald-800">Estimated cost</p>
                  <p className="mt-2 text-2xl font-bold text-emerald-900">$34.20</p>
                </div>
              </div>
              <div className="mt-6 rounded-2xl border border-slate-100 p-4 sm:p-5">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-semibold text-slate-800">Daily consumption</p>
                  <p className="text-xs text-slate-500">Sample data</p>
                </div>
                <div
                  className="mt-5 flex h-36 items-end justify-between gap-2"
                  role="img"
                  aria-label="Illustrative weekly energy usage chart"
                >
                  {weeklyBars.map((bar, index) => (
                    <div key={bar.day} className="flex h-full flex-1 flex-col items-center justify-end gap-2">
                      <div
                        className={`w-full max-w-8 rounded-t-md ${index === 5 ? "bg-blue-600" : "bg-blue-200"}`}
                        style={{ height: bar.height }}
                        aria-hidden="true"
                      />
                      <span className="text-[11px] text-slate-500">{bar.day}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div className="mt-4 flex items-start gap-3 rounded-2xl border border-amber-100 bg-amber-50 p-4">
                <Lightbulb size={18} className="mt-0.5 shrink-0 text-amber-700" aria-hidden="true" />
                <p className="text-sm leading-6 text-amber-950">
                  Spot usage patterns and get recommendations based on your own readings.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="features" className="mx-auto max-w-7xl px-6 py-16 lg:px-8 lg:py-20">
        <div className="max-w-2xl">
          <p className="text-sm font-semibold uppercase tracking-wider text-blue-700">Built for your household</p>
          <h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-950 sm:text-4xl">
            Understand your energy, not just your bill.
          </h2>
          <p className="mt-4 text-base leading-7 text-slate-600">
            Bring your readings together and turn them into insights you can use.
          </p>
        </div>
        <div className="mt-10 grid gap-5 md:grid-cols-3">
          <article className="rounded-2xl border border-slate-200 p-6">
            <span className="inline-flex rounded-xl bg-blue-50 p-3 text-blue-700">
              <BarChart3 size={21} aria-hidden="true" />
            </span>
            <h3 className="mt-5 text-lg font-semibold text-slate-900">See usage patterns</h3>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Explore daily consumption, compare periods, and spot unusual changes in your household data.
            </p>
          </article>
          <article className="rounded-2xl border border-slate-200 p-6">
            <span className="inline-flex rounded-xl bg-emerald-50 p-3 text-emerald-700">
              <Lightbulb size={21} aria-hidden="true" />
            </span>
            <h3 className="mt-5 text-lg font-semibold text-slate-900">Find practical next steps</h3>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Get explainable recommendations and compare appliance scenarios with the savings simulator.
            </p>
          </article>
          <article className="rounded-2xl border border-slate-200 p-6">
            <span className="inline-flex rounded-xl bg-violet-50 p-3 text-violet-700">
              <FileDown size={21} aria-hidden="true" />
            </span>
            <h3 className="mt-5 text-lg font-semibold text-slate-900">Plan with confidence</h3>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Forecast monthly usage and bills, then export clear reports for later reference.
            </p>
          </article>
        </div>
      </section>

      <section id="how-it-works" className="bg-slate-50">
        <div className="mx-auto max-w-7xl px-6 py-16 lg:px-8 lg:py-20">
          <div className="grid gap-10 lg:grid-cols-[0.8fr_1.2fr] lg:items-start">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wider text-blue-700">Simple to get started</p>
              <h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-950">
                From readings to useful insights in three steps.
              </h2>
            </div>
            <ol className="grid gap-4 sm:grid-cols-3">
              <li className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
                <span className="text-sm font-bold text-blue-700">01</span>
                <h3 className="mt-3 font-semibold text-slate-900">Add your readings</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">Enter meter readings or import a CSV file.</p>
              </li>
              <li className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
                <span className="text-sm font-bold text-blue-700">02</span>
                <h3 className="mt-3 font-semibold text-slate-900">Explore your patterns</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">Review analytics, anomalies, and forecasts.</p>
              </li>
              <li className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
                <span className="text-sm font-bold text-blue-700">03</span>
                <h3 className="mt-3 font-semibold text-slate-900">Choose what to change</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">Use recommendations and scenarios to plan.</p>
              </li>
            </ol>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-6 py-16 lg:px-8 lg:py-20">
        <div className="flex flex-col gap-6 rounded-3xl bg-slate-900 px-7 py-10 text-white sm:px-10 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <div className="flex items-center gap-2 text-sm font-semibold text-blue-200">
              <Bolt size={16} fill="currentColor" aria-hidden="true" />
              PowerWise AI
            </div>
            <h2 className="mt-3 text-2xl font-bold tracking-tight sm:text-3xl">
              Make your next energy decision an informed one.
            </h2>
            <p className="mt-3 text-sm leading-6 text-slate-300">
              Start with the readings you already have. Your household workspace stays private.
            </p>
          </div>
          <Link
            href="/register"
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-white px-5 py-3 text-sm font-semibold text-slate-900 transition hover:bg-blue-50"
          >
            Get started
            <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </div>
      </section>

      <footer className="border-t border-slate-200">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-6 py-6 text-sm text-slate-500 sm:flex-row sm:items-center sm:justify-between lg:px-8">
          <p>© {new Date().getFullYear()} PowerWise AI</p>
          <p>Clearer energy insights for your household.</p>
        </div>
      </footer>
    </main>
  );
}
