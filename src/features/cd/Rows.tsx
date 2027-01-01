import { useVirtualizer } from '@tanstack/react-virtual';
import { useEffect, useRef, type ReactNode } from 'react';
import styles from './back.module.css';

type Props = { count: number; size: number; current?: number; row: (index: number) => ReactNode };

/** Lista larga: solo existen las filas que se ven. Se desplaza hasta la que suena. */
export function Rows({ count, size, current = -1, row }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const virtual = useVirtualizer({ count, getScrollElement: () => box.current, estimateSize: () => size, overscan: 6 });
  useEffect(() => {
    if (current >= 0) virtual.scrollToIndex(current, { align: 'center' });
  }, [current, virtual]);
  return (
    <div ref={box} className={styles.rows}>
      <div style={{ position: 'relative', height: virtual.getTotalSize() }}>
        {virtual.getVirtualItems().map((item) => (
          <div key={item.key} className={styles.slot} style={{ transform: `translateY(${item.start}px)`, height: size }}>
            {row(item.index)}
          </div>
        ))}
      </div>
    </div>
  );
}
