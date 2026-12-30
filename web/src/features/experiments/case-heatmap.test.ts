import { HttpResponse, http } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, expect, it } from "vitest";
import { configureTransport } from "../../api/transport";
import { loadCaseScores } from "./case-heatmap";

const server = setupServer();
beforeAll(() => {
  server.listen();
  configureTransport("http://localhost/api", () => "test");
});
afterEach(() => server.resetHandlers());
afterAll(() => server.close());
it("loads every page before computing case-weighted cells", async () => {
  const offsets: number[] = [];
  server.use(
    http.get("http://localhost/api/v1/evaluation-runs/run/results", ({ request }) => {
      const offset = Number(new URL(request.url).searchParams.get("offset"));
      offsets.push(offset);
      return HttpResponse.json({
        data: Array.from({ length: offset ? 1 : 100 }, () => ({
          caseId: "case",
          status: offset ? "ERROR" : "PASSED",
          score: offset ? null : 1,
        })),
        pagination: { offset, limit: 100, total: 101 },
      });
    }),
  );
  const data = await loadCaseScores("run", new AbortController().signal);
  expect(offsets).toEqual([0, 100]);
  expect(data.get("case")).toEqual({ score: 1, attempts: 101, errors: 1 });
});
it("fails visibly instead of displaying a silently incomplete heatmap", async () => {
  server.use(
    http.get("http://localhost/api/v1/evaluation-runs/run/results", () =>
      HttpResponse.json({ data: [], pagination: { total: 1, offset: 0, limit: 100 } }),
    ),
  );
  await expect(loadCaseScores("run", new AbortController().signal)).rejects.toThrow("pagination");
});
