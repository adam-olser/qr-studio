import {
  contactPayload,
  emailPayload,
  phonePayload,
  wifiPayload,
} from "../payload";

describe("payload builders", () => {
  it("builds a Wi-Fi payload and escapes reserved characters", () => {
    expect(
      wifiPayload({ ssid: "Home;Net", password: 'p:a"ss', security: "WPA", hidden: false })
    ).toBe('WIFI:T:WPA;S:Home\\;Net;P:p\\:a\\"ss;;');
  });

  it("omits the password for open networks and marks hidden ones", () => {
    expect(
      wifiPayload({ ssid: "Cafe", password: "ignored", security: "nopass", hidden: true })
    ).toBe("WIFI:T:nopass;S:Cafe;H:true;;");
  });

  it("is empty until the required field is filled", () => {
    expect(wifiPayload({ ssid: " ", password: "", security: "WPA", hidden: false })).toBe("");
    expect(contactPayload({ firstName: "", lastName: "", phone: "", email: "", org: "" })).toBe("");
    expect(emailPayload({ to: "", subject: "x", body: "" })).toBe("");
    expect(phonePayload("abc")).toBe("");
  });

  it("builds a vCard with only the filled fields", () => {
    expect(
      contactPayload({ firstName: "Ada", lastName: "Lovelace", phone: "+44 20 7946 0000", email: "", org: "A, B" })
    ).toBe(
      "BEGIN:VCARD\nVERSION:3.0\nN:Lovelace;Ada\nFN:Ada Lovelace\nORG:A\\, B\nTEL:+44 20 7946 0000\nEND:VCARD"
    );
  });

  it("builds mailto links with encoded parameters", () => {
    expect(emailPayload({ to: "a@b.co", subject: "Hi & bye", body: "" })).toBe(
      "mailto:a@b.co?subject=Hi%20%26%20bye"
    );
    expect(emailPayload({ to: "a@b.co", subject: "", body: "" })).toBe("mailto:a@b.co");
  });

  it("strips formatting from phone numbers", () => {
    expect(phonePayload("+1 (555) 010-9999")).toBe("tel:+15550109999");
  });
});
