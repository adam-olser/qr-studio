/**
 * Static scannability checks on the chosen design. These are guidelines from
 * common QR practice, not a substitute for scanning a real print.
 */

import { QRConfig } from "@/types/qr";

export interface ScanCheck {
  id: string;
  level: "ok" | "warn";
  title: string;
  detail: string;
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

const isHex = (c: string) => /^#[0-9a-f]{6}$/i.test(c);

export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

export function scanChecks(config: QRConfig, hasLogo: boolean): ScanCheck[] {
  const checks: ScanCheck[] = [];
  const { dark_color: dark, light_color: light } = config;

  if (isHex(dark) && isHex(light)) {
    const ratio = contrastRatio(dark, light);
    const inverted = luminance(dark) > luminance(light);
    if (ratio < 3) {
      checks.push({
        id: "contrast",
        level: "warn",
        title: `Low contrast (${ratio.toFixed(1)} : 1)`,
        detail: "Make the foreground much darker than the background.",
      });
    } else if (inverted) {
      checks.push({
        id: "contrast",
        level: "warn",
        title: "Light on dark",
        detail: "Some scanners only read dark-on-light codes. Test before printing.",
      });
    } else {
      checks.push({
        id: "contrast",
        level: "ok",
        title: `Contrast ${ratio.toFixed(1)} : 1`,
        detail: "Plenty for any scanner.",
      });
    }

    const eye = config.eye_color;
    if (isHex(eye) && contrastRatio(eye, light) < 3) {
      checks.push({
        id: "eye-contrast",
        level: "warn",
        title: "Eye color is too faint",
        detail: "Scanners find the code by its corner eyes, so they need strong contrast.",
      });
    }
  }

  checks.push(
    config.border >= 4
      ? {
          id: "quiet",
          level: "ok",
          title: `Quiet zone ${config.border} modules`,
          detail: "Meets the standard.",
        }
      : {
          id: "quiet",
          level: "warn",
          title: `Quiet zone ${config.border} module${config.border === 1 ? "" : "s"}`,
          detail:
            config.border < 2
              ? "Too tight: many scanners will fail. Use at least 2, ideally 4."
              : "The standard is 4 modules.",
        }
  );

  if (config.eye_frame !== "square" || config.eye_ball !== "square") {
    checks.push({
      id: "eyes",
      level: "warn",
      title: "Rounded eyes",
      detail: "Phone cameras read them. Some older scanners may not.",
    });
  }

  if (hasLogo) {
    if (config.logo_scale > 0.25) {
      checks.push({
        id: "logo-size",
        level: "warn",
        title: `Logo covers ${Math.round(config.logo_scale * 100)}% of the width`,
        detail: "Keep it under about 25%.",
      });
    }
    if (config.ec_level === "L" || config.ec_level === "M") {
      checks.push({
        id: "logo-ec",
        level: "warn",
        title: "Logo with low error correction",
        detail: "Use Q or H so the code survives the covered area.",
      });
    }
  }

  return checks;
}
