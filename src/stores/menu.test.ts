import { Download } from 'lucide-react';
import { expect, it } from 'vitest';
import { useMenu, type MenuEntry } from './menu';

const entry = (label: string, unless?: () => Promise<boolean>): MenuEntry => ({ label, icon: Download, run: () => undefined, unless });

it('hides what no longer applies and keeps what cannot be checked', async () => {
  useMenu.getState().open(1, 2, [
    entry('siempre'),
    entry('descargada', () => Promise.resolve(true)),
    entry('pendiente', () => Promise.resolve(false)),
    entry('sin respuesta', () => Promise.reject(new Error('x'))),
  ]);
  await expect.poll(() => useMenu.getState().menu?.entries.map((e) => e.label)).toEqual(['siempre', 'pendiente', 'sin respuesta']);
});
