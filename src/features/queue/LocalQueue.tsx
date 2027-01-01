import { ArrowDown, ArrowUp, Trash2, X } from 'lucide-react';
import type { MouseEvent } from 'react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { formatTime } from '../../hooks/format';
import { toneOf } from '../../hooks/tone';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { useMenu } from '../../stores/menu';
import { usePlayer } from '../../stores/player';
import type { QueueItem } from '../../types/generated/QueueItem';
import { trackActions } from '../player/trackActions';
import { playOrder } from './playOrder';
import styles from './QueuePanel.module.css';
import { Suggestions } from './Suggestions';
import { useDragOrder } from './useDragOrder';
import { useFollow } from './useFollow';

/** `by`: en una party, quién pidió cada canción; entonces cada fila lleva su botón de quitar. */
export function LocalQueue({ by }: { by?: Partial<Record<string, string>> }) {
  const t = useT();
  const snapshot = usePlayer((s) => s.queue);
  const { items, currentItemId: current, shuffle } = snapshot;
  const away = usePlayer((s) => s.away !== null);
  const openMenu = useMenu((s) => s.open);
  const shown = playOrder(snapshot);
  const playing = shown.findIndex((item) => item.itemId === current);
  const list = useFollow(current);
  const drag = useDragOrder(
    shown.map((item) => item.itemId),
    (id, to) => void queue.move(id, to),
    playing + 1,
    !away && !shuffle && playing >= 0,
  );
  if (items.length === 0) return <EmptyState />;

  // En aleatorio el orden lo pone el sorteo: reordenar a mano no cambiaría lo que suena.
  const movable = (item: QueueItem) => !away && !shuffle && shown.indexOf(item) > playing;
  const at = (item: QueueItem) => items.findIndex((other) => other.itemId === item.itemId);
  const menu = (event: MouseEvent, item: QueueItem) => {
    const index = at(item);
    event.preventDefault();
    openMenu(event.clientX, event.clientY, [
      ...trackActions(item.track, t),
      ...(movable(item)
        ? [
            { label: t('menu.moveUp'), icon: ArrowUp, run: () => void queue.move(item.itemId, Math.max(playing + 1, index - 1)) },
            { label: t('menu.moveDown'), icon: ArrowDown, run: () => void queue.move(item.itemId, index + 1) },
          ]
        : []),
      ...(away && item.itemId === current ? [] : [{ label: t('menu.remove'), icon: Trash2, run: () => void queue.remove(item.itemId) }]),
    ]);
  };

  return (
    <div className={styles.queue}>
      <ul ref={list} className={styles.list} {...drag}>
        {shown.map((item, index) => (
          <li key={item.itemId} className={styles.item} data-played={index < playing || undefined}>
            <button
              type="button"
              className={styles.row}
              aria-current={item.itemId === current}
              onClick={() => void (away && item.itemId === current ? undefined : queue.jump(item.itemId))}
              onContextMenu={(event) => menu(event, item)}
            >
              <CoverImage src={item.track.coverUrl ?? undefined} tone={toneOf(item.track.id)} className={styles.cover} />
              <span className={styles.text}>
                <span>{item.track.title}</span>
                <span className={styles.muted}>{[item.track.artists.join(', '), by?.[item.itemId]].filter(Boolean).join(' · ')}</span>
              </span>
              <span className={styles.muted}>{item.track.durationMs ? formatTime(item.track.durationMs) : ''}</span>
            </button>
            {item.itemId !== current && (
              <IconButton icon={X} label={t('menu.remove')} onClick={() => void queue.remove(item.itemId)} />
            )}
          </li>
        ))}
      </ul>
      <Suggestions />
    </div>
  );
}
