/** Ajusta el color de la portada como v5: que un texto claro siempre se lea encima. */
export function readable(color: string): string {
  const channels = [1, 3, 5].map((at) => parseInt(color.slice(at, at + 2), 16) / 255);
  const max = Math.max(...channels);
  const min = Math.min(...channels);
  const value = max > 0.45 ? 0.37 : Math.max(max, 0.13);
  const saturation = max === 0 ? 0 : Math.min((max - min) / max, 0.65);
  const floor = value * (1 - saturation);
  const scaled = channels.map((c) => (max === min ? value : floor + ((c - min) / (max - min)) * (value - floor)));
  return `#${scaled.map((c) => Math.round(c * 255).toString(16).padStart(2, '0')).join('')}`;
}
