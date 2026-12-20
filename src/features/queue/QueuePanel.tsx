import { ArrowDown, ArrowUp, Trash2 } from 'lucide-react';
import { useState, type MouseEvent } from 'react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { formatTime } from '../../hooks/format';
import { toneOf } from '../../hooks/tone';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { useMenu } from '../../stores/menu';
import { usePlayer } from '../../stores/player';
import type { QueueItem } from '../../types/generated/QueueItem';
import { trackActions } from '../player/trackActions';
import styles from './QueuePanel.module.css';

export function QueuePanel() {
  const t = useT();
  const items = usePlayer((s) => s.queue.items);
  const current = usePlayer((s) => s.queue.currentItemId);
  const openMenu = useMenu((s) => s.open);
  const [dragged, setDragged] = useState<string | null>(null);
  if (items.length === 0) return <EmptyState />;

  const menu = (event: MouseEvent, item: QueueItem, index: number) => {
    event.preventDefault();
    openMenu(event.clientX, event.clientY, [
      ...trackActions(item.track, t),
      { label: t('menu.moveUp'), icon: ArrowUp, run: () => void queue.move(item.itemId, Math.max(0, index - 1)) },
      { label: t('menu.moveDown'), icon: ArrowDown, run: () => void queue.move(item.itemId, index + 1) },
      { label: t('menu.remove'), icon: Trash2, run: () => void queue.remove(item.itemId) },
    ]);
  };

  return (
    <ul>
      {items.map((item, index) => (
        <li
          key={item.itemId}
          draggable
          onDragStart={() => setDragged(item.itemId)}
          onDragOver={(event) => event.preventDefault()}
          onDrop={() => {
            if (dragged && dragged !== item.itemId) void queue.move(dragged, index);
            setDragged(null);
          }}
        >
          <button
            type="button"
            className={styles.row}
            aria-current={item.itemId === current}
            onClick={() => void queue.jump(item.itemId)}
            onContextMenu={(event) => menu(event, item, index)}
          >
            <CoverImage src={item.track.coverUrl ?? undefined} tone={toneOf(item.track.id)} className={styles.cover} />
            <span className={styles.text}>
              <span>{item.track.title}</span>
              <span className={styles.muted}>{item.track.artists.join(', ')}</span>
            </span>
            <span className={styles.muted}>{item.track.durationMs ? formatTime(item.track.durationMs) : ''}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}
