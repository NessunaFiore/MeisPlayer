import { useMemo, useState } from 'react';
import { Tabs } from '../../components/ui/Tabs/Tabs';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import type { Track } from '../../types/generated/Track';
import { albumsOf, filterTracks } from '../library/groups';
import { enqueue } from '../library/playlistMenu';
import styles from './insert.module.css';
import { PlaylistRows } from './PlaylistRows';
import type { Row } from './SheetRow';
import { TrackList } from './TrackList';

type Kind = 'songs' | 'albums' | 'playlists';

/** La biblioteca en la hoja: pulsar reproduce y el + lo deja para después de lo que suena. */
export function LibraryRows({ songs, current }: { songs: Track[]; current: Track | undefined }) {
  const t = useT();
  const [kind, setKind] = useState<Kind>('songs');
  const [search, setSearch] = useState('');
  const found = useMemo(() => filterTracks(songs, search), [songs, search]);
  const rows: Row[] =
    kind === 'albums'
      ? albumsOf(found).map((album) => ({
          key: album.key,
          title: album.title,
          artist: album.subtitle,
          cover: album.coverUrl,
          play: () => void queue.replace(album.tracks, 0),
          add: () => void enqueue(album.tracks),
        }))
      : found.map((track, index) => ({
          key: track.id,
          title: track.title,
          artist: track.artists.join(', '),
          cover: track.coverUrl,
          play: () => void queue.replace(found, index),
          add: () => void enqueue([track]),
        }));
  return (
    <>
      <input className={styles.search} type="search" value={search} placeholder={t('library.search')} aria-label={t('library.search')} onChange={(e) => setSearch(e.target.value)} />
      <Tabs value={kind} onChange={setKind} tabs={(['songs', 'albums', 'playlists'] as const).map((id) => ({ id, label: t(`library.${id}`) }))} />
      {kind === 'playlists' ? (
        <PlaylistRows search={search} />
      ) : (
        <TrackList key={kind} rows={rows} current={kind === 'songs' ? found.findIndex((s) => s.id === current?.id) : -1} />
      )}
    </>
  );
}
