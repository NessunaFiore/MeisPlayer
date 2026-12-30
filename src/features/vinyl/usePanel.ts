import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Un panel que sigue montado hasta que termina la animación con la que se guarda.
 * Incluye un temporizador de respaldo por si `onAnimationEnd` se pierde (p. ej.
 * `prefers-reduced-motion` o un redimensionado de WebView2 durante el cierre).
 */
export function usePanel(closeMs = 500) {
  const [open, setOpen] = useState(false);
  const [mounted, setMounted] = useState(false);
  const openRef = useRef(open);
  openRef.current = open;

  if (open && !mounted) setMounted(true);

  useEffect(() => {
    if (open || !mounted) return;
    const timer = window.setTimeout(() => {
      if (!openRef.current) setMounted(false);
    }, closeMs + 120);
    return () => window.clearTimeout(timer);
  }, [open, mounted, closeMs]);

  const toggle = useCallback(() => setOpen((now) => !now), []);
  const gone = useCallback(() => {
    if (!openRef.current) setMounted(false);
  }, []);

  return { open, mounted, toggle, gone };
}
