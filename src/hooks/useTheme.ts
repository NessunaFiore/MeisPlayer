import { useEffect } from 'react';
import { isMiniWindow } from '../services/ipc/mini';
import { setWindowTheme } from '../services/ipc/window';
import { buildCustomPalette, luminance } from '../styles/palette';
import type { Settings } from '../types/generated/Settings';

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
    // Cristal: el fondo deja ver el acrílico de Windows.
    const glass = vinyl || isMiniWindow() ? 0 : settings.glass;
    for (const name of ['--color-bg', '--color-surface']) {
      if (settings.theme !== 'custom') root.style.removeProperty(name);
      if (!glass) continue;
      const solid = getComputedStyle(root).getPropertyValue(name).trim();
      root.style.setProperty(name, `color-mix(in srgb, ${solid} ${100 - Math.round(glass * 0.6)}%, transparent)`);
    }
    root.toggleAttribute('data-glass', glass > 0);
    const light =
      !vinyl &&
      (settings.theme === 'light' ||
        settings.theme === 'blancos' ||
        (settings.theme === 'custom' && luminance(settings.customSecondary) > 0.42));
    root.style.colorScheme = light ? 'light' : 'dark';
    void setWindowTheme(light ? 'light' : 'dark');
  }, [settings]);
}
