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
  onContextMenu?: (event: MouseEvent) => void;
  onPointerEnter?: () => void;
  onPointerLeave?: () => void;
};

export function Card({ title, subtitle, tone, round, src, onClick, ...events }: Props) {
  return (
    <button type="button" className={styles.card} onClick={onClick} {...events}>
      <div className={styles.art}>
        <CoverImage src={src} tone={tone} round={round} />
        <span className={styles.play}>
          <Play size={18} fill="currentColor" aria-hidden />
        </span>
      </div>
      <span className={styles.title}>{title}</span>
      <span className={styles.subtitle}>{subtitle}</span>
    </button>
  );
}
