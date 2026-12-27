import { Pause, Play, SkipBack, SkipForward } from 'lucide-react';
import { Button } from '../../components/ui/Button/Button';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { Slider } from '../../components/ui/Slider/Slider';
import { formatTime } from '../../hooks/format';
import { toneOf } from '../../hooks/tone';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { online } from '../../services/ipc/online';
import { usePlayer } from '../../stores/player';
import { useToasts } from '../../stores/toast';
import type { OnlineStatus } from '../../types/generated/OnlineStatus';
import type { Request } from '../../types/generated/Request';
import type { RoomItem } from '../../types/generated/RoomItem';
import type { RoomState } from '../../types/generated/RoomState';
import { QrCode } from '../link/QrCode';
import { usePosition } from '../link/usePosition';
import { OnlineQueue } from './OnlineQueue';
import styles from './party.module.css';

type Ask = (request: Request) => void;

/** La sala: a un lado el código y la gente, al otro lo que suena y la cola. */
export function OnlineRoom({ status }: { status: OnlineStatus }) {
  const t = useT();
  const report = useReport();
  const push = useToasts((s) => s.push);
  const ask: Ask = (request) => void report(online.ask(request));
  const { room, code } = status;
  const shown = code ? `${code.slice(0, 4)}-${code.slice(4)}` : '';
  const copy = () => void navigator.clipboard.writeText(shown).then(() => push('info', 'online.copied'));
  const current = room?.queue.find((item) => item.id === room.current);
  return (
    <div className={styles.columns} data-online>
      <div className={styles.side}>
        {status.qr && <QrCode rows={status.qr} label={t('online.code')} />}
        <button type="button" className={styles.code} title={t('online.copy')} onClick={copy}>{shown}</button>
        <span className={styles.muted}>{t('online.invite')}</span>
        {!status.connected && <span role="status">{t('online.reconnecting')}</span>}
        {room && <People status={status} room={room} ask={ask} />}
        <Button onClick={() => void report(online.leave())}>{t('online.leave')}</Button>
        {status.host && <Button onClick={() => ask({ t: 'close' })}>{t('online.close')}</Button>}
      </div>
      <div className={styles.queue} data-online={Boolean(current)}>
        {room && current ? <Now key={current.id} room={room} item={current} ask={ask} /> : <span className={styles.muted}>{t('online.empty')}</span>}
        {room && <OnlineQueue room={room} ask={ask} />}
      </div>
    </div>
  );
}

function People({ status, room, ask }: { status: OnlineStatus; room: RoomState; ask: Ask }) {
  const t = useT();
  const one = room.mode === 'one';
  return (
    <div className={styles.side}>
      <strong>{t(one ? 'online.modeOne' : 'online.modeAll')}</strong>
      {status.host && (
        <Button onClick={() => ask({ t: 'mode', mode: one ? 'all' : 'one', player: null })}>{t(one ? 'online.useAll' : 'online.useOne')}</Button>
      )}
      <ul aria-label={t('online.people')}>
        {room.members.map((member) => {
          const name = member.name || t('party.nameless');
          const sounds = one && room.player === member.id;
          return (
            <li key={member.id} className={styles.person}>
              <CoverImage key={member.photo} src={member.photo ?? undefined} tone={toneOf(member.id)} round className={styles.face} />
              <span>{member.id === status.me ? t('online.you', { name }) : name}</span>
              {sounds && <span className={styles.muted}>{t('online.sounds')}</span>}
              {one && status.host && !sounds && <Button onClick={() => ask({ t: 'mode', mode: 'one', player: member.id })}>{t('online.playThere')}</Button>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Now({ room, item, ask }: { room: RoomState; item: RoomItem; ask: Ask }) {
  const t = useT();
  // Algunas canciones de YouTube llegan sin duración: la da el audio de aquí.
  const heard = usePlayer((s) => s.player.durationMs);
  const length = item.track.durationMs ?? heard ?? 0;
  const position = Math.min(usePosition(room), length || Infinity);
  return (
    <>
      <div className={styles.now}>
        <CoverImage src={item.track.coverUrl ?? undefined} tone={toneOf(item.track.title)} className={styles.cover} />
        <span className={styles.text}>
          <strong>{item.track.title}</strong>
          <span className={styles.muted}>{item.track.artists.join(', ')}</span>
        </span>
        <IconButton icon={SkipBack} label={t('player.previous')} onClick={() => ask({ t: 'previous', from: item.id })} />
        <IconButton
          icon={room.playing ? Pause : Play}
          label={t(room.playing ? 'player.pause' : 'player.play')}
          filled
          onClick={() => ask(room.playing ? { t: 'pause', positionMs: null } : { t: 'play' })}
        />
        <IconButton icon={SkipForward} label={t('player.next')} onClick={() => ask({ t: 'next', from: item.id })} />
      </div>
      <div className={styles.line}>
        <span>{formatTime(position)}</span>
        <Slider min={0} max={length || 1} step={1000} value={position} label={t('player.seek')} formatValue={formatTime} onChange={(positionMs) => ask({ t: 'seek', positionMs })} />
        <span>{formatTime(length)}</span>
      </div>
    </>
  );
}
