import { api } from "../api/client";
import type { ServiceLink } from "../api/types";

/** What the user told us for services that need it, by service id: { libby: "lapl" }. */
export type ServiceSettings = Record<string, string>;

/** The link's address, with the user's setting filled in; null if it needs one we don't have. */
export function linkUrl(link: ServiceLink, settings: ServiceSettings): string | null {
  if (!link.setting) return link.url;
  const value = settings[link.id];
  return value ? link.url.replace(`{${link.setting.key}}`, encodeURIComponent(value)) : null;
}

/** "lapl", or a pasted Libby address such as https://libbyapp.com/library/lapl -> "lapl". */
export function parseSettingValue(input: string): string {
  const s = input.trim();
  const fromUrl = s.match(/libbyapp\.com\/(?:library|search)\/([^/?#]+)/i);
  return fromUrl ? fromUrl[1]! : s;
}

/** Ask for a missing setting. Returns the value (already saved by the caller) or null if cancelled. */
export function askSetting(link: ServiceLink): string | null {
  if (!link.setting) return null;
  const answer = window.prompt(`${link.setting.label}\n\n${link.setting.help}`);
  const value = answer ? parseSettingValue(answer) : "";
  return value || null;
}

/** What the item cards need to build and follow service links. */
export interface ServiceAccess {
  settings: ServiceSettings;
  saveSetting: (serviceId: string, value: string) => void;
  /** Services you're signed in to (Qobuz), which open items directly. */
  signedIn: Record<string, boolean>;
  /** A direct link failed (e.g. the token expired); the search link was used instead. */
  loginFailed: (serviceId: string, message: string) => void;
}

/**
 * Open an item in a service you're signed in to: its own page if the service has it, else the
 * search link. The tab opens first, synchronously, so popup blockers allow it.
 */
export async function openDirect(itemId: number, link: ServiceLink, fallbackUrl: string, onFail: (message: string) => void) {
  const tab = window.open("about:blank", "_blank");
  if (tab) tab.opener = null;
  let url = fallbackUrl;
  try {
    url = (await api.directLink(itemId, link.id)).url ?? fallbackUrl;
  } catch (e) {
    onFail((e as Error).message);
  }
  if (tab) tab.location.href = url;
  else window.location.href = url;
}
