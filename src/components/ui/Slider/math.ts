export type Range = { min: number; max: number; step: number };

export function snap(value: number, { min, max, step }: Range): number {
  const stepped = min + Math.round((value - min) / step) * step;
  return Math.min(max, Math.max(min, Number(stepped.toFixed(6))));
}

export function valueAt(x: number, left: number, width: number, range: Range): number {
  const ratio = width > 0 ? (x - left) / width : 0;
  return snap(range.min + ratio * (range.max - range.min), range);
}

export function keyValue(key: string, value: number, range: Range): number | null {
  const page = (range.max - range.min) / 10;
  const deltas: Record<string, number> = {
    ArrowLeft: -range.step, ArrowDown: -range.step, ArrowRight: range.step, ArrowUp: range.step,
    PageDown: -page, PageUp: page,
  };
  if (key === 'Home') return range.min;
  if (key === 'End') return range.max;
  const delta = deltas[key];
  return delta === undefined ? null : snap(value + delta, range);
}
