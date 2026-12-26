import { Pause, Play, SkipBack, SkipForward, Volume2 } from 'lucide-react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { Slider } from '../../components/ui/Slider/Slider';
import { useReport } from '../../hooks/useReport';
import { toneOf } from '../../hooks/tone';
import { useT } from '../../i18n';
import { link } from '../../services/ipc/link';
import type { Action } from '../../types/generated/Action';
import type { LinkDevice } from '../../types/generated/LinkDevice';
import type { Playback } from '../../types/generated/Playback';
import styles from './link.module.css';
import { usePosition } from './usePosition';

const clock = (ms: number) => `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, '0')}`;

/** Lo que hay puesto en el teléfono, con sus controles. */
export function RemoteCard({ device }: { device: LinkDevice }) {
  const t = useT();
  const report = useReport();
  const send = (action: Action, value?: number) => void report(link.command(device.id, action, value));
  const { playback } = device;
  return (
    <section className={styles.card} aria-label={device.name}>
      <span className={styles.muted}>{t('link.playingOn', { name: device.name })}</span>
      {playback?.track && <Now playback={playback} send={send} />}
      {device.upcoming.length > 0 && (
        <details>
          <summary>{t('link.upcoming', { count: String(device.upcoming.length) })}</summary>
          <ol className={styles.queue}>
            {device.upcoming.map((track, index) => (
              <li key={`${index}-${track.title}`}>
                <button type="button" onClick={() => send('jump', index)}>
                  {track.title}
                  <span className={styles.muted}>{track.artists.join(', ')}</span>
                </button>
              </li>
            ))}
          </ol>
        </details>
      )}
    </section>
  );
}

function Now({ playback, send }: { playback: Playback; send: (action: Action, value?: number) => void }) {
  const t = useT();
  const position = usePosition(playback);
  const { track } = playback;
  if (!track) return null;
  const active = playback.playing || playback.loading;
  return (
    <>
      <div className={styles.now}>
        <span className={styles.cover}>
          <CoverImage key={track.coverUrl} src={track.coverUrl ?? undefined} tone={toneOf(track.title)} />
        </span>
        <span className={styles.text}>
          <span className={styles.title}>{track.title}</span>
          <span className={styles.muted}>{track.artists.join(', ')}</span>
        </span>
        <IconButton icon={SkipBack} label={t('player.previous')} onClick={() => send('previous')} />
        <IconButton icon={active ? Pause : Play} label={t(active ? 'player.pause' : 'player.play')} filled onClick={() => send(active ? 'pause' : 'play')} />
        <IconButton icon={SkipForward} label={t('player.next')} onClick={() => send('next')} />
      </div>
      <div className={styles.line}>
        <span>{clock(position)}</span>
        <Slider min={0} max={playback.durationMs ?? 1} step={1000} value={position} label={t('player.seek')} formatValue={clock} onChange={(ms) => send('seek', ms)} />
        <span>{clock(playback.durationMs ?? 0)}</span>
      </div>
      <div className={styles.line}>
        <Volume2 size={16} aria-hidden />
        <Slider min={0} max={1} step={0.05} value={playback.volume} label={t('player.volume')} onChange={(value) => send('volume', value)} />
        <span>{Math.round(playback.volume * 100)}</span>
      </div>
    </>
  );
}
