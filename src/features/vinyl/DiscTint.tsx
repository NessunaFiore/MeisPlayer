import type { CSSProperties } from 'react';
import discUrl from '../../assets/vinyl/disc.webp';
import { useCoverColor } from '../../hooks/useCoverColor';
import { useVinylPrefs } from '../../stores/vinylPrefs';
import styles from './deck.module.css';

/** Vinilo de color: tiñe el disco con el color mayoritario de la portada, sin perder los surcos. */
export function DiscTint({ cover }: { cover: string | null }) {
  const colored = useVinylPrefs((s) => s.colored);
  const color = useCoverColor(cover);
  if (!colored || !color) return null;
  return <span className={styles.tint} style={{ '--disc': color, maskImage: `url(${discUrl})` } as CSSProperties} aria-hidden />;
}
