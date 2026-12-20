import type { ReactNode } from 'react';
import styles from './Carousel.module.css';

export function Carousel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      {title && <h2 className={styles.title}>{title}</h2>}
      <div className={styles.row}>{children}</div>
    </section>
  );
}
