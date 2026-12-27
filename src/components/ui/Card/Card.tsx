import { Play } from 'lucide-react';
import type { MouseEvent } from 'react';
import { CoverImage } from '../CoverImage/CoverImage';
import styles from './Card.module.css';

type Props = {
  title: string;
  subtitle: string;
  tone: number;
  round?: boolean;
  src?: string;
  onClick: () => void;
  /** El botón de reproducir de la portada; sin él, no se muestra. */
  onPlay?: () => void;
  onContextMenu?: (event: MouseEvent) => void;
  onPointerEnter?: () => void;
  onPointerLeave?: () => void;
};

export function Card({ title, subtitle, tone, round, src, onClick, onPlay, ...events }: Props) {
  const click = (event: MouseEvent) => {
    // El segundo clic de un doble clic no vuelve a empezar.
    if (event.detail > 1) return;
    if (onPlay && (event.target as Element).closest('[data-play]')) onPlay();
    else onClick();
  };
  return (
    <button type="button" className={styles.card} onClick={click} {...events}>
      <div className={styles.art}>
        <CoverImage src={src} tone={tone} round={round} />
        {onPlay && (
          <span className={styles.play} data-play>
            <Play size={18} fill="currentColor" aria-hidden />
          </span>
        )}
      </div>
      <span className={styles.title}>{title}</span>
      <span className={styles.subtitle}>{subtitle}</span>
    </button>
  );
}
