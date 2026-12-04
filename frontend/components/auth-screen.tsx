"use client";

import { useState, type FormEvent } from "react";
import { Bolt, LockKeyhole } from "lucide-react";
import { ApiError, api } from "@/lib/api";
import type { AuthenticatedUser } from "@/types/energy";

type AuthMode = "sign-in" | "register" | "forgot-password";

export function AuthScreen({
  onAuthenticated,
  initialError = "",
  initialMode = "sign-in",
}: {
  onAuthenticated: (user: AuthenticatedUser) => void;
  initialError?: string;
  initialMode?: "sign-in" | "register";
}) {
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [name, setName] = useState("");
  const [householdName, setHouseholdName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [canResendVerification, setCanResendVerification] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (mode === "register") {
        await api.register({
            name,
            email,
            password,
            household_name: householdName,
        });
        setNotice("If this email needs verification, a link has been sent. If you already have an account, sign in or reset your password.");
      } else if (mode === "forgot-password") {
        await api.requestPasswordReset(email);
        setNotice("If an account exists for that email, a password reset link has been sent.");
      } else {
        onAuthenticated(await api.login(email, password));
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not sign in.");
      setCanResendVerification(
        caught instanceof ApiError
          && caught.status === 403
          && caught.message === "Verify your email address before signing in."
          && mode === "sign-in",
      );
    } finally {
      setBusy(false);
    }
  }

  function changeMode(nextMode: AuthMode) {
    setMode(nextMode);
    setError("");
    setNotice("");
    setCanResendVerification(false);
  }

  async function resendVerification() {
    setError("");
    setBusy(true);
    try {
      await api.resendVerification(email);
      setNotice("If this account needs verification, a new link has been sent.");
      setCanResendVerification(false);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not resend the verification email.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-10">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-7 flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
            <Bolt size={22} fill="currentColor" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-xl font-semibold text-slate-900">PowerWise AI</h1>
            <p className="text-sm text-slate-500">Private household energy insights</p>
          </div>
        </div>

        {mode === "forgot-password" ? (
          <button
            type="button"
            onClick={() => changeMode("sign-in")}
            className="mb-6 text-sm font-semibold text-blue-700 hover:text-blue-800"
          >
            Back to sign in
          </button>
        ) : (
          <div className="mb-6 grid grid-cols-2 rounded-xl bg-slate-100 p-1" role="tablist" aria-label="Account options">
            {(["sign-in", "register"] as const).map((option) => (
              <button
                key={option}
                type="button"
                role="tab"
                aria-selected={mode === option}
                onClick={() => changeMode(option)}
                className={`rounded-lg px-3 py-2 text-sm font-semibold transition ${
                  mode === option ? "bg-white text-slate-900 shadow-sm" : "text-slate-500"
                }`}
              >
                {option === "sign-in" ? "Sign in" : "Create account"}
              </button>
            ))}
          </div>
        )}

        <h2 className="text-lg font-semibold text-slate-900">
          {mode === "sign-in"
            ? "Welcome back"
            : mode === "register"
              ? "Create your account"
              : "Reset your password"}
        </h2>
        <p className="mt-1 text-sm leading-6 text-slate-500">
          {mode === "sign-in"
            ? "Sign in to view your household energy data."
            : mode === "register"
              ? "Your account gets its own private household and energy data."
              : "Enter your email and we’ll send a reset link if an account exists."}
        </p>

        {notice && (
          <p role="status" className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
            {notice}
          </p>
        )}
        {(initialError || error) && (
          <p role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
            {error || initialError}
          </p>
        )}

        {!notice && <form onSubmit={submit} className="mt-5 space-y-4">
          {mode === "register" && (
            <>
              <label className="block space-y-1.5 text-sm font-medium text-slate-700">
                Your name
                <input
                  type="text"
                  autoComplete="name"
                  minLength={1}
                  maxLength={120}
                  required
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2.5 font-normal"
                />
              </label>
              <label className="block space-y-1.5 text-sm font-medium text-slate-700">
                Household name
                <input
                  type="text"
                  autoComplete="organization"
                  minLength={1}
                  maxLength={120}
                  required
                  value={householdName}
                  onChange={(event) => setHouseholdName(event.target.value)}
                  placeholder="e.g. Home"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2.5 font-normal"
                />
              </label>
            </>
          )}
          <label className="block space-y-1.5 text-sm font-medium text-slate-700">
            Email address
            <input
              type="email"
              autoComplete="email"
              maxLength={255}
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3 py-2.5 font-normal"
            />
          </label>
          {mode !== "forgot-password" && (
            <label className="block space-y-1.5 text-sm font-medium text-slate-700">
              Password
              <input
                type="password"
                autoComplete={mode === "sign-in" ? "current-password" : "new-password"}
                minLength={mode === "register" ? 12 : 1}
                maxLength={128}
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2.5 font-normal"
              />
            </label>
          )}
          {mode === "register" && (
            <p className="flex items-start gap-2 text-xs leading-5 text-slate-500">
              <LockKeyhole size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
              Use at least 12 characters. Passwords are securely hashed and are never stored as plain text.
            </p>
          )}
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {busy
              ? "Please wait…"
              : mode === "sign-in"
                ? "Sign in"
                : mode === "register"
                  ? "Create account"
                  : "Send reset link"}
          </button>
          {mode === "sign-in" && (
            <button
              type="button"
              onClick={() => changeMode("forgot-password")}
              className="w-full text-sm font-medium text-blue-700 hover:text-blue-800"
            >
              Forgot password?
            </button>
          )}
        </form>}
        {canResendVerification && (
          <button
            type="button"
            disabled={busy || !email}
            onClick={resendVerification}
            className="mt-4 w-full text-sm font-semibold text-blue-700 hover:text-blue-800 disabled:opacity-60"
          >
            Resend verification email
          </button>
        )}
      </section>
    </main>
  );
}
