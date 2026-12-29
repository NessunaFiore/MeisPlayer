import type { CSSProperties } from 'react';
import discUrl from '../../assets/vinyl/disc.webp';
import { useCoverColor } from '../../hooks/useCoverColor';
import styles from './deck.module.css';

/** Tiñe el disco con el color mayoritario de la portada, sin perder los surcos. */
export function DiscTint({ cover }: { cover: string | null }) {
  const color = useCoverColor(cover);
  if (!color) return null;
  return <span className={styles.tint} style={{ '--disc': color, maskImage: `url(${discUrl})` } as CSSProperties} aria-hidden />;
}
