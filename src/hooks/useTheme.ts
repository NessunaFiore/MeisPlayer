import { useEffect } from 'react';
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
    const light =
      !vinyl &&
      (settings.theme === 'light' ||
        settings.theme === 'blancos' ||
        (settings.theme === 'custom' && luminance(settings.customSecondary) > 0.42));
    root.style.colorScheme = light ? 'light' : 'dark';
    void setWindowTheme(light ? 'light' : 'dark');
  }, [settings]);
}
