import { useMemo, useState } from 'react';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import type { Track } from '../../types/generated/Track';
import { filterTracks } from '../library/groups';
import { enqueue } from '../library/playlistMenu';
import styles from './back.module.css';
import type { Disc } from './discs';
import { Rows } from './Rows';
import { SongLine } from './SongLine';

const KINDS = ['songs', 'albums', 'playlists'] as const;
const plain = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

type Props = { songs: Track[]; albums: Disc[]; lists: Disc[]; disc: Disc; current: Track | undefined; onPut: (disc: Disc) => void };

/** La biblioteca para elegir otra canción, otro álbum u otra lista. */
export function ShelfSongs({ songs, albums, lists, disc, current, onPut }: Props) {
  const t = useT();
  const [kind, setKind] = useState<(typeof KINDS)[number]>('songs');
  const [search, setSearch] = useState('');
  const found = useMemo(() => filterTracks(songs, search), [songs, search]);
  const discs = useMemo(() => {
    const wanted = plain(search.trim());
    return (kind === 'playlists' ? lists : albums).filter((d) => plain(`${d.title} ${d.mixed ? '' : d.artist}`).includes(wanted));
  }, [kind, lists, albums, search]);
  const count = kind === 'songs' ? found.length : discs.length;

  const song = (index: number) => {
    const track = found[index];
    return track && (
      <SongLine
        number={index + 1}
        title={track.title}
        durationMs={track.durationMs}
        current={track.id === current?.id}
        onPlay={() => void queue.replace(found, index)}
        act={{ sign: '+', label: t('menu.addToQueue'), run: () => void enqueue([track]) }}
      />
    );
  };
  const sleeve = (index: number) => {
    const item = discs[index];
    return item && (
      <button type="button" className={styles.sleeve} aria-current={item.key === disc.key} onClick={() => onPut(item)}>
        {item.cover ? <img src={item.cover} alt="" /> : <i />}
        <span>
          <b>{item.title}</b>
          <small>{item.mixed ? t('playlists.count', { count: String(item.tracks.length) }) : item.artist}</small>
        </span>
      </button>
    );
  };
  return (
    <>
      <div className={styles.kinds}>
        {KINDS.map((id) => <button key={id} type="button" aria-pressed={id === kind} onClick={() => setKind(id)}>{t(`library.${id}`)}</button>)}
      </div>
      <input className={styles.search} type="search" value={search} placeholder={t('library.search')} aria-label={t('library.search')} onChange={(e) => setSearch(e.target.value)} />
      {count === 0 ? (
        <p className={styles.heading}>{t(search ? 'cd.noMatch' : 'state.emptyTitle')}</p>
      ) : (
        <Rows key={kind} count={count} size={kind === 'songs' ? 25 : 44} current={kind === 'songs' && !search ? found.findIndex((s) => s.id === current?.id) : -1} row={kind === 'songs' ? song : sleeve} />
      )}
    </>
  );
}
