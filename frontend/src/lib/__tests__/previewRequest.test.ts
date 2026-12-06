import { DEFAULT_QR_CONFIG } from "@/types/qr";
import { PREVIEW_MAX_SIZE, previewRequest } from "../previewRequest";

describe("previewRequest", () => {
  it("caps the size and uses fast compression, whatever the output settings", () => {
    const req = previewRequest({ ...DEFAULT_QR_CONFIG, size: 2048, compress_level: 9, quantize_colors: 32 });
    expect(req).toMatchObject({ size: PREVIEW_MAX_SIZE, compress_level: 1, format: "png", preview: true, quantize_colors: 32 });
  });

  it("never enlarges a small output", () => {
    expect(previewRequest({ ...DEFAULT_QR_CONFIG, size: 256 }).size).toBe(256);
  });

  it("does not mutate the config that downloads use", () => {
    const config = { ...DEFAULT_QR_CONFIG, size: 2048 };
    previewRequest(config);
    expect(config.size).toBe(2048);
  });
});
