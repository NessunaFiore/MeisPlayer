import { useRef, useState } from 'react';
import gif from '../../assets/egg/foxy.gif';
import scream from '../../assets/egg/foxy.mp3';
import heart from '../../assets/egg/heart.png';
import { useT } from '../../i18n';
import { isFullscreen, setFullscreen } from '../../services/ipc/window';
import styles from './EasterEgg.module.css';

const CLICKS = 11;
const GAP_MS = 2000;

/** El corazón de v5: once toques seguidos sueltan a Foxy. */
export function EasterEgg() {
  const t = useT();
  const count = useRef({ clicks: 0, at: 0 });
  const stop = useRef<(() => void) | null>(null);
  /** Cambia en cada susto para que la animación empiece desde el primer cuadro. */
  const [run, setRun] = useState<number | null>(null);

  const show = async () => {
    const before = await isFullscreen();
    await setFullscreen(true);
    const audio = new Audio(scream);
    const end = () => {
      audio.pause();
      window.removeEventListener('keydown', escape);
      stop.current = null;
      setRun(null);
      void setFullscreen(before);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') end();
    };
    stop.current = end;
    window.addEventListener('keydown', escape);
    // Imagen y sonido arrancan y terminan a la vez.
    audio.addEventListener('playing', () => setRun(Date.now()), { once: true });
    audio.addEventListener('ended', end, { once: true });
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
      {run !== null && (
        <div className={styles.scare} role="presentation">
          <img src={`${gif}?${run}`} alt="" />
        </div>
      )}
    </>
  );
}
