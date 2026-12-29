import { HttpResponse, http } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, configureTransport, request } from "./transport";

const server = setupServer();
beforeAll(() => server.listen({ onUnhandledFrame: "error" }));
afterAll(() => server.close());
afterEach(() => {
  server.resetHandlers();
  vi.unstubAllGlobals();
});
beforeEach(() => configureTransport("http://localhost/api/", () => "test-token"));
describe("API transport", () => {
  it("prefixes requests and forwards the bearer token without cookies", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    server.use(
      http.get("http://localhost/api/v1/evaluations", ({ request: req }) => {
        expect(req.headers.get("authorization")).toBe("Bearer test-token");
        return HttpResponse.json({ data: [] });
      }),
    );
    await expect(request("/v1/evaluations")).resolves.toEqual({ data: [] });
    expect(fetchSpy).toHaveBeenCalledWith(
      "http://localhost/api/v1/evaluations",
      expect.objectContaining({ credentials: "omit" }),
    );
  });
  it("uses the refreshed token for every request", async () => {
    let token = "first";
    configureTransport("http://localhost/api", () => token);
    server.use(
      http.get("http://localhost/api/token", ({ request: req }) =>
        HttpResponse.text(req.headers.get("authorization") ?? ""),
      ),
    );
    await expect(request("/token")).resolves.toBe("Bearer first");
    token = "second";
    await expect(request("/token")).resolves.toBe("Bearer second");
  });
  it("does not send requests without authentication or to an absolute URL", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    configureTransport("/api", () => undefined);
    await expect(request("/v1/evaluations")).rejects.toMatchObject({ status: 401 });
    await expect(request("//other-host/path")).rejects.toThrow("Invalid API path");
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it.each([401, 403, 422, 500])(
    "exposes HTTP %i without leaking response details",
    async (status) => {
      server.use(
        http.get("http://localhost/api/error", () =>
          HttpResponse.json({ secret: "private-provider-details" }, { status }),
        ),
      );
      await expect(request("/error")).rejects.toBeInstanceOf(ApiError);
      await expect(request("/error")).rejects.toMatchObject({ status });
      await expect(request("/error")).rejects.not.toThrow("private-provider-details");
    },
  );
  it("handles empty delete responses", async () => {
    server.use(
      http.delete("http://localhost/api/item", () => new HttpResponse(null, { status: 204 })),
    );
    await expect(request("/item", { method: "DELETE" })).resolves.toBeUndefined();
  });
  it("preserves abort signals from query cancellation", async () => {
    const controller = new AbortController();
    controller.abort();
    await expect(request("/v1/evaluations", { signal: controller.signal })).rejects.toMatchObject({
      name: "AbortError",
    });
  });
});
