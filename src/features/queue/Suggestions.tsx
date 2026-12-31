import { Trash2, X } from 'lucide-react';
import type { MouseEvent } from 'react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { formatTime } from '../../hooks/format';
import { toneOf } from '../../hooks/tone';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { useMenu } from '../../stores/menu';
import { usePlayer } from '../../stores/player';
import type { Track } from '../../types/generated/Track';
import { trackActions } from '../player/trackActions';
import styles from './QueuePanel.module.css';

/** Lo que sonará al terminar la cola. Si se repite, no se muestra: la cola vuelve a empezar. */
export function Suggestions() {
  const t = useT();
  const tracks = usePlayer((s) => s.queue.suggestions);
  const repeat = usePlayer((s) => s.queue.repeat);
  const openMenu = useMenu((s) => s.open);
  if (repeat !== 'off' || tracks.length === 0) return null;
  const menu = (event: MouseEvent, track: Track) => {
    event.preventDefault();
    openMenu(event.clientX, event.clientY, [
      ...trackActions(track, t),
      { label: t('menu.remove'), icon: Trash2, run: () => void queue.removeSuggestion(track.id) },
    ]);
  };
  return (
    <section aria-label={t('queue.suggested')}>
      <h3 className={styles.heading}>{t('queue.suggested')}</h3>
      <ul>
        {tracks.map((track) => (
          <li key={track.id} className={styles.item}>
            <button type="button" className={styles.row} onClick={() => void queue.playSuggestion(track.id)} onContextMenu={(event) => menu(event, track)}>
              <CoverImage src={track.coverUrl ?? undefined} tone={toneOf(track.id)} className={styles.cover} />
              <span className={styles.text}>
                <span>{track.title}</span>
                <span className={styles.muted}>{track.artists.join(', ')}</span>
              </span>
              <span className={styles.muted}>{track.durationMs ? formatTime(track.durationMs) : ''}</span>
            </button>
            <IconButton icon={X} label={t('menu.remove')} onClick={() => void queue.removeSuggestion(track.id)} />
          </li>
        ))}
      </ul>
    </section>
  );
}
