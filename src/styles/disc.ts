import { luminance, mix } from './palette';

/** Tintas de la contraportada, sacadas del color de la portada. */
export type DiscTone = { bg: string; side: string; ink: string; soft: string; hair: string; hot: string };

/** Papel de un disco grabado en casa o sin portada. */
export const PAPER = '#f4f1e8';
export const PEN = '#1d2b6b';
export const PRINT = { text: '#ffffff', shadow: '#000000', blank: '#dddddd', metalLight: '#e8ebee', metalDark: '#b8bec6' };
const PAPER_BACK = '#e4e0d4';

/** Sobre un fondo claro, letras oscuras; sobre uno oscuro, blancas. */
export function discTone(color: string | null): DiscTone {
  const bg = color ?? PAPER_BACK;
  const light = luminance(bg) > 0.2;
  const ink = light ? '#15161a' : '#ffffff';
  return { bg, side: mix(bg, '#000000', light ? 0.14 : 0.3), ink, soft: `${ink}d9`, hair: `${ink}66`, hot: light ? ink : '#ffe17a' };
}
