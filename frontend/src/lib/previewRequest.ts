import type { QRConfig, QRGenerationRequest } from "@/types/qr";

/** The live preview is shown at about 350 px, so rendering it at the full
 * output size (up to 2048) only costs server time on every keystroke. */
export const PREVIEW_MAX_SIZE = 640;

/** A cheap, small PNG of the current design; downloads use the real settings. */
export function previewRequest(config: QRConfig): QRGenerationRequest {
  return {
    ...config,
    size: Math.min(config.size, PREVIEW_MAX_SIZE),
    compress_level: 1, // fastest PNG encode; file size doesn't matter on screen
    format: "png",
    preview: true,
  };
}
