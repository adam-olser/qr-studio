/**
 * QR Generator - Main Interface
 *
 * Orchestrates URL input, design controls, logo upload and the live preview.
 */

import { useEffect, useState, useCallback, useRef, type ReactNode } from "react";
import { Card, CardContent } from "../ui/card";
import { Button } from "../ui/button";
import { PayloadForm } from "./PayloadForm";
import { LogoUpload } from "./LogoUpload";
import { StyleControls } from "./StyleControls";
import { qrClient } from "../../services/qrClient";
import { scanChecks } from "../../lib/scanCheck";
import {
  Download,
  RotateCcw,
  QrCode,
  Check,
  AlertTriangle,
  AlertCircle,
  Loader2 as Spinner,
  X,
} from "lucide-react";
import { useQRGeneration } from "../../hooks/useQRGeneration";
import { ThemeToggle } from "../ThemeToggle";
import type { OutputFormat } from "../../types/qr";

export function QRGenerator() {
  const {
    // State
    config,
    isGenerating,
    error,
    previewUrl,
    logoFile,
    logoPreview,
    selectedPreset,
    availablePresets,
    presetsLoading,
    urlValidation,
    isValidatingUrl,

    // Actions
    updateConfig,
    resetConfig,
    applyPreset,
    loadPresets,
    setLogoFile,
    generateQR,
    downloadQR,
    validateURL,
    clearError,
    setUrlValidation,
  } = useQRGeneration();

  const [resetKey, setResetKey] = useState(0);
  const [format, setFormat] = useState<OutputFormat>("png");
  const [imgError, setImgError] = useState(false);

  // Backend wake-up detection (Render free tier cold starts)
  const [backendWaking, setBackendWaking] = useState(true);
  useEffect(() => {
    const apiUrl = import.meta.env.VITE_API_URL || "http://localhost:8000";
    // Some ad blockers (e.g. uBlock) block requests to "/health" paths,
    // treating them as monitoring beacons. Cap retries so a blocked health
    // check can't leave the app stuck on the wake-up banner forever.
    const MAX_ATTEMPTS = 8;
    let cancelled = false;
    let pollTimer: ReturnType<typeof setTimeout>;
    let attempts = 0;

    const checkHealth = async () => {
      attempts += 1;
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 5000);
      try {
        const res = await fetch(`${apiUrl}/health/`, { signal: controller.signal });
        clearTimeout(timeoutId);
        if (!cancelled && res.ok) {
          setBackendWaking(false);
          return;
        }
      } catch {
        clearTimeout(timeoutId);
        if (!cancelled) {
          if (attempts >= MAX_ATTEMPTS) {
            // Give up waiting — the check itself may be blocked (ad blocker,
            // network policy) rather than the backend being down. Proceed
            // and let real API calls surface any actual connectivity error.
            setBackendWaking(false);
            return;
          }
          setBackendWaking(true);
          pollTimer = setTimeout(checkHealth, 4000);
        }
        return;
      }
      // Non-ok response (4xx/5xx) — service is up, not a cold start
      if (!cancelled) setBackendWaking(false);
    };

    checkHealth();
    return () => {
      cancelled = true;
      clearTimeout(pollTimer);
    };
  }, []);

  // Ref to track the last generated config to prevent infinite loops
  const lastGeneratedConfigRef = useRef<string>("");

  // Load presets only after backend is confirmed up
  useEffect(() => {
    if (!backendWaking) {
      loadPresets();
    }
  }, [backendWaking, loadPresets]);

  // Auto-validate URL when it changes (with debouncing)
  useEffect(() => {
    if (config.url.trim()) {
      const timer = setTimeout(() => {
        validateURL(config.url);
      }, 300); // Debounce validation

      return () => {
        clearTimeout(timer);
      };
    } else {
      setUrlValidation(null);
    }
  }, [config.url]); // Removed validateURL dependency to prevent infinite loop

  // Auto-generate QR when URL is valid or config changes (with debouncing)
  useEffect(() => {
    // Every config field affects the image, so hash the whole thing
    const configHash = JSON.stringify({ ...config, logo: logoFile?.name ?? null });
    if (configHash === lastGeneratedConfigRef.current) return;

    if (config.url.trim() && urlValidation?.valid && !isGenerating && !error) {
      const timer = setTimeout(() => {
        lastGeneratedConfigRef.current = configHash;
        generateQR();
      }, 800); // Longer delay to avoid too frequent generations

      return () => clearTimeout(timer);
    }
  }, [config, logoFile, urlValidation?.valid, isGenerating, error]);

  const handleQuickPreset = (presetName: string) => {
    // Clear the config hash to ensure regeneration with new preset
    lastGeneratedConfigRef.current = "";
    applyPreset(presetName);
  };

  const handleDownload = async () => {
    const filename = `qr_${Date.now()}_${config.size}x${config.size}.${format}`;
    await downloadQR(filename, format);
  };

  const handleReset = () => {
    setResetKey((k) => k + 1); // clears the payload form
    lastGeneratedConfigRef.current = "";
    resetConfig();
    clearError();
  };

  // Reset image error state when a new preview arrives
  useEffect(() => {
    setImgError(false);
  }, [previewUrl]);

  // Auto-dismiss error toast after 5 seconds
  useEffect(() => {
    if (!error) return;
    const timer = setTimeout(clearError, 5000);
    return () => clearTimeout(timer);
  }, [error, clearError]);

  const canGenerate =
    config.url.trim() && urlValidation?.valid && !isGenerating;

  // Memoize the onChange handler to prevent unnecessary re-renders
  const handleUrlChange = useCallback(
    (url: string) => {
      // Clear the last generated config when URL changes
      lastGeneratedConfigRef.current = "";
      updateConfig({ url });
    },
    [updateConfig]
  );

  return (
    <div className="min-h-screen">
      {/* Error toast */}
      {error && (
        <div
          role="alert"
          className="fixed top-4 right-4 z-50 max-w-sm w-full bg-card border border-destructive/40 rounded-lg shadow-md p-4 flex items-start gap-3 animate-in slide-in-from-top-2 duration-200"
        >
          <AlertCircle className="h-4 w-4 mt-0.5 shrink-0 text-destructive" />
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium">Generation failed</p>
            <p className="text-sm text-muted-foreground mt-0.5">{error}</p>
          </div>
          <button
            onClick={clearError}
            aria-label="Dismiss error"
            className="shrink-0 text-muted-foreground hover:text-foreground transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <header className="border-b bg-card">
        <div className="mx-auto max-w-6xl px-4 h-14 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <QrCode className="h-5 w-5" aria-hidden="true" />
            <h1 className="text-base font-semibold tracking-tight">QR Studio</h1>
          </div>
          <ThemeToggle />
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8 space-y-6">
        {/* Backend wake-up banner */}
        {backendWaking && (
          <div className="flex items-start gap-3 px-4 py-3 border rounded-lg bg-card text-sm">
            <Spinner className="h-4 w-4 mt-0.5 shrink-0 animate-spin text-muted-foreground" />
            <p>
              <span className="font-medium">Service is waking up.</span>{" "}
              <span className="text-muted-foreground">
                The backend runs on Render's free tier and can take up to 60
                seconds to start after being idle. Your request will go through
                once it's ready.
              </span>
            </p>
          </div>
        )}

        {/* Phones: one column with the preview pinned on top. Desktop: two columns. */}
        <div className="flex flex-col gap-6 lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)] lg:gap-8 lg:items-start">
          {/* Left: configuration */}
          <div className="order-2 space-y-6 min-w-0 lg:order-none">
            <Card>
              <CardContent className="p-6">
                <PayloadForm
                  key={resetKey}
                  onChange={handleUrlChange}
                  validation={urlValidation}
                  isValidating={isValidatingUrl}
                  disabled={isGenerating}
                />
              </CardContent>
            </Card>

            {Object.keys(availablePresets).length > 0 && (
              <Card>
                <CardContent className="p-6 space-y-4">
                  <h2 className="text-sm font-semibold">Start from a style</h2>
                  <div className="grid grid-cols-3 sm:grid-cols-6 gap-3">
                    {Object.entries(availablePresets).map(([key, preset]) => (
                      <button
                        key={key}
                        type="button"
                        aria-pressed={selectedPreset === key}
                        onClick={() => handleQuickPreset(key)}
                        disabled={presetsLoading}
                        className={`flex flex-col items-center gap-1.5 rounded-lg border p-1.5 text-xs font-medium transition-colors hover:bg-accent disabled:opacity-50 ${
                          selectedPreset === key ? "border-2 border-primary" : ""
                        }`}
                      >
                        <img
                          src={qrClient.presetThumbnailUrl(key)}
                          alt=""
                          loading="lazy"
                          className="aspect-square w-full rounded-md bg-muted object-contain"
                        />
                        {preset.name}
                      </button>
                    ))}
                  </div>
                </CardContent>
              </Card>
            )}

            <StyleControls
              config={config}
              onConfigChange={updateConfig}
              disabled={isGenerating}
              logoSummary={logoFile?.name ?? "None"}
              logoSection={
                <LogoUpload
                  logoFile={logoFile}
                  logoPreview={logoPreview}
                  onLogoChange={setLogoFile}
                  logoScale={config.logo_scale}
                  onLogoScaleChange={(scale) => updateConfig({ logo_scale: scale })}
                  bgPadding={config.bg_padding}
                  onBgPaddingChange={(padding) => updateConfig({ bg_padding: padding })}
                  bgRadius={config.bg_radius}
                  onBgRadiusChange={(radius) => updateConfig({ bg_radius: radius })}
                  disabled={isGenerating}
                />
              }
            />
          </div>

          {/* Right: preview */}
          <div className="contents lg:block lg:sticky lg:top-8 lg:space-y-4">
            <Card className="sticky top-0 z-20 order-1 overflow-hidden shadow-md lg:static lg:order-none lg:shadow-sm">
              <div className="flex h-44 items-center justify-center border-b bg-muted/50 p-3 lg:aspect-square lg:h-auto lg:p-8">
                {isGenerating && !previewUrl ? (
                  <div className="text-center space-y-3">
                    <Spinner className="h-6 w-6 animate-spin mx-auto text-muted-foreground" />
                    <p className="text-sm text-muted-foreground">
                      Generating QR code...
                    </p>
                  </div>
                ) : error && !previewUrl ? (
                  <EmptyState
                    title="Generation failed"
                    body={error}
                    icon={<AlertCircle className="h-8 w-8 text-destructive" />}
                  />
                ) : previewUrl ? (
                  imgError ? (
                    <EmptyState
                      title="Preview unavailable"
                      body="The QR image could not be displayed"
                      icon={<AlertCircle className="h-8 w-8 text-destructive" />}
                    />
                  ) : (
                    <img
                      src={previewUrl}
                      alt="QR Code Preview"
                      onError={() => setImgError(true)}
                      className={`w-full h-full object-contain transition-opacity ${
                        isGenerating ? "opacity-40" : ""
                      }`}
                    />
                  )
                ) : config.url.trim() ? (
                  <EmptyState
                    title={
                      urlValidation?.valid ? "Ready to generate" : "Enter a valid URL"
                    }
                    body={
                      urlValidation?.valid
                        ? "Your QR code will appear here in a moment"
                        : "We'll validate your URL automatically"
                    }
                  />
                ) : (
                  <EmptyState
                    title="Start by entering a URL"
                    body="Your QR code preview will appear here"
                  />
                )}
              </div>

              <div className="p-3 lg:p-4 lg:space-y-3">
                <p className="hidden text-xs font-mono text-muted-foreground lg:block">
                  {config.size}×{config.size} px · {config.style} · EC {config.ec_level}
                  {logoFile && ` · logo ${Math.round(config.logo_scale * 100)}%`}
                </p>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="icon"
                    onClick={handleReset}
                    disabled={isGenerating}
                    aria-label="Reset settings"
                    title="Reset settings"
                  >
                    <RotateCcw className="h-4 w-4" />
                  </Button>
                  <div
                    role="group"
                    aria-label="Download format"
                    className="flex shrink-0 rounded-md border p-0.5"
                  >
                    {(["png", "svg"] as const).map((f) => (
                      <button
                        key={f}
                        type="button"
                        aria-pressed={format === f}
                        onClick={() => setFormat(f)}
                        className={`rounded px-2.5 text-xs font-medium uppercase transition-colors ${
                          format === f
                            ? "bg-primary text-primary-foreground"
                            : "text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        {f}
                      </button>
                    ))}
                  </div>
                  <Button
                    onClick={handleDownload}
                    disabled={!previewUrl || isGenerating}
                    className="flex-1"
                  >
                    <Download className="h-4 w-4 mr-2" />
                    Download {format.toUpperCase()}
                  </Button>
                </div>
              </div>
            </Card>

            {canGenerate && (!previewUrl || error) && (
              <Button onClick={generateQR} variant="outline" className="order-3 w-full lg:order-none">
                Generate now
              </Button>
            )}

            <Card className="order-3 lg:order-none">
              <CardContent className="p-5 space-y-3">
                <h2 className="text-sm font-semibold">Scan check</h2>
                <ul className="space-y-3">
                  {scanChecks(config, logoFile !== null).map((c) => (
                    <li key={c.id} className="flex gap-2.5 text-sm">
                      {c.level === "ok" ? (
                        <Check className="mt-0.5 h-4 w-4 shrink-0 text-green-700 dark:text-green-400" aria-label="Pass" />
                      ) : (
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-400" aria-label="Warning" />
                      )}
                      <span>
                        <span className="font-medium">{c.title}.</span>{" "}
                        <span className="text-muted-foreground">{c.detail}</span>
                      </span>
                    </li>
                  ))}
                </ul>
                <p className="text-xs text-muted-foreground">
                  Checks the design only. Scan a printed test before you commit.
                </p>
              </CardContent>
            </Card>
          </div>
        </div>
      </main>
    </div>
  );
}

function EmptyState({
  title,
  body,
  icon = <QrCode className="h-8 w-8 text-muted-foreground" />,
}: {
  title: string;
  body: string;
  icon?: ReactNode;
}) {
  return (
    <div className="text-center space-y-2 max-w-xs">
      <div className="flex justify-center">{icon}</div>
      <p className="text-sm font-medium">{title}</p>
      <p className="text-sm text-muted-foreground">{body}</p>
    </div>
  );
}
