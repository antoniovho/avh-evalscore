import { createRouter, RouterProvider } from "@tanstack/react-router";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Authentication } from "./auth";
import { loadConfig } from "./config";
import { routeTree } from "./routeTree.gen";
import "./styles.css";

const router = createRouter({ routeTree, defaultPreload: "intent" });
declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
const rootElement = document.getElementById("root");
if (!rootElement) throw new Error("Root element is missing");
const root = createRoot(rootElement);
root.render(
  <div className="fullscreen" role="status">
    Opening your workspace…
  </div>,
);
loadConfig()
  .then((config) => {
    root.render(
      <StrictMode>
        <Authentication config={config}>
          <RouterProvider router={router} />
        </Authentication>
      </StrictMode>,
    );
  })
  .catch(() => {
    root.render(
      <div className="fullscreen">
        <div className="welcome-card" role="alert">
          <h1>Workspace unavailable</h1>
          <p>Check /config.json and your authentication settings, then reload this page.</p>
          <button type="button" className="button" onClick={() => window.location.reload()}>
            Reload
          </button>
        </div>
      </div>,
    );
  });
