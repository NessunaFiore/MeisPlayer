import { X } from 'lucide-react';
import { useState } from 'react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { toneOf } from '../../hooks/tone';
import { useT } from '../../i18n';
import type { Request } from '../../types/generated/Request';
import type { RoomState } from '../../types/generated/RoomState';
import styles from './party.module.css';

/** La cola de la sala: se arrastra para ordenar, y cada fila dice quién la puso. */
export function OnlineQueue({ room, ask }: { room: RoomState; ask: (request: Request) => void }) {
  const t = useT();
  const [dragged, setDragged] = useState<string | null>(null);
  const drop = (target: string) => {
    if (dragged && dragged !== target) {
      const ids = room.queue.map((item) => item.id);
      const down = ids.indexOf(dragged) < ids.indexOf(target);
      const before = down ? ids[ids.indexOf(target) + 1] : target;
      ask({ t: 'move', id: dragged, before: before ?? null });
    }
    setDragged(null);
  };
  return (
    <ul>
      {room.queue.map((item) => {
        const who = item.by.name || t('party.nameless');
        return (
          <li
            key={item.id}
            className={styles.song}
            draggable
            onDragStart={() => setDragged(item.id)}
            onDragOver={(event) => event.preventDefault()}
            onDrop={() => drop(item.id)}
          >
            <button type="button" className={styles.row} aria-current={item.id === room.current} onClick={() => ask({ t: 'jump', id: item.id })}>
              <CoverImage src={item.track.coverUrl ?? undefined} tone={toneOf(item.track.title)} className={styles.cover} />
              <span className={styles.text}>
                <span>{item.track.title}</span>
                <span className={styles.muted}>{item.track.artists.join(', ')}</span>
              </span>
            </button>
            <span className={styles.by} title={t('online.addedBy', { name: who })}>
              <CoverImage src={item.by.photo ?? undefined} tone={toneOf(item.by.id)} round className={styles.face} />
              <span className={styles.muted}>{who}</span>
            </span>
            <IconButton icon={X} label={t('menu.remove')} onClick={() => ask({ t: 'remove', id: item.id })} />
          </li>
        );
      })}
    </ul>
  );
}
