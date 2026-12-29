import { useEffect } from 'react';
import { isVinylWindow, setWindowTheme } from '../services/ipc/window';
import { buildCustomPalette, luminance } from '../styles/palette';
import type { Settings } from '../types/generated/Settings';

const LAST = 'meis-look';

/** Antes de que lleguen los ajustes se pinta con el último aspecto, no con el original. */
export function restoreLook() {
  const root = document.documentElement;
  if (isVinylWindow()) root.dataset.frameless = '';
  try {
    const { style, ...data } = JSON.parse(localStorage.getItem(LAST) ?? '{}') as Record<string, string>;
    Object.assign(root.dataset, data);
    if (style) root.style.cssText = style;
  } catch {
    localStorage.removeItem(LAST);
  }
}

/** Aplica tema y fuente en caliente sobre el elemento raíz. */
export function useTheme(settings: Settings | undefined) {
  useEffect(() => {
    if (!settings) return;
    const root = document.documentElement;
    const vinyl = settings.skin === 'vinyl';
    root.dataset.theme = settings.theme;
    root.dataset.skin = settings.skin;
    root.dataset.font = settings.font;
    const custom = buildCustomPalette(settings.customPrimary, settings.customSecondary);
    for (const [name, value] of Object.entries(custom)) {
      if (settings.theme === 'custom' && !vinyl) root.style.setProperty(name, value);
      else root.style.removeProperty(name);
    }
    const light =
      !vinyl &&
      (settings.theme === 'light' ||
        settings.theme === 'blancos' ||
        (settings.theme === 'custom' && luminance(settings.customSecondary) > 0.42));
    root.style.colorScheme = light ? 'light' : 'dark';
    localStorage.setItem(LAST, JSON.stringify({ theme: settings.theme, skin: settings.skin, font: settings.font, style: root.style.cssText }));
    void setWindowTheme(light ? 'light' : 'dark');
  }, [settings]);
}
