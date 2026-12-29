import { defineConfig } from "orval";

export default defineConfig({
  api: {
    input: "./contracts/openapi.yml",
    output: {
      target: "./src/api/generated/client.ts",
      schemas: "./src/api/generated/models",
      client: "react-query",
      httpClient: "fetch",
      clean: true,
      override: {
        mutator: { path: "./src/api/transport.ts", name: "request" },
        fetch: { includeHttpResponseReturnType: false },
      },
    },
  },
  validation: {
    input: "./contracts/openapi.yml",
    output: { target: "./src/api/generated/schemas.ts", client: "zod" },
  },
});
