import { useEffect, useState } from "react";
import { fetchConfig, getApiBaseUrl } from "./api";
import { Chat } from "./components/Chat";
import type { PublicConfig } from "./types";

export default function App() {
  const [config, setConfig] = useState<PublicConfig | null>(null);
  const [configError, setConfigError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchConfig()
      .then((value) => {
        if (!cancelled) {
          setConfig(value);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setConfigError(
            error instanceof Error ? error.message : "Unable to load configuration",
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <p className="eyebrow">Strands + Bedrock</p>
          <h1>Product Chat MVP</h1>
        </div>
        <div className="header-meta" aria-live="polite">
          <span>API: {getApiBaseUrl()}</span>
          {config ? (
            <span>
              KB: {config.knowledge_provider} · Model: {config.model_provider}
            </span>
          ) : configError ? (
            <span className="muted">Config unavailable</span>
          ) : (
            <span className="muted">Loading config…</span>
          )}
        </div>
      </header>
      <main>
        <Chat />
      </main>
    </div>
  );
}
