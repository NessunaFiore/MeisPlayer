import { useEffect, useRef } from 'react';
import { resizeWindow } from '../../services/ipc/window';

type Size = { width: number; height: number };

/** La ventana sin marco mide lo que ocupa el tema. `first`: con la que se abre. */
export function useWindowSize({ width, height }: Size, first: Size) {
  const applied = useRef(first);
  useEffect(() => {
    const before = applied.current;
    if (before.width === width && before.height === height) return;
    const apply = () => {
      applied.current = { width, height };
      void resizeWindow(width, height);
    };
    if (width >= before.width && height >= before.height) {
      apply();
      return;
    }
    // Espera a que termine la animación de cierre antes de encoger el swapchain transparente de WebView2.
    const timer = window.setTimeout(apply, 500);
    return () => window.clearTimeout(timer);
  }, [width, height]);
}
