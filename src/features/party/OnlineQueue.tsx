import { Trash2, X } from 'lucide-react';
import type { MouseEvent } from 'react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { toneOf } from '../../hooks/tone';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { online } from '../../services/ipc/online';
import { useMenu } from '../../stores/menu';
import { usePlayer } from '../../stores/player';
import type { Request } from '../../types/generated/Request';
import type { RoomItem } from '../../types/generated/RoomItem';
import type { RoomState } from '../../types/generated/RoomState';
import { trackActions } from '../player/trackActions';
import list from '../queue/QueuePanel.module.css';
import { useDragOrder } from '../queue/useDragOrder';
import styles from './party.module.css';

/** La cola de la sala, desde la que suena: se arrastra para ordenar y cada fila dice quién la puso. */
export function OnlineQueue({ room }: { room: RoomState }) {
  const t = useT();
  const report = useReport();
  const openMenu = useMenu((s) => s.open);
  const here = usePlayer((s) => s.queue.items);
  const ask = (request: Request) => void report(online.ask(request));
  const items = room.queue.slice(Math.max(0, room.queue.findIndex((item) => item.id === room.current)));
  const drag = useDragOrder(
    items.map((item) => item.id),
    (id, to) => ask({ t: 'move', id, before: items.filter((item) => item.id !== id)[to]?.id ?? null }),
    room.current !== null,
  );
  const menu = (event: MouseEvent, { id, track }: RoomItem) => {
    event.preventDefault();
    // La misma canción tal como la encontró esta app.
    const found = here.find(({ track: mine }) =>
      track.videoId && mine.ref.kind === 'stream' ? mine.ref.videoId === track.videoId : mine.title === track.title,
    );
    openMenu(event.clientX, event.clientY, [
      ...(found ? trackActions(found.track, t) : []),
      { label: t('menu.remove'), icon: Trash2, run: () => ask({ t: 'remove', id }) },
    ]);
  };
  if (!items.length) return <span className={styles.muted}>{t('online.empty')}</span>;
  return (
    <ul className={list.list} {...drag}>
      {items.map((item) => {
        const who = item.by.name || t('party.nameless');
        return (
          <li key={item.id} className={styles.song} onContextMenu={(event) => menu(event, item)}>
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
