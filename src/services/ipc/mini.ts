import { isTauri } from '@tauri-apps/api/core';
import { getCurrentWindow } from '@tauri-apps/api/window';
import { call } from './invoke';

export const mini = {
  open: () => call<null>('mini_open'),
  close: () => call<null>('mini_close'),
};

/** La ventana flotante carga la misma página con otra etiqueta. */
export function isMiniWindow(): boolean {
  if (isTauri()) return getCurrentWindow().label === 'mini';
  return new URLSearchParams(location.search).has('mini');
}
