import { useLayoutEffect, useRef, type PointerEvent } from 'react';

/** Lo que hay que mover el puntero para que sea arrastrar y no pulsar. */
const START = 6;
/** A esta distancia del borde, la lista se desplaza sola. */
const EDGE = 56;
const MAX_STEP = 18;

const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value));

/** La zona que se desplaza y contiene `list`. */
export function scroller(list: HTMLElement): HTMLElement {
  for (let box: HTMLElement | null = list; box; box = box.parentElement) {
    if (/auto|scroll/.test(getComputedStyle(box).overflowY)) return box;
  }
  return list;
}

/**
 * Ordenar arrastrando: la fila va con el puntero, las demás le hacen sitio y la lista se desplaza en los bordes.
 * Las primeras `fixed` filas (lo escuchado y la que suena) no se mueven. `onMove` recibe la fila y su nuevo lugar.
 */
export function useDragOrder(ids: string[], onMove: (id: string, to: number) => void, fixed: number, enabled = true) {
  const finish = useRef<(() => void) | null>(null);
  const key = ids.join();
  // Al llegar el orden nuevo (o cambiar la lista a mitad), las filas vuelven a su sitio natural.
  useLayoutEffect(() => () => finish.current?.(), [key]);

  const onPointerDown = (event: PointerEvent<HTMLUListElement>) => {
    const list = event.currentTarget;
    const rows = [...list.children] as HTMLElement[];
    const row = (event.target as Element).closest('li');
    const from = row ? rows.indexOf(row) : -1;
    const id = ids[from];
    if (!enabled || event.button !== 0 || !row || from < fixed || id === undefined) return;
    finish.current?.();
    const box = scroller(list);
    const size = row.offsetHeight;
    const startY = event.clientY;
    const startScroll = box.scrollTop;
    const grab = startY - row.getBoundingClientRect().top;
    let y = startY;
    let to = from;
    let dragging = false;
    let frame = 0;

    const tick = () => {
      const view = box.getBoundingClientRect();
      const over = Math.min(0, y - view.top - EDGE) + Math.max(0, y - view.bottom + EDGE);
      if (over) box.scrollTop += clamp(over / 3, -MAX_STEP, MAX_STEP);
      // Aunque el puntero se pase del borde, la fila se queda a la vista.
      const seen = clamp(y, view.top + grab, view.bottom - size + grab);
      const shift = clamp(seen - startY + box.scrollTop - startScroll, (fixed - from) * size, (rows.length - 1 - from) * size);
      row.style.transform = `translateY(${shift}px)`;
      const next = from + Math.round(shift / size);
      if (next !== to) {
        for (let i = Math.min(from, to, next); i <= Math.max(from, to, next); i += 1) {
          const other = rows[i];
          if (!other || i === from) continue;
          const step = i > from && i <= next ? -size : i < from && i >= next ? size : 0;
          other.style.transform = step ? `translateY(${step}px)` : '';
        }
        to = next;
      }
      frame = requestAnimationFrame(tick);
    };
    const move = (e: globalThis.PointerEvent) => {
      y = e.clientY;
      if (dragging || Math.abs(y - startY) < START) return;
      dragging = true;
      list.dataset.sorting = '';
      row.dataset.held = '';
      frame = requestAnimationFrame(tick);
    };
    const release = () => {
      cancelAnimationFrame(frame);
      removeEventListener('pointermove', move);
      removeEventListener('pointerup', drop);
      removeEventListener('pointercancel', clean);
      removeEventListener('keydown', escape, true);
    };
    const clean = () => {
      release();
      finish.current = null;
      delete list.dataset.sorting;
      delete row.dataset.held;
      rows.forEach((other) => (other.style.transform = ''));
    };
    const drop = () => {
      release();
      if (!dragging) return clean();
      // Soltar no es pulsar la canción.
      const stop = (e: Event) => e.stopPropagation();
      addEventListener('click', stop, { capture: true, once: true });
      setTimeout(() => removeEventListener('click', stop, true));
      if (to === from) return clean();
      onMove(id, to);
      // Se queda donde se soltó hasta que llegue el orden nuevo.
      setTimeout(() => finish.current === clean && clean(), 1500);
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || !dragging) return;
      e.stopPropagation();
      clean();
    };
    finish.current = clean;
    addEventListener('pointermove', move);
    addEventListener('pointerup', drop);
    addEventListener('pointercancel', clean);
    addEventListener('keydown', escape, true);
  };

  return { onPointerDown, onDragStart: (event: { preventDefault: () => void }) => event.preventDefault() };
}
