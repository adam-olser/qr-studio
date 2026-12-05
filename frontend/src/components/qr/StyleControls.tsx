import { useEffect, useState, type ReactNode } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Slider } from "@/components/ui/slider";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import { EyeShape, QRConfig } from "@/types/qr";

interface StyleControlsProps {
  config: QRConfig;
  onConfigChange: (updates: Partial<QRConfig>) => void;
  disabled?: boolean;
}

const STYLE_OPTIONS: Array<{ value: QRConfig["style"]; label: string }> = [
  { value: "square", label: "Square" },
  { value: "rounded", label: "Rounded" },
  { value: "dots", label: "Dots" },
  { value: "gapped", label: "Gapped" },
  { value: "bars-vertical", label: "V-bars" },
  { value: "bars-horizontal", label: "H-bars" },
];

const EYE_SHAPES: Array<{ value: EyeShape; label: string }> = [
  { value: "square", label: "Square" },
  { value: "rounded", label: "Rounded" },
  { value: "circle", label: "Circle" },
];

const ERROR_CORRECTION_OPTIONS: Array<{
  value: QRConfig["ec_level"];
  label: string;
  description: string;
}> = [
  { value: "L", label: "L", description: "Recovers ~7% damage. Smallest code." },
  { value: "M", label: "M", description: "Recovers ~15% damage." },
  { value: "Q", label: "Q", description: "Recovers ~25% damage. Good default." },
  { value: "H", label: "H", description: "Recovers ~30% damage. Use with logos." },
];

const HEX = /^#[0-9a-f]{6}$/i;

export function StyleControls({
  config,
  onConfigChange,
  disabled = false,
}: StyleControlsProps) {
  const usesRoundness =
    config.eye_frame === "rounded" || config.eye_ball === "rounded";
  const ecDescription = ERROR_CORRECTION_OPTIONS.find(
    (o) => o.value === config.ec_level
  )?.description;

  return (
    <Card>
      <CardContent className="p-6 space-y-6">
        <Section title="Modules">
          <Segmented
            label="Module style"
            columns={3}
            value={config.style}
            options={STYLE_OPTIONS}
            onChange={(style) => onConfigChange({ style })}
            disabled={disabled}
          />
        </Section>

        <Separator />

        <Section title="Colors">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <ColorField
              id="dark-color"
              label="Foreground"
              value={config.dark_color}
              onChange={(dark_color) => onConfigChange({ dark_color })}
              disabled={disabled}
            />
            <ColorField
              id="light-color"
              label="Background"
              value={config.light_color}
              onChange={(light_color) => onConfigChange({ light_color })}
              disabled={disabled}
            />
          </div>
        </Section>

        <Separator />

        <Section
          title="Eyes"
          hint="The three corner markers scanners use to find the code."
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label className="text-xs text-muted-foreground">Frame</Label>
              <Segmented
                label="Eye frame"
                value={config.eye_frame}
                options={EYE_SHAPES.map((o) => ({
                  ...o,
                  icon: (
                    <EyeIcon
                      frame={o.value}
                      ball={config.eye_ball}
                      radius={config.eye_radius}
                    />
                  ),
                }))}
                onChange={(eye_frame) => onConfigChange({ eye_frame })}
                disabled={disabled}
              />
            </div>
            <div className="space-y-2">
              <Label className="text-xs text-muted-foreground">Ball</Label>
              <Segmented
                label="Eye ball"
                value={config.eye_ball}
                options={EYE_SHAPES.map((o) => ({
                  ...o,
                  icon: (
                    <EyeIcon
                      frame={config.eye_frame}
                      ball={o.value}
                      radius={config.eye_radius}
                    />
                  ),
                }))}
                onChange={(eye_ball) => onConfigChange({ eye_ball })}
                disabled={disabled}
              />
            </div>
          </div>

          <SliderRow
            id="eye-radius"
            label="Roundness"
            display={`${Math.round(config.eye_radius * 100)}%`}
            value={config.eye_radius}
            onChange={(eye_radius) => onConfigChange({ eye_radius })}
            min={0}
            max={1}
            step={0.05}
            disabled={disabled || !usesRoundness}
            hint={usesRoundness ? undefined : "Applies to rounded shapes."}
          />

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <Label htmlFor="eye-color" className="text-xs text-muted-foreground">
                Eye color
              </Label>
              {config.eye_color && (
                <button
                  type="button"
                  onClick={() => onConfigChange({ eye_color: "" })}
                  disabled={disabled}
                  className="text-xs text-muted-foreground underline underline-offset-2 hover:text-foreground"
                >
                  Match foreground
                </button>
              )}
            </div>
            <ColorField
              id="eye-color"
              value={config.eye_color || config.dark_color}
              onChange={(eye_color) => onConfigChange({ eye_color })}
              disabled={disabled}
            />
          </div>
        </Section>

        <Separator />

        <Section title="Error correction" hint={ecDescription}>
          <Segmented
            label="Error correction level"
            columns={4}
            value={config.ec_level}
            options={ERROR_CORRECTION_OPTIONS}
            onChange={(ec_level) => onConfigChange({ ec_level })}
            disabled={disabled}
          />
        </Section>

        <Separator />

        <Section title="Size & shape">
          <SliderRow
            id="size"
            label="Output size"
            display={`${config.size} px`}
            value={config.size}
            onChange={(size) => onConfigChange({ size })}
            min={256}
            max={2048}
            step={64}
            disabled={disabled}
          />
          <SliderRow
            id="border"
            label="Quiet zone"
            display={`${config.border} modules`}
            value={config.border}
            onChange={(border) => onConfigChange({ border })}
            min={0}
            max={10}
            step={1}
            disabled={disabled}
            hint={
              config.border < 2
                ? "Under 2 modules, some scanners struggle."
                : undefined
            }
          />
          <SliderRow
            id="qr-radius"
            label="Corner radius"
            display={`${config.qr_radius} px`}
            value={config.qr_radius}
            onChange={(qr_radius) => onConfigChange({ qr_radius })}
            min={0}
            max={100}
            step={1}
            disabled={disabled}
            hint={config.qr_radius > 0 ? "Corners become transparent." : undefined}
          />
        </Section>

        <Separator />

        <Section title="File">
          <SliderRow
            id="compress-level"
            label="PNG compression"
            display={`${config.compress_level} / 9`}
            value={config.compress_level}
            onChange={(compress_level) => onConfigChange({ compress_level })}
            min={0}
            max={9}
            step={1}
            disabled={disabled}
          />
          <SliderRow
            id="quantize-colors"
            label="Palette"
            display={`${config.quantize_colors} colors`}
            value={config.quantize_colors}
            onChange={(quantize_colors) => onConfigChange({ quantize_colors })}
            min={2}
            max={256}
            step={2}
            disabled={disabled}
            hint="Fewer colors means a smaller file but rougher edges."
          />
        </Section>
      </CardContent>
    </Card>
  );
}

function Section({
  title,
  hint,
  children,
}: {
  title: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <section className="space-y-4">
      <div className="space-y-1">
        <h3 className="text-sm font-semibold tracking-tight">{title}</h3>
        {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
      </div>
      {children}
    </section>
  );
}

function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
  disabled,
  columns = 3,
}: {
  label: string;
  value: T;
  options: Array<{ value: T; label: string; icon?: ReactNode }>;
  onChange: (value: T) => void;
  disabled?: boolean;
  columns?: 3 | 4;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className={cn("grid gap-2", columns === 4 ? "grid-cols-4" : "grid-cols-3")}
    >
      {options.map((option) => {
        const selected = option.value === value;
        return (
          <Button
            key={option.value}
            type="button"
            variant={selected ? "default" : "outline"}
            size="sm"
            aria-pressed={selected}
            onClick={() => onChange(option.value)}
            disabled={disabled}
            className={cn("h-auto py-2", option.icon && "flex-col gap-1.5")}
          >
            {option.icon}
            <span className="text-xs">{option.label}</span>
          </Button>
        );
      })}
    </div>
  );
}

/** Miniature eye, drawn with the same proportions the backend renders. */
function EyeIcon({
  frame,
  ball,
  radius,
}: {
  frame: EyeShape;
  ball: EyeShape;
  radius: number;
}) {
  // 7x7 modules at 2 units each; the frame is a 2-unit stroke centred 1 unit in
  const frameRx =
    frame === "circle" ? 6 : frame === "rounded" ? Math.max(0, radius * 7 - 1) : 0;
  const ballRx = ball === "circle" ? 3 : ball === "rounded" ? radius * 3 : 0;
  return (
    <svg viewBox="0 0 14 14" className="h-6 w-6" aria-hidden="true">
      <rect
        x="1"
        y="1"
        width="12"
        height="12"
        rx={frameRx}
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
      />
      <rect x="4" y="4" width="6" height="6" rx={ballRx} fill="currentColor" />
    </svg>
  );
}

function ColorField({
  id,
  label,
  value,
  onChange,
  disabled,
}: {
  id: string;
  label?: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  // Local text so a half-typed hex doesn't reach the backend
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);

  return (
    <div className="space-y-2">
      {label && (
        <Label htmlFor={id} className="text-xs text-muted-foreground">
          {label}
        </Label>
      )}
      <div className="flex gap-2">
        <input
          type="color"
          aria-label={`${label ?? "Eye color"} picker`}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          disabled={disabled}
          className="h-10 w-12 shrink-0 cursor-pointer rounded-md border border-input bg-background p-1 disabled:cursor-not-allowed disabled:opacity-50"
        />
        <Input
          id={id}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            if (HEX.test(e.target.value)) onChange(e.target.value);
          }}
          onBlur={() => setText(value)}
          disabled={disabled}
          spellCheck={false}
          className="font-mono uppercase"
        />
      </div>
    </div>
  );
}

function SliderRow({
  id,
  label,
  display,
  value,
  onChange,
  min,
  max,
  step,
  disabled,
  hint,
}: {
  id: string;
  label: string;
  display: string;
  value: number;
  onChange: (value: number) => void;
  min: number;
  max: number;
  step: number;
  disabled?: boolean;
  hint?: string;
}) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <Label htmlFor={id} className="text-xs text-muted-foreground">
          {label}
        </Label>
        <span className="text-xs font-mono tabular-nums">{display}</span>
      </div>
      <Slider
        id={id}
        value={[value]}
        onValueChange={([v]) => onChange(v)}
        min={min}
        max={max}
        step={step}
        disabled={disabled}
      />
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}
