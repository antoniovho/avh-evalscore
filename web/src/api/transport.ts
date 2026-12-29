export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

let baseUrl = "/api";
let getToken: () => string | undefined = () => undefined;

export function configureTransport(base: string, token: () => string | undefined) {
  baseUrl = base.replace(/\/$/, "");
  getToken = token;
}

export async function request<T>(
  path: string,
  options: RequestInit & { responseType?: "response" } = {},
): Promise<T> {
  if (!path.startsWith("/") || path.startsWith("//")) throw new Error("Invalid API path");
  const token = getToken();
  if (!token) throw new ApiError(401, "Please sign in to continue.");
  const headers = new Headers(options.headers);
  headers.set("Authorization", `Bearer ${token}`);
  if (!headers.has("Accept")) headers.set("Accept", "application/json");
  const { responseType, ...init } = options;
  const response = await fetch(`${baseUrl}${path}`, { ...init, headers, credentials: "omit" });
  if (!response.ok) {
    let detail: string | undefined;
    if (response.status < 500 && response.status !== 401) {
      const problem: unknown = await response.json().catch(() => undefined);
      if (
        problem &&
        typeof problem === "object" &&
        "detail" in problem &&
        typeof problem.detail === "string"
      )
        detail = problem.detail.slice(0, 5000);
    }
    throw new ApiError(
      response.status,
      response.status === 401
        ? "Your session has expired. Sign in again."
        : detail || `The request failed (${response.status}). Please try again.`,
    );
  }
  if (response.status === 204) return undefined as T;
  if (responseType === "response") return response as T;
  return response.headers.get("content-type")?.includes("json")
    ? response.json()
    : (response.text() as T);
}
