import type { CSSProperties } from 'react';
import { readable } from './tint';
import { useCoverColor } from './useCoverColor';

export type TintShape = 'bar' | 'top' | 'panel';

/** Atributos para pintar un contenedor con el color de la portada (ver styles/tint.css). */
export function useTint(cover: string | null | undefined, shape: TintShape) {
  const color = useCoverColor(cover ?? null);
  if (!color) return {};
  return { 'data-tinted': shape, style: { '--tint': readable(color) } as CSSProperties };
}
