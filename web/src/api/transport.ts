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

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  if (!path.startsWith("/") || path.startsWith("//")) throw new Error("Invalid API path");
  const token = getToken();
  if (!token) throw new ApiError(401, "Please sign in to continue.");
  const headers = new Headers(options.headers);
  headers.set("Authorization", `Bearer ${token}`);
  headers.set("Accept", "application/json");
  const response = await fetch(`${baseUrl}${path}`, { ...options, headers, credentials: "omit" });
  if (!response.ok) {
    throw new ApiError(
      response.status,
      response.status === 401
        ? "Your session has expired. Sign in again."
        : `The request failed (${response.status}). Please try again.`,
    );
  }
  if (response.status === 204) return undefined as T;
  return response.headers.get("content-type")?.includes("json")
    ? response.json()
    : (response.text() as T);
}
