// Runtime validation coverage for: overview API client
import { afterEach, describe, expect, it, vi } from "vitest";

import { api } from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("overview API client", () => {
  it("requests and returns the selected overview without caching", async () => {
    const overview = {
      household_id: 1,
      household_name: "Demo household",
      days: 30,
      total_consumption_kwh: 12.5,
      average_daily_kwh: 12.5,
      previous_period_kwh: 11,
      change_percent: 13.6,
      reading_count: 1,
      previous_reading_count: 1,
      demo_data: true,
      daily: [{ date: "2026-12-01", consumption_kwh: 12.5 }],
    };
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(overview), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.overview(30)).resolves.toEqual(overview);
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/analytics\/overview\?days=30$/),
      expect.objectContaining({ cache: "no-store" }),
    );
  });

  it("surfaces API errors to the caller", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Household not found." }), { status: 404 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.overview(30)).rejects.toThrow("Household not found.");
  });
});

describe("recommendations and CSV reports", () => {
  it("requests local recommendations for the selected period", async () => {
    const recommendations = {
      household_id: 1,
      lookback_days: 30,
      method: "local_rules",
      recommendations: [],
      disclaimer: "Computed locally.",
    };
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(recommendations), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.recommendations(30)).resolves.toEqual(recommendations);
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/recommendations\?days=30$/),
      expect.objectContaining({ cache: "no-store" }),
    );
    expect(api.energyReportUrl(7)).toMatch(/\/api\/reports\/energy\.csv\?days=7$/);
  });
});

describe("authentication API client", () => {
  it("sends session credentials and submits registration details", async () => {
    const result = { status: "if_account_needs_verification_email_was_sent" };
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(result), { status: 202 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.register({
      name: "New User",
      email: "new@example.com",
      password: "correct horse battery",
      household_name: "New Home",
    })).resolves.toEqual(result);

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/auth\/register$/),
      expect.objectContaining({
        credentials: "include",
        method: "POST",
        body: JSON.stringify({
          name: "New User",
          email: "new@example.com",
          password: "correct horse battery",
          household_name: "New Home",
        }),
      }),
    );
  });

  it("submits verification and password reset actions with uncached session requests", async () => {
    const fetchMock = vi.fn().mockImplementation(
      () => Promise.resolve(new Response(JSON.stringify({ status: "ok" }), { status: 200 })),
    );
    vi.stubGlobal("fetch", fetchMock);

    await api.verifyEmail("verification-token");
    await api.resendVerification("user@example.com");
    await api.requestPasswordReset("user@example.com");
    await api.confirmPasswordReset("reset-token", "a new secure password");

    expect(fetchMock.mock.calls.map(([url, init]) => [url, init?.body])).toEqual([
      [expect.stringMatching(/\/api\/auth\/verify-email$/), JSON.stringify({ token: "verification-token" })],
      [expect.stringMatching(/\/api\/auth\/resend-verification$/), JSON.stringify({ email: "user@example.com" })],
      [expect.stringMatching(/\/api\/auth\/password-reset\/request$/), JSON.stringify({ email: "user@example.com" })],
      [expect.stringMatching(/\/api\/auth\/password-reset\/confirm$/), JSON.stringify({ token: "reset-token", password: "a new secure password" })],
    ]);
  });

  it("preserves HTTP status on API errors for session handling", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Sign in to continue." }), { status: 401 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.currentUser()).rejects.toMatchObject({
      name: "ApiError",
      status: 401,
      message: "Sign in to continue.",
    });
  });
});
