import { useEffect, useMemo, useRef, useState } from 'react';
import { Card } from '../../components/ui/Card/Card';
import { CardGrid } from '../../components/ui/CardGrid/CardGrid';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { toneOf } from '../../hooks/tone';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { useUi } from '../../stores/ui';
import type { Track } from '../../types/generated/Track';
import { ArtistHero } from '../explore/ArtistHero';
import own from '../explore/explore.module.css';
import { albumsOf, artistsOf } from './groups';
import { SongList } from './SongList';
import { useArtistPhotos } from './useArtistPhotos';

const PAGE_SIZE = 60;

export function GroupsTab({ kind, songs }: { kind: 'albums' | 'artists'; songs: Track[] }) {
  const t = useT();
  const { group, showLibrary } = useUi();
  const groups = useMemo(() => (kind === 'albums' ? albumsOf(songs) : artistsOf(songs)), [kind, songs]);
  const photos = useArtistPhotos(songs.length, kind === 'artists');
  const [limit, setLimit] = useState(PAGE_SIZE);
  const sentinel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setLimit(PAGE_SIZE);
  }, [kind, groups.length]);

  useEffect(() => {
    const node = sentinel.current;
    if (!node || limit >= groups.length) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setLimit((prev) => Math.min(groups.length, prev + PAGE_SIZE));
        }
      },
      { rootMargin: '400px' },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [limit, groups.length]);

  const current = groups.find((g) => g.key === group);
  if (current) {
    const photo = (kind === 'artists' ? photos[current.title] : undefined) ?? current.coverUrl ?? undefined;
    return (
      <SongList
        tracks={current.tracks}
        header={
          <ArtistHero
            name={current.title}
            photo={photo}
            round={kind === 'artists'}
            onBack={() => showLibrary(kind)}
            loading={false}
            onPlay={current.tracks.length ? () => void queue.replace(current.tracks, 0) : undefined}
          />
        }
      />
    );
  }
  if (!groups.length) return <EmptyState />;
  const visible = groups.slice(0, limit);
  return (
    <div className={own.scroll}>
      <CardGrid>
        {visible.map((g) => (
          <Card
            key={g.key}
            title={g.title}
            subtitle={kind === 'albums' ? g.subtitle : t('playlists.count', { count: String(g.tracks.length) })}
            tone={toneOf(g.key)}
            round={kind === 'artists'}
            src={(kind === 'artists' ? photos[g.title] : undefined) ?? g.coverUrl ?? undefined}
            onClick={() => showLibrary(kind, g.key)}
            onPlay={() => void queue.replace(g.tracks, 0)}
          />
        ))}
      </CardGrid>
      {limit < groups.length && <div ref={sentinel} aria-hidden style={{ height: 1 }} />}
    </div>
  );
}
