import type { CSSProperties } from 'react';

/** Coordenadas del lienzo original de v5; la escena recorta su margen vacío. */
const STAGE = { x: 60, y: 12, width: 1092, height: 800 };

export const STAGE_PX = { width: 680, height: 498 };
/** Los botones de la ventana, en la esquina del tocadiscos y centrados con los demás. */
export const KEYS = { left: 550, top: 16 };
export const CATALOG_WIDTH = 360;
/** Alto de la ventana con la hoja desplegada bajo la carátula. */
export const INSERT_HEIGHT = 604;

export function place(x: number, y: number, width: number, height: number): CSSProperties {
  return {
    left: `${((x - STAGE.x) / STAGE.width) * 100}%`,
    top: `${((y - STAGE.y) / STAGE.height) * 100}%`,
    width: `${(width / STAGE.width) * 100}%`,
    height: `${(height / STAGE.height) * 100}%`,
  };
}
