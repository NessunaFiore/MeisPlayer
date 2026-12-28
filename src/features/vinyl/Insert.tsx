import { useState, type CSSProperties } from 'react';
import { Tabs } from '../../components/ui/Tabs/Tabs';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { playOrder } from '../queue/playOrder';
import { usePlayer } from '../../stores/player';
import { luminance } from '../../styles/palette';
import type { Track } from '../../types/generated/Track';
import { LyricsPanel } from '../lyrics/LyricsPanel';
import { PlaylistRows } from './PlaylistRows';
import styles from './insert.module.css';
import { TrackList, type Row } from './TrackList';
import { useCoverColor } from '../../hooks/useCoverColor';

type Tab = 'queue' | 'album' | 'library' | 'lists' | 'lyrics';

const albumKey = (track: Track) => `${track.album ?? ''}|${track.artists[0] ?? ''}`.toLowerCase();

function toRows(songs: Track[]): Row[] {
  return songs.map((track, index) => ({
    key: track.id,
    title: track.title,
    artist: track.artists.join(', '),
    play: () => void queue.replace(songs, index),
  }));
}

/** La hoja que viene dentro de la funda: lista numerada con el color de la portada. */
type Props = { songs: Track[]; front: Track | undefined; current: Track | undefined; closing: boolean; onClosed: () => void };

export function Insert({ songs, front, current, closing, onClosed }: Props) {
  const t = useT();
  const [tab, setTab] = useState<Tab>('queue');
  const snapshot = usePlayer((s) => s.queue);
  const queued = snapshot.currentItemId;
  const color = useCoverColor(front?.coverUrl ?? null);
  const album = front?.album ? songs.filter((s) => albumKey(s) === albumKey(front)) : [];
  const shown = tab === 'album' ? album : songs;
  const rows: Row[] =
    tab === 'queue'
      ? playOrder(snapshot).map((item) => ({
          key: item.itemId,
          title: item.track.title,
          artist: item.track.artists.join(', '),
          play: () => void queue.jump(item.itemId),
        }))
      : toRows(shown);
  const at = tab === 'queue' ? rows.findIndex((row) => row.key === queued) : shown.findIndex((s) => s.id === current?.id);
  const tint = color ? ({ '--insert-bg': color, '--insert-fg': luminance(color) > 0.4 ? 'var(--color-record)' : 'var(--color-record-text)' } as CSSProperties) : undefined;
  return (
    <section
      className={closing ? `${styles.insert} ${styles.closing}` : styles.insert}
      style={tint}
      aria-label={t('player.queue')}
      onAnimationEnd={(e) => closing && e.target === e.currentTarget && onClosed()}
    >
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { id: 'queue', label: t('player.queue') },
          { id: 'album', label: t('vinyl.album') },
          { id: 'library', label: t('nav.library') },
          { id: 'lists', label: t('library.playlists') },
          { id: 'lyrics', label: t('player.lyrics') },
        ]}
      />
      {tab === 'lyrics' && <LyricsPanel plain />}
      {tab === 'lists' && <PlaylistRows />}
      {tab !== 'lyrics' && tab !== 'lists' && <TrackList key={tab} rows={rows} current={at} />}
      {front && <footer className={styles.credits}>{[front.album, front.artists.join(', ')].filter(Boolean).join(' — ')}</footer>}
    </section>
  );
}
