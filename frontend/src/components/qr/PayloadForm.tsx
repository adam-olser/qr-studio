import { useState, type ChangeEvent } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";
import {
  contactPayload,
  emailPayload,
  phonePayload,
  wifiPayload,
  type ContactFields,
  type EmailFields,
  type PayloadType,
  type WifiFields,
} from "@/lib/payload";
import type { URLValidationResponse } from "@/types/qr";
import { URLInput } from "./URLInput";

const TABS: Array<{ value: PayloadType; label: string }> = [
  { value: "url", label: "URL" },
  { value: "text", label: "Text" },
  { value: "wifi", label: "Wi-Fi" },
  { value: "contact", label: "Contact" },
  { value: "email", label: "Email" },
  { value: "phone", label: "Phone" },
];

interface PayloadFormProps {
  onChange: (payload: string) => void;
  validation: URLValidationResponse | null;
  isValidating: boolean;
  disabled?: boolean;
}

/**
 * Picks what the code says. URL and text pass through as typed; the other
 * types build their payload from fields. Remount (via `key`) to clear it.
 */
export function PayloadForm({
  onChange,
  validation,
  isValidating,
  disabled,
}: PayloadFormProps) {
  const [type, setType] = useState<PayloadType>("url");
  // Last payload per tab, so switching tabs doesn't lose what you typed
  const [drafts, setDrafts] = useState<Record<PayloadType, string>>({
    url: "", text: "", wifi: "", contact: "", email: "", phone: "",
  });
  const [wifi, setWifi] = useState<WifiFields>({ ssid: "", password: "", security: "WPA", hidden: false });
  const [contact, setContact] = useState<ContactFields>({ firstName: "", lastName: "", phone: "", email: "", org: "" });
  const [email, setEmail] = useState<EmailFields>({ to: "", subject: "", body: "" });
  const [phone, setPhone] = useState("");

  const emit = (t: PayloadType, payload: string) => {
    setDrafts((d) => ({ ...d, [t]: payload }));
    onChange(payload);
  };

  // Field setters: update the form state and emit the rebuilt payload
  const edit =
    <T extends object>(
      state: T,
      set: (v: T) => void,
      t: PayloadType,
      build: (v: T) => string
    ) =>
    (patch: Partial<T>) => {
      const next = { ...state, ...patch };
      set(next);
      emit(t, build(next));
    };
  const editWifi = edit(wifi, setWifi, "wifi", wifiPayload);
  const editContact = edit(contact, setContact, "contact", contactPayload);
  const editEmail = edit(email, setEmail, "email", emailPayload);

  const text = (value: string, set: (v: string) => void, label: string, opts: { type?: string; autoComplete?: string } = {}) => (
    <Field label={label}>
      {(id) => (
        <Input
          id={id}
          value={value}
          disabled={disabled}
          onChange={(e: ChangeEvent<HTMLInputElement>) => set(e.target.value)}
          {...opts}
        />
      )}
    </Field>
  );

  return (
    <div className="space-y-5">
      <div role="tablist" aria-label="Content type" className="flex flex-wrap gap-1.5">
        {TABS.map((tab) => (
          <button
            key={tab.value}
            role="tab"
            type="button"
            aria-selected={type === tab.value}
            onClick={() => {
              setType(tab.value);
              onChange(drafts[tab.value]);
            }}
            className={cn(
              "h-9 rounded-md border px-4 text-sm transition-colors",
              type === tab.value
                ? "border-primary bg-primary font-medium text-primary-foreground"
                : "border-input bg-card hover:bg-accent"
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {type === "url" && (
        <URLInput
          value={drafts.url}
          onChange={(v) => emit("url", v)}
          validation={validation}
          isValidating={isValidating}
          disabled={disabled}
        />
      )}

      {type === "text" && (
        <Field label="Text">
          {(id) => (
            <textarea
              id={id}
              rows={4}
              value={drafts.text}
              disabled={disabled}
              onChange={(e) => emit("text", e.target.value)}
              className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
            />
          )}
        </Field>
      )}

      {type === "wifi" && (
        <div className="space-y-4">
          {text(wifi.ssid, (ssid) => editWifi({ ssid }), "Network name")}
          {wifi.security !== "nopass" &&
            text(wifi.password, (password) => editWifi({ password }), "Password", { type: "password", autoComplete: "off" })}
          <div className="flex flex-wrap items-end gap-6">
            <Field label="Security">
              {(id) => (
                <select
                  id={id}
                  value={wifi.security}
                  disabled={disabled}
                  onChange={(e) => editWifi({ security: e.target.value as WifiFields["security"] })}
                  className="h-10 rounded-md border border-input bg-background px-3 text-sm"
                >
                  <option value="WPA">WPA / WPA2 / WPA3</option>
                  <option value="WEP">WEP</option>
                  <option value="nopass">None</option>
                </select>
              )}
            </Field>
            <label className="flex h-10 items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={wifi.hidden}
                disabled={disabled}
                onChange={(e) => editWifi({ hidden: e.target.checked })}
              />
              Hidden network
            </label>
          </div>
        </div>
      )}

      {type === "contact" && (
        <div className="grid gap-4 sm:grid-cols-2">
          {text(contact.firstName, (firstName) => editContact({ firstName }), "First name")}
          {text(contact.lastName, (lastName) => editContact({ lastName }), "Last name")}
          {text(contact.phone, (phone) => editContact({ phone }), "Phone", { type: "tel" })}
          {text(contact.email, (email) => editContact({ email }), "Email", { type: "email" })}
          <div className="sm:col-span-2">
            {text(contact.org, (org) => editContact({ org }), "Company")}
          </div>
        </div>
      )}

      {type === "email" && (
        <div className="space-y-4">
          {text(email.to, (to) => editEmail({ to }), "To", { type: "email" })}
          {text(email.subject, (subject) => editEmail({ subject }), "Subject")}
          {text(email.body, (body) => editEmail({ body }), "Message")}
        </div>
      )}

      {type === "phone" &&
        text(phone, (v) => { setPhone(v); emit("phone", phonePayload(v)); }, "Phone number", { type: "tel" })}

      {type !== "url" && drafts[type] && (
        <p className="text-xs text-muted-foreground">
          Encodes {drafts[type].length} characters.
        </p>
      )}
    </div>
  );
}

function Field({ label, children }: { label: string; children: (id: string) => React.ReactNode }) {
  const id = `field-${label.toLowerCase().replace(/\W+/g, "-")}`;
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id} className="text-sm font-medium">{label}</Label>
      {children(id)}
    </div>
  );
}
