import { invoke, isTauri } from '@tauri-apps/api/core';
import { LogicalSize } from '@tauri-apps/api/dpi';
import { getCurrentWindow } from '@tauri-apps/api/window';
import { openUrl } from '@tauri-apps/plugin-opener';

export async function setWindowTheme(theme: 'light' | 'dark'): Promise<void> {
  if (isTauri()) await getCurrentWindow().setTheme(theme);
}

export async function closeWindow(): Promise<void> {
  if (isTauri()) await getCurrentWindow().close();
}

export async function minimizeWindow(): Promise<void> {
  if (isTauri()) await getCurrentWindow().minimize();
}

/** Mueve la ventana con el ratón hasta que se suelte el botón. */
export async function dragWindow(): Promise<void> {
  if (isTauri()) await invoke('window_drag');
}

/** Sale de la aplicación, sin quedarse en la bandeja. */
export async function quitApp(): Promise<void> {
  if (isTauri()) await invoke('app_quit');
}

export async function isFullscreen(): Promise<boolean> {
  return isTauri() ? getCurrentWindow().isFullscreen() : false;
}

export async function setFullscreen(on: boolean): Promise<void> {
  if (isTauri()) await getCurrentWindow().setFullscreen(on);
}

/** Los temas con aspecto propio abren su ventana, sin marco ni fondo. */
export function isSkinWindow(): boolean {
  return isTauri() && getCurrentWindow().label === 'vinyl';
}

export async function resizeWindow(width: number, height: number): Promise<void> {
  if (isTauri()) await getCurrentWindow().setSize(new LogicalSize(width, height));
}

export async function openExternal(url: string): Promise<void> {
  if (isTauri()) await openUrl(url);
  else window.open(url, '_blank', 'noopener');
}
