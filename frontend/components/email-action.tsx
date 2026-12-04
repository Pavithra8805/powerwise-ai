"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";

type ActionMode = "verify" | "reset";

export function EmailAction({
  mode,
  token,
}: {
  mode: ActionMode;
  token: string;
}) {
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  async function verify() {
    setError("");
    setBusy(true);
    try {
      await api.verifyEmail(token);
      setStatus("Your email address is verified. You can now sign in.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not verify this email address.");
    } finally {
      setBusy(false);
    }
  }

  async function resetPassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (password !== confirmation) {
      setError("The passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await api.confirmPasswordReset(token, password);
      setStatus("Your password has been reset. You can now sign in.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not reset the password.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="text-xl font-semibold text-slate-900">
          {mode === "verify" ? "Verify your email" : "Choose a new password"}
        </h1>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          {mode === "verify"
            ? "Confirm this email address to activate your PowerWise AI account."
            : "Your reset link can only be used once and expires after one hour."}
        </p>

        {error && (
          <p role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
            {error}
          </p>
        )}
        {status ? (
          <div className="mt-5">
            <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
              {status}
            </p>
            <Link href="/app" className="mt-4 inline-block text-sm font-semibold text-blue-700 hover:text-blue-800">
              Return to sign in
            </Link>
          </div>
        ) : !token ? (
          <p role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
            This link is missing its token. Request a new email and try again.
          </p>
        ) : mode === "verify" ? (
          <button
            type="button"
            disabled={busy}
            onClick={verify}
            className="mt-5 w-full rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {busy ? "Verifying…" : "Verify email"}
          </button>
        ) : (
          <form onSubmit={resetPassword} className="mt-5 space-y-4">
            <label className="block space-y-1.5 text-sm font-medium text-slate-700">
              New password
              <input
                type="password"
                autoComplete="new-password"
                minLength={12}
                maxLength={128}
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2.5 font-normal"
              />
            </label>
            <label className="block space-y-1.5 text-sm font-medium text-slate-700">
              Confirm new password
              <input
                type="password"
                autoComplete="new-password"
                minLength={12}
                maxLength={128}
                required
                value={confirmation}
                onChange={(event) => setConfirmation(event.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2.5 font-normal"
              />
            </label>
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {busy ? "Saving…" : "Reset password"}
            </button>
          </form>
        )}
      </section>
    </main>
  );
}
