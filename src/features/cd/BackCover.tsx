import { useState, type CSSProperties, type MouseEvent, type Ref } from 'react';
import { useT } from '../../i18n';
import type { DiscTone } from '../../styles/disc';
import type { Track } from '../../types/generated/Track';
import { enqueue } from '../library/playlistMenu';
import { LyricsPanel } from '../lyrics/LyricsPanel';
import styles from './back.module.css';
import { clockOf } from './clock';
import type { Disc } from './discs';
import { QueueSongs } from './QueueSongs';
import { Rows } from './Rows';
import { ShelfSongs } from './ShelfSongs';
import { SongLine } from './SongLine';

const TABS = [['disc', 'cd.disc'], ['queue', 'player.queue'], ['library', 'nav.library'], ['lyrics', 'player.lyrics']] as const;

type Props = {
  ref: Ref<HTMLDivElement>;
  /** El disco impreso en esta cara. */
  disc: Disc;
  tone: DiscTone;
  songs: Track[];
  albums: Disc[];
  lists: Disc[];
  current: Track | undefined;
  onPut: (disc: Disc, index?: number) => void;
  onTurn: () => void;
  /** Visible sin 3D; con 3D la muestra el giro de la caja. */
  shown: boolean;
};

/** La contraportada: los textos, sobre la portada difuminada que dibuja la caja. Pulsar una zona libre la gira. */
export function BackCover({ ref, disc, tone, songs, albums, lists, current, onPut, onTurn, shown }: Props) {
  const t = useT();
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('disc');
  const colors = Object.fromEntries(Object.entries(tone).map(([name, value]) => [`--${name}`, value])) as CSSProperties;
  const turn = (event: MouseEvent) => {
    if (!(event.target as Element).closest('button, input, [data-keep]')) onTurn();
  };
  const spine = <>{disc.title}<span>{disc.artist}</span></>;
  const total = disc.tracks.reduce((sum, track) => sum + (track.durationMs ?? 0), 0);
  return (
    <div ref={ref} className={styles.back} style={shown ? { ...colors, visibility: 'visible', background: tone.bg } : colors} onClick={turn}>
      <div className={styles.spine}>{spine}</div>
      <div className={styles.sheet}>
        <nav className={styles.tabs} data-keep>
          {TABS.map(([id, label]) => <button key={id} type="button" aria-pressed={id === tab} onClick={() => setTab(id)}>{t(label)}</button>)}
        </nav>
        <div className={styles.body}>
          {tab === 'disc' && (
            <Rows
              key={disc.key}
              count={disc.tracks.length}
              size={25}
              current={disc.tracks.findIndex((s) => s.id === current?.id)}
              row={(index) => {
                const track = disc.tracks[index];
                return track && (
                  <SongLine
                    number={index + 1}
                    title={track.title}
                    durationMs={track.durationMs}
                    current={track.id === current?.id}
                    onPlay={() => onPut(disc, index)}
                    act={{ sign: '+', label: t('menu.addToQueue'), run: () => void enqueue([track]) }}
                  />
                );
              }}
            />
          )}
          {tab === 'queue' && <QueueSongs />}
          {tab === 'library' && <ShelfSongs songs={songs} albums={albums} lists={lists} disc={disc} current={current} onPut={onPut} />}
          {tab === 'lyrics' && <LyricsPanel plain />}
        </div>
        <footer className={styles.foot}>
          <span>
            <b>{disc.title}</b>
            {[disc.artist, t('playlists.count', { count: String(disc.tracks.length) }), total ? clockOf(total) : ''].filter(Boolean).join(', ')}
          </span>
          <i className={styles.barcode} />
        </footer>
      </div>
      <div className={styles.spine}>{spine}</div>
    </div>
  );
}
