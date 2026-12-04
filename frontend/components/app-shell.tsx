"use client";

import { useEffect, useState } from "react";
import { AuthScreen } from "@/components/auth-screen";
import { Dashboard } from "@/components/dashboard";
import { ApiError, api } from "@/lib/api";
import type { AuthenticatedUser } from "@/types/energy";

export function AppShell({
  initialAuthMode = "sign-in",
}: {
  initialAuthMode?: "sign-in" | "register";
}) {
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.currentUser()
      .then((authenticatedUser) => {
        if (active) setUser(authenticatedUser);
      })
      .catch((caught: unknown) => {
        if (!active || (caught instanceof ApiError && caught.status === 401)) return;
        if (active) {
          setError(caught instanceof Error ? caught.message : "Could not verify your session.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function signOut() {
    try {
      await api.logout();
      setUser(null);
      setError("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not sign out.");
    }
  }

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-50">
        <p className="text-sm text-slate-500">Checking your sign-in…</p>
      </main>
    );
  }

  if (!user) {
    return (
      <AuthScreen
        initialMode={initialAuthMode}
        onAuthenticated={(authenticatedUser) => {
          setUser(authenticatedUser);
          setError("");
        }}
        initialError={error}
      />
    );
  }

  return <Dashboard user={user} onLogout={() => void signOut()} />;
}
