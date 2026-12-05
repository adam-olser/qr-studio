import { DEFAULT_QR_CONFIG, QRConfig } from "@/types/qr";
import { contrastRatio, scanChecks } from "../scanCheck";

const cfg = (over: Partial<QRConfig> = {}): QRConfig => ({ ...DEFAULT_QR_CONFIG, ...over });
const levels = (c: QRConfig, logo = false) =>
  Object.fromEntries(scanChecks(c, logo).map((x) => [x.id, x.level]));

describe("scanChecks", () => {
  it("computes WCAG contrast", () => {
    expect(contrastRatio("#000000", "#FFFFFF")).toBeCloseTo(21, 0);
    expect(contrastRatio("#777777", "#888888")).toBeLessThan(1.5);
  });

  it("passes the default design", () => {
    expect(levels(cfg())).toEqual({ contrast: "ok", quiet: "ok" });
  });

  it("flags low contrast, inverted colors and faint eyes", () => {
    expect(levels(cfg({ dark_color: "#999999", light_color: "#AAAAAA" })).contrast).toBe("warn");
    expect(levels(cfg({ dark_color: "#FFFFFF", light_color: "#000000" })).contrast).toBe("warn");
    expect(levels(cfg({ eye_color: "#EEEEEE" }))["eye-contrast"]).toBe("warn");
  });

  it("flags a tight quiet zone", () => {
    expect(levels(cfg({ border: 1 })).quiet).toBe("warn");
    expect(levels(cfg({ border: 3 })).quiet).toBe("warn");
  });

  it("notes non-square eyes", () => {
    expect(levels(cfg({ eye_ball: "circle" })).eyes).toBe("warn");
  });

  it("only checks the logo when there is one", () => {
    const big = cfg({ logo_scale: 0.3, ec_level: "M" });
    expect(levels(big)["logo-size"]).toBeUndefined();
    expect(levels(big, true)).toMatchObject({ "logo-size": "warn", "logo-ec": "warn" });
  });

  it("ignores half-typed colors instead of throwing", () => {
    expect(() => scanChecks(cfg({ dark_color: "#12" }), false)).not.toThrow();
  });
});
