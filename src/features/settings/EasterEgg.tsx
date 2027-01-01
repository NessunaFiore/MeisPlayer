import { useRef, useState } from 'react';
import gif from '../../assets/egg/foxy.gif';
import scream from '../../assets/egg/foxy.mp3';
import heart from '../../assets/egg/heart.png';
import { useT } from '../../i18n';
import styles from './EasterEgg.module.css';

const CLICKS = 11;
const GAP_MS = 2000;

/** El corazón de v5: once toques seguidos sueltan a Foxy sobre la ventana, transparente y sincronizado. */
export function EasterEgg() {
  const t = useT();
  const count = useRef({ clicks: 0, at: 0 });
  const stop = useRef<(() => void) | null>(null);
  const [src, setSrc] = useState<string | null>(null);

  const show = async () => {
    const fresh = `${gif}?${Date.now()}`;
    const preload = new Image();
    preload.src = fresh;
    const audio = new Audio(scream);
    audio.preload = 'auto';

    const imgReady = preload.decode().catch(() => {});
    const audioReady = new Promise<void>((resolve) => {
      if (audio.readyState >= 3) {
        resolve();
        return;
      }
      audio.addEventListener('canplaythrough', () => resolve(), { once: true });
      audio.addEventListener('error', () => resolve(), { once: true });
      window.setTimeout(resolve, 400);
    });

    const end = () => {
      audio.pause();
      window.removeEventListener('keydown', escape);
      stop.current = null;
      setSrc(null);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') end();
    };
    stop.current = end;
    window.addEventListener('keydown', escape);

    await Promise.all([imgReady, audioReady]);
    if (stop.current !== end) return;
    audio.addEventListener('ended', end, { once: true });
    setSrc(fresh);
    await audio.play().catch(end);
  };

  const touch = () => {
    const now = Date.now();
    const clicks = now - count.current.at < GAP_MS ? count.current.clicks + 1 : 1;
    count.current = { clicks: clicks % CLICKS, at: now };
    if (clicks === CLICKS && !stop.current) void show();
  };

  return (
    <>
      <button type="button" className={styles.heart} aria-label={t('settings.heart')} onClick={touch}>
        <img src={heart} alt="" />
      </button>
      {src !== null && (
        <div className={styles.scare} role="presentation">
          <img src={src} alt="" />
        </div>
      )}
    </>
  );
}
