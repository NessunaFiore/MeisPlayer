import { Music } from 'lucide-react';
import { useState } from 'react';
import styles from './CoverImage.module.css';

type Props = { src?: string; tone?: number; round?: boolean; className?: string };

export function CoverImage({ src, tone = 1, round, className = '' }: Props) {
  const [failed, setFailed] = useState(false);
  const classes = `${styles.cover} ${round ? styles.round : ''} ${className}`;
  return (
    <div className={classes} data-tone={tone}>
      {src && !failed ? (
        <img src={src} alt="" loading="lazy" decoding="async" onError={() => setFailed(true)} />
      ) : (
        <Music aria-hidden />
      )}
    </div>
  );
}
