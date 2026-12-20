const hex = (value: number) => Math.round(value).toString(16).padStart(2, '0');

/** Color más repetido: agrupa tonos parecidos y promedia el grupo mayor. */
export function dominantColor(pixels: Uint8ClampedArray): string | null {
  const groups = new Map<number, [number, number, number, number]>();
  for (let i = 0; i + 3 < pixels.length; i += 4) {
    const [r = 0, g = 0, b = 0, a = 0] = pixels.subarray(i, i + 4);
    if (a < 128) continue;
    const key = ((r >> 5) << 6) | ((g >> 5) << 3) | (b >> 5);
    const [count, red, green, blue] = groups.get(key) ?? [0, 0, 0, 0];
    groups.set(key, [count + 1, red + r, green + g, blue + b]);
  }
  let best: [number, number, number, number] | undefined;
  for (const group of groups.values()) if (!best || group[0] > best[0]) best = group;
  if (!best) return null;
  const [count, red, green, blue] = best;
  return `#${hex(red / count)}${hex(green / count)}${hex(blue / count)}`;
}
