/** Paleta personalizada a partir de dos colores, con texto contrastado. */

export const DEFAULT_PRIMARY = '#F044A8';
export const DEFAULT_SECONDARY = '#16111B';

type Rgb = [number, number, number];

function toRgb(hex: string): Rgb {
  const value = Number.parseInt(hex.slice(1), 16);
  return [(value >> 16) & 255, (value >> 8) & 255, value & 255];
}

export function mix(a: string, b: string, weight: number): string {
  const from = toRgb(a);
  const to = toRgb(b);
  const channel = (i: 0 | 1 | 2) =>
    Math.round(from[i] * (1 - weight) + to[i] * weight)
      .toString(16)
      .padStart(2, '0');
  return `#${channel(0)}${channel(1)}${channel(2)}`;
}

export function luminance(hex: string): number {
  const [r, g, b] = toRgb(hex).map((c) => {
    const v = c / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  }) as Rgb;
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a: string, b: string): number {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (high + 0.05) / (low + 0.05);
}

export function textOn(background: string): string {
  const light = '#ffffff';
  const dark = '#16161a';
  return contrast(background, light) >= contrast(background, dark) ? light : dark;
}

export function buildCustomPalette(primary: string, secondary: string): Record<string, string> {
  const isLight = luminance(secondary) > 0.42;
  const toward = isLight ? '#000000' : '#ffffff';
  const text = isLight ? '#1a1a1f' : '#f4f2f7';
  const selected = mix(secondary, primary, isLight ? 0.22 : 0.34);
  return {
    '--color-bg': secondary,
    '--color-surface': mix(secondary, '#ffffff', isLight ? 0.45 : 0.06),
    '--color-surface-raised': mix(secondary, toward, 0.1),
    '--color-sidebar': mix(secondary, toward, 0.04),
    '--color-text': text,
    '--color-text-muted': mix(text, secondary, 0.3),
    '--color-accent': primary,
    '--color-accent-hover': mix(primary, toward, 0.16),
    '--color-on-accent': textOn(primary),
    '--color-border': mix(secondary, toward, 0.16),
    '--color-hover': mix(secondary, primary, isLight ? 0.14 : 0.2),
    '--color-selected': selected,
    '--color-on-selected': textOn(selected),
    '--color-track': mix(secondary, toward, 0.14),
  };
}
