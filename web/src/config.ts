import { z } from "zod";

const httpUrl = z
  .string()
  .url()
  .refine((value) => {
    if (!URL.canParse(value)) return false;
    const url = new URL(value);
    return (
      ["http:", "https:"].includes(url.protocol) &&
      !url.username &&
      !url.password &&
      !url.search &&
      !url.hash
    );
  }, "Expected an HTTP URL without credentials, query or fragment");

const schema = z.object({
  apiBaseUrl: z.union([httpUrl, z.string().regex(/^\/(?!\/)[\w/-]*$/)]),
  auth: z.discriminatedUnion("mode", [
    z.object({ mode: z.literal("development") }),
    z.object({
      mode: z.literal("oidc"),
      authority: httpUrl,
      clientId: z.string().min(1),
      scope: z.string().min(1).default("openid profile"),
    }),
  ]),
});

export type RuntimeConfig = z.infer<typeof schema>;

export function parseConfig(value: unknown, hostname: string): RuntimeConfig {
  const config = schema.parse(value);
  if (
    config.auth.mode === "development" &&
    !["localhost", "127.0.0.1", "[::1]"].includes(hostname)
  ) {
    throw new Error(
      "Development authentication is only available on localhost. Configure OIDC for this host.",
    );
  }
  return config;
}

export async function loadConfig(): Promise<RuntimeConfig> {
  const response = await fetch("/config.json", {
    cache: "no-store",
    signal: AbortSignal.timeout(10000),
  });
  if (!response.ok) throw new Error("Could not load runtime configuration.");
  return parseConfig(await response.json(), window.location.hostname);
}
