import { afterEach, describe, expect, it, vi } from "vitest";
import { loadConfig, parseConfig } from "./config";

afterEach(() => vi.unstubAllGlobals());
describe("runtime configuration", () => {
  it("accepts local development and rejects it on public hosts", () => {
    const config = { apiBaseUrl: "/api", auth: { mode: "development" } };
    expect(parseConfig(config, "localhost")).toEqual(config);
    expect(() => parseConfig(config, "evalscore.example.org")).toThrow(
      "only available on localhost",
    );
  });
  it.each([
    "//other-host",
    "javascript:alert(1)",
    "https://user:password@api.example.org",
    "https://api.example.org?token=secret",
  ])("rejects unsafe API base %s", (apiBaseUrl) => {
    expect(() => parseConfig({ apiBaseUrl, auth: { mode: "development" } }, "localhost")).toThrow();
  });
  it("requires OIDC settings and supplies an explicit default scope", () => {
    expect(() =>
      parseConfig({ apiBaseUrl: "/api", auth: { mode: "oidc" } }, "app.example.org"),
    ).toThrow();
    expect(
      parseConfig(
        {
          apiBaseUrl: "/api",
          auth: { mode: "oidc", authority: "https://id.example.org", clientId: "evalscore" },
        },
        "app.example.org",
      ).auth,
    ).toMatchObject({ scope: "openid profile" });
  });
  it("loads without a browser cache and fails on a missing configuration", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response("", { status: 404 }));
    vi.stubGlobal("fetch", fetchMock);
    await expect(loadConfig()).rejects.toThrow("Could not load");
    expect(fetchMock).toHaveBeenCalledWith(
      "/config.json",
      expect.objectContaining({ cache: "no-store", signal: expect.any(AbortSignal) }),
    );
  });
});
