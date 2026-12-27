import { ArrowLeft, Play } from 'lucide-react';
import { useMemo } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Card } from '../../components/ui/Card/Card';
import { CardGrid } from '../../components/ui/CardGrid/CardGrid';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { toneOf } from '../../hooks/tone';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { useUi } from '../../stores/ui';
import type { Track } from '../../types/generated/Track';
import own from '../explore/explore.module.css';
import styles from '../view.module.css';
import { albumsOf, artistsOf } from './groups';
import { SongList } from './SongList';
import { useArtistPhotos } from './useArtistPhotos';

export function GroupsTab({ kind, songs }: { kind: 'albums' | 'artists'; songs: Track[] }) {
  const t = useT();
  const { group, showLibrary } = useUi();
  const groups = useMemo(() => (kind === 'albums' ? albumsOf(songs) : artistsOf(songs)), [kind, songs]);
  const photos = useArtistPhotos(songs.length, kind === 'artists');
  const current = groups.find((g) => g.key === group);
  if (current) {
    return (
      <>
        <div className={styles.row}>
          <Button onClick={() => showLibrary(kind)}>
            <ArrowLeft size={16} aria-hidden />
            {t('explore.back')}
          </Button>
          <h2>{current.title}</h2>
          <Button onClick={() => void queue.replace(current.tracks, 0)}>
            <Play size={16} aria-hidden />
            {t('explore.playAll')}
          </Button>
        </div>
        <SongList tracks={current.tracks} />
      </>
    );
  }
  if (!groups.length) return <EmptyState />;
  return (
    <div className={own.scroll}>
      <CardGrid>
        {groups.map((g) => (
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
    </div>
  );
}
