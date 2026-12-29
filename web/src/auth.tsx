import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { WebStorageStateStore } from "oidc-client-ts";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { AuthProvider, useAuth } from "react-oidc-context";
import { ApiError, configureTransport } from "./api/transport";
import type { RuntimeConfig } from "./config";

function Session({
  config,
  token,
  identity,
  children,
}: {
  config: RuntimeConfig;
  token: string;
  identity: string;
  children: ReactNode;
}) {
  const tokenRef = useRef(token);
  tokenRef.current = token;
  const [ready, setReady] = useState(false);
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30000,
            retry: (count, error) =>
              !(error instanceof ApiError && error.status < 500) && count < 1,
          },
        },
      }),
  );
  useEffect(() => {
    configureTransport(config.apiBaseUrl, () => tokenRef.current);
    setReady(true);
    return () => {
      configureTransport(config.apiBaseUrl, () => undefined);
      client.clear();
    };
  }, [config.apiBaseUrl, client]);
  return ready ? (
    <QueryClientProvider key={identity} client={client}>
      {children}
    </QueryClientProvider>
  ) : null;
}

function OidcSession({ config, children }: { config: RuntimeConfig; children: ReactNode }) {
  const auth = useAuth();
  if (auth.isLoading || auth.activeNavigator)
    return (
      <div className="fullscreen" role="status">
        Connecting to your workspace…
      </div>
    );
  if (!auth.isAuthenticated || !auth.user || auth.user.expired || auth.error) {
    return (
      <div className="fullscreen">
        <div className="welcome-card">
          <span className="eyebrow">EVALSCORE</span>
          <h1>Your evaluation workspace</h1>
          <p>
            {auth.error
              ? "Sign-in could not be completed. Please try again."
              : "Sign in to explore your evaluations."}
          </p>
          <button
            type="button"
            className="button primary"
            onClick={() => void auth.signinRedirect({ state: window.location.pathname })}
          >
            Sign in
          </button>
        </div>
      </div>
    );
  }
  return (
    <Session
      key={auth.user.profile.sub}
      config={config}
      token={auth.user.access_token}
      identity={auth.user.profile.sub}
    >
      {children}
      <button type="button" className="signout" onClick={() => void auth.removeUser()}>
        Sign out locally
      </button>
    </Session>
  );
}

export function Authentication({
  config,
  children,
}: {
  config: RuntimeConfig;
  children: ReactNode;
}) {
  if (config.auth.mode === "development")
    return (
      <Session config={config} token="local-development" identity="development">
        {children}
      </Session>
    );
  return (
    <AuthProvider
      authority={config.auth.authority}
      client_id={config.auth.clientId}
      scope={config.auth.scope}
      redirect_uri={`${window.location.origin}/`}
      userStore={new WebStorageStateStore({ store: window.sessionStorage })}
      onSigninCallback={(user) => {
        const path =
          typeof user?.state === "string" && /^\/(?!\/)[\w/-]*$/.test(user.state)
            ? user.state
            : "/";
        window.history.replaceState({}, document.title, path);
      }}
    >
      <OidcSession config={config}>{children}</OidcSession>
    </AuthProvider>
  );
}
