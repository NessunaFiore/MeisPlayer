import { Music } from 'lucide-react';
import { useState } from 'react';
import { coverSource } from '../../../services/covers';
import styles from './CoverImage.module.css';

type Props = { src?: string; tone?: number; round?: boolean; className?: string; onLoad?: () => void };

export function CoverImage({ src, tone = 1, round, className = '', onLoad }: Props) {
  // Se recuerda cuál falló: si llega otra imagen, se intenta con ella.
  const [failed, setFailed] = useState<string>();
  const classes = `${styles.cover} ${round ? styles.round : ''} ${className}`;
  return (
    <div className={classes} data-tone={tone}>
      {src && failed !== src ? (
        <img src={coverSource(src)} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer" onLoad={onLoad} onError={() => setFailed(src)} />
      ) : (
        <Music aria-hidden />
      )}
    </div>
  );
}
