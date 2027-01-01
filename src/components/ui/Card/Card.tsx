import { Play } from 'lucide-react';
import { useState, type CSSProperties, type MouseEvent } from 'react';
import { thumbnail, useCoverColor } from '../../../hooks/useCoverColor';
import { CoverImage } from '../CoverImage/CoverImage';
import styles from './Card.module.css';

type Props = {
  title: string;
  subtitle: string;
  tone: number;
  round?: boolean;
  /** Disco que asoma o portadas apiladas detrás. */
  shape?: 'disc' | 'stack';
  src?: string;
  onClick: () => void;
  /** El botón de reproducir de la portada; sin él, no se muestra. */
  onPlay?: () => void;
  onContextMenu?: (event: MouseEvent) => void;
  onPointerEnter?: () => void;
  onPointerLeave?: () => void;
};

export function Card({ title, subtitle, tone, round, shape, src, onClick, onPlay, ...events }: Props) {
  // El color se calcula cuando la portada ya se ve, y con una copia mínima.
  const [loaded, setLoaded] = useState<string>();
  const color = useCoverColor(shape === 'disc' && src && loaded === src ? thumbnail(src) : null);
  const disc = color ? ({ '--disc': color } as CSSProperties) : undefined;
  const click = (event: MouseEvent) => {
    // El segundo clic de un doble clic no vuelve a empezar.
    if (event.detail > 1) return;
    if (onPlay && (event.target as Element).closest('[data-play]')) onPlay();
    else onClick();
  };
  return (
    <button type="button" className={styles.card} onClick={click} {...events}>
      <div className={styles.art} data-shape={shape} style={disc}>
        <CoverImage src={src} tone={tone} round={round} onLoad={shape === 'disc' ? () => setLoaded(src) : undefined} />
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
