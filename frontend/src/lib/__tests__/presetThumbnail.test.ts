import { describe, expect, it } from "vitest";
import { presetThumbnailUrl } from "../presetThumbnail";

describe("presetThumbnailUrl", () => {
  it("points at the static file under the app base", () => {
    expect(presetThumbnailUrl("modern")).toBe(`${import.meta.env.BASE_URL}presets/modern.png`);
  });
});
