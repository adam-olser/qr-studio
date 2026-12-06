/**
 * TypeScript types and interfaces for QR Studio
 */

export interface QRConfig {
  // Basic settings
  url: string;
  size: number;
  border: number;

  // Style settings
  style: QRStyle;
  dark_color: string;
  light_color: string;
  ec_level: ErrorCorrectionLevel;

  // Eyes (finder patterns): a frame ring around a ball
  eye_frame: EyeShape;
  eye_ball: EyeShape;
  eye_radius: number; // roundness of "rounded" shapes, 0-1
  eye_color: string; // "" = same as dark_color

  // Logo settings
  logo_scale: number;
  bg_padding: number;
  bg_radius: number;

  // Output settings
  qr_radius: number;
  compress_level: number;
  quantize_colors: number;
}

export type QRStyle =
  | "square"
  | "gapped"
  | "dots"
  | "rounded"
  | "bars-vertical"
  | "bars-horizontal";

export type ErrorCorrectionLevel = "L" | "M" | "Q" | "H";

export type OutputFormat = "png" | "svg";

export type EyeShape = "square" | "rounded" | "circle";

export interface QRPreset {
  name: string;
  description: string;
  config: Partial<QRConfig>;
}

export interface QRPresets {
  [key: string]: QRPreset;
}

export interface QRGenerationRequest {
  url: string;
  size?: number;
  border?: number;
  style?: QRStyle;
  dark_color?: string;
  light_color?: string;
  ec_level?: ErrorCorrectionLevel;
  eye_frame?: EyeShape;
  eye_ball?: EyeShape;
  eye_radius?: number;
  eye_color?: string;
  logo_scale?: number;
  bg_padding?: number;
  bg_radius?: number;
  qr_radius?: number;
  compress_level?: number;
  quantize_colors?: number;
  format?: OutputFormat;
  /** A throwaway render for the on-screen preview; the server won't cache it. */
  preview?: boolean;
}

export interface QRGenerationResponse {
  message: string;
  size: number;
  format: string;
}

export interface URLValidationResponse {
  valid: boolean;
  url?: string;
  error?: string;
  warning?: string;
}

export interface QRStylesResponse {
  styles: QRStyle[];
  eye_shapes: EyeShape[];
  error_correction_levels: ErrorCorrectionLevel[];
  size_limits: {
    min: number;
    max: number;
  };
  file_limits: {
    max_size_mb: number;
    allowed_types: string[];
  };
}

export interface QRGenerationState {
  // Configuration
  config: QRConfig;

  // UI State
  isGenerating: boolean;
  error: string | null;
  previewUrl: string | null;

  // Logo
  logoFile: File | null;
  logoPreview: string | null;

  // Presets
  selectedPreset: string | null;
  availablePresets: QRPresets;

  // Validation
  urlValidation: URLValidationResponse | null;
}

export interface QRGenerationActions {
  // Config updates
  updateConfig: (updates: Partial<QRConfig>) => void;
  setConfig: (config: QRConfig) => void;
  resetConfig: () => void;

  // Preset management
  applyPreset: (presetName: string) => void;
  loadPresets: () => Promise<void>;

  // Logo management
  setLogoFile: (file: File | null) => void;
  clearLogo: () => void;

  // Generation
  generateQR: () => Promise<void>;
  downloadQR: () => Promise<void>;

  // Validation
  validateURL: (url: string) => Promise<void>;

  // UI state
  setError: (error: string | null) => void;
  clearError: () => void;
}

export type QRStore = QRGenerationState & QRGenerationActions;

// Default configuration
export const DEFAULT_QR_CONFIG: QRConfig = {
  url: "",
  size: 1024,
  border: 4,
  style: "rounded",
  dark_color: "#000000",
  light_color: "#FFFFFF",
  ec_level: "Q",
  eye_frame: "square",
  eye_ball: "square",
  eye_radius: 0.5,
  eye_color: "",
  logo_scale: 0.22,
  bg_padding: 20,
  bg_radius: 28,
  qr_radius: 0,
  compress_level: 6,
  quantize_colors: 64,
};
