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
