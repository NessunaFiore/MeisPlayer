import { useState } from 'react';

/** Un panel que sigue montado hasta que termina la animación con la que se guarda. */
export function usePanel() {
  const [open, setOpen] = useState(false);
  const [mounted, setMounted] = useState(false);
  if (open && !mounted) setMounted(true);
  return { open, mounted, toggle: () => setOpen((now) => !now), gone: () => setMounted(false) };
}
