import { ListStart } from 'lucide-react';
import { Button } from '../../components/ui/Button/Button';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import type { Track } from '../../types/generated/Track';
import { ArtistHero } from '../explore/ArtistHero';
import styles from '../view.module.css';
import { enqueue } from './playlistMenu';
import { SongList } from './SongList';

/** Detalle de la lista dinámica «Sin conexión» generada desde la caché local de audio. */
export function OfflinePlaylistDetail({ tracks, onBack }: { tracks: Track[]; onBack: () => void }) {
  const t = useT();
  const header = (
    <>
      <ArtistHero
        name={t('playlists.offline')}
        photo={tracks[0]?.coverUrl ?? undefined}
        round={false}
        onBack={onBack}
        loading={false}
        onPlay={tracks.length ? () => void queue.replace(tracks, 0) : undefined}
      />
      <div className={styles.row}>
        <Button disabled={!tracks.length} onClick={() => void enqueue(tracks)}>
          <ListStart size={16} aria-hidden />
          {t('menu.addToQueue')}
        </Button>
        <span className={styles.muted}>{t('playlists.offlineHint')}</span>
      </div>
    </>
  );
  return tracks.length > 0 ? (
    <SongList tracks={tracks} header={header} />
  ) : (
    <>
      {header}
      <p className={styles.muted}>{t('playlists.offlineEmpty')}</p>
    </>
  );
}
