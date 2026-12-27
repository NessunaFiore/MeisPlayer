import { useEffect, useLayoutEffect, useRef, type KeyboardEvent } from 'react';
import { useMenu } from '../../../stores/menu';
import styles from './ContextMenu.module.css';

/** Menú flotante navegable con el teclado; se cierra con Escape o al salir. */
export function ContextMenu() {
  const menu = useMenu((s) => s.menu);
  const close = useMenu((s) => s.close);
  const ref = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const box = ref.current;
    if (!box || !menu) return;
    box.style.left = `${Math.min(menu.x, innerWidth - box.offsetWidth - 8)}px`;
    box.style.top = `${Math.min(menu.y, innerHeight - box.offsetHeight - 8)}px`;
    box.querySelector('button')?.focus();
  }, [menu]);

  useEffect(() => {
    if (!menu) return;
    const outside = (event: Event) => {
      if (!ref.current?.contains(event.target as Node)) close();
    };
    addEventListener('pointerdown', outside);
    addEventListener('blur', close);
    return () => {
      removeEventListener('pointerdown', outside);
      removeEventListener('blur', close);
    };
  }, [menu, close]);

  if (!menu) return null;

  const keys = (event: KeyboardEvent) => {
    if (event.key === 'Escape') return close();
    const step = event.key === 'ArrowDown' ? 1 : event.key === 'ArrowUp' ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const buttons = [...(ref.current?.querySelectorAll('button') ?? [])];
    const index = buttons.indexOf(document.activeElement as HTMLButtonElement);
    buttons[(index + step + buttons.length) % buttons.length]?.focus();
  };

  return (
    <div ref={ref} className={styles.menu} role="menu" onKeyDown={keys}>
      {menu.entries.map(({ label, icon: Icon, run, filled }, index) => (
        <button
          key={index}
          type="button"
          role="menuitem"
          className={styles.entry}
          onClick={() => {
            close();
            run();
          }}
        >
          <Icon size={16} className={filled ? styles.filled : undefined} aria-hidden />
          {label}
        </button>
      ))}
    </div>
  );
}
