import { ChevronLeft, ChevronRight } from 'lucide-react';
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { useT } from '../../../i18n';
import styles from './Carousel.module.css';

/** Parte de lo visible que avanza cada flecha: siempre queda alguna tarjeta conocida. */
const PAGE = 0.8;

/** Fila que se desliza; cada flecha solo sale si queda algo hacia ese lado. */
export function Carousel({ title, children }: { title: string; children: ReactNode }) {
  const t = useT();
  const row = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState({ back: false, forward: false });

  const measure = useCallback(() => {
    const box = row.current;
    if (!box) return;
    const back = box.scrollLeft > 1;
    const forward = box.scrollLeft + box.clientWidth < box.scrollWidth - 1;
    setMore((was) => (was.back === back && was.forward === forward ? was : { back, forward }));
  }, []);
  useEffect(() => {
    const observer = new ResizeObserver(measure);
    if (row.current) observer.observe(row.current);
    return () => observer.disconnect();
  }, [measure]);
  useEffect(measure, [measure, children]);

  const slide = (way: 1 | -1) => row.current?.scrollBy({ left: way * row.current.clientWidth * PAGE, behavior: 'smooth' });
  return (
    <section>
      {title && <h2 className={styles.title}>{title}</h2>}
      <div className={styles.frame}>
        <div ref={row} className={styles.row} onScroll={measure}>{children}</div>
        {more.back && (
          <button type="button" className={styles.arrow} data-side="back" aria-label={t('carousel.back')} title={t('carousel.back')} onClick={() => slide(-1)}>
            <ChevronLeft size={24} aria-hidden />
          </button>
        )}
        {more.forward && (
          <button type="button" className={styles.arrow} data-side="forward" aria-label={t('carousel.forward')} title={t('carousel.forward')} onClick={() => slide(1)}>
            <ChevronRight size={24} aria-hidden />
          </button>
        )}
      </div>
    </section>
  );
}
