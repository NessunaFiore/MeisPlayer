import { useLayoutEffect, useRef } from 'react';
import { scroller } from './useDragOrder';

/** Al abrir la cola y al cambiar de canción, la que suena queda arriba, con la anterior asomando. */
export function useFollow(current: string | null) {
  const list = useRef<HTMLUListElement>(null);
  const opened = useRef(false);
  useLayoutEffect(() => {
    const row = list.current?.querySelector<HTMLElement>('[aria-current="true"]')?.closest('li');
    if (!row || list.current?.dataset.sorting !== undefined) return;
    const box = scroller(row);
    const top = box.scrollTop + row.getBoundingClientRect().top - box.getBoundingClientRect().top - row.offsetHeight;
    box.scrollTo({ top, behavior: opened.current ? 'smooth' : 'auto' });
    opened.current = true;
  }, [current]);
  return list;
}
