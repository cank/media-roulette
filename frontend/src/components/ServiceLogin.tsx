import { useState } from "react";
import { api } from "../api/client";
import type { ServiceLink } from "../api/types";

interface Props {
  service: ServiceLink; // one with login: true
  signedIn: boolean;
  problem: string | null; // why the last direct link failed, e.g. an expired token
  onChange: (signedIn: boolean) => void;
}

/** "Connect Qobuz" / "Qobuz connected": sign in so items open directly instead of searching. */
export function ServiceLogin({ service, signedIn, problem, onChange }: Props) {
  const [busy, setBusy] = useState(false);

  const connect = async () => {
    const token = window.prompt(`Paste your ${service.name} token.\n\n${service.login_help ?? ""}`)?.trim();
    if (!token) return;
    setBusy(true);
    try {
      await api.serviceSignIn(service.id, token);
      onChange(true);
    } catch (e) {
      window.alert((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const disconnect = async () => {
    if (!window.confirm(`Disconnect ${service.name}? Albums will open in its search instead.`)) return;
    await api.serviceSignOut(service.id);
    onChange(false);
  };

  if (signedIn && !problem) {
    return (
      <span className="service-pref" title={`Albums open directly in ${service.name}`}>
        <span>{service.name} connected ✓</span>
        <button type="button" className="link-btn small" onClick={disconnect}>
          Disconnect
        </button>
      </span>
    );
  }
  return (
    <button type="button" className="link-btn small" disabled={busy} onClick={connect} title={problem ?? service.login_help ?? undefined}>
      {busy ? "Connecting…" : problem ? `Reconnect ${service.name}` : `Connect ${service.name}`}
    </button>
  );
}
