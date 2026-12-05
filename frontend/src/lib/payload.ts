/**
 * Builders for structured QR payloads. Each returns "" until its required
 * fields are filled, so an incomplete form never reaches the backend.
 */

export type PayloadType = "url" | "text" | "wifi" | "contact" | "email" | "phone";

export interface WifiFields {
  ssid: string;
  password: string;
  security: "WPA" | "WEP" | "nopass";
  hidden: boolean;
}

export interface ContactFields {
  firstName: string;
  lastName: string;
  phone: string;
  email: string;
  org: string;
}

export interface EmailFields {
  to: string;
  subject: string;
  body: string;
}

// WIFI: values escape \ ; , : and " (zxing / Android / iOS all follow this)
const wifiEscape = (v: string) => v.replace(/([\\;,:"])/g, "\\$1");

export function wifiPayload(f: WifiFields): string {
  if (!f.ssid.trim()) return "";
  const pass = f.security === "nopass" ? "" : `P:${wifiEscape(f.password)};`;
  const hidden = f.hidden ? "H:true;" : "";
  return `WIFI:T:${f.security};S:${wifiEscape(f.ssid)};${pass}${hidden};`;
}

// vCard 3.0 text values escape \ ; , and newlines
const vcardEscape = (v: string) =>
  v.replace(/([\\;,])/g, "\\$1").replace(/\r?\n/g, "\\n");

export function contactPayload(f: ContactFields): string {
  const first = f.firstName.trim();
  const last = f.lastName.trim();
  if (!first && !last) return "";
  const lines = [
    "BEGIN:VCARD",
    "VERSION:3.0",
    `N:${vcardEscape(last)};${vcardEscape(first)}`,
    `FN:${vcardEscape([first, last].filter(Boolean).join(" "))}`,
    f.org.trim() && `ORG:${vcardEscape(f.org.trim())}`,
    f.phone.trim() && `TEL:${f.phone.trim()}`,
    f.email.trim() && `EMAIL:${f.email.trim()}`,
    "END:VCARD",
  ];
  return lines.filter(Boolean).join("\n");
}

export function emailPayload(f: EmailFields): string {
  const to = f.to.trim();
  if (!to) return "";
  const params = [
    f.subject && `subject=${encodeURIComponent(f.subject)}`,
    f.body && `body=${encodeURIComponent(f.body)}`,
  ].filter(Boolean);
  return `mailto:${to}${params.length ? `?${params.join("&")}` : ""}`;
}

export function phonePayload(number: string): string {
  const n = number.replace(/[^\d+]/g, "");
  return n ? `tel:${n}` : "";
}
