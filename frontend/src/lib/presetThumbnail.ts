/** Preset thumbnails are static files in public/presets, rendered by backend/scripts/render_preset_thumbnails.py. */
export const presetThumbnailUrl = (key: string): string =>
  `${import.meta.env.BASE_URL}presets/${encodeURIComponent(key)}.png`;
