import { ArrowLeft, ListStart, Play } from 'lucide-react';
import { Button } from '../../components/ui/Button/Button';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import type { Track } from '../../types/generated/Track';
import styles from '../view.module.css';
import { enqueue } from './playlistMenu';
import { SongList } from './SongList';

/** Detalle de la lista dinámica «Sin conexión» generada desde la caché local de audio. */
export function OfflinePlaylistDetail({ tracks, onBack }: { tracks: Track[]; onBack: () => void }) {
  const t = useT();
  return (
    <>
      <div className={styles.row}>
        <Button onClick={onBack}>
          <ArrowLeft size={16} aria-hidden />
          {t('explore.back')}
        </Button>
        <h2>{t('playlists.offline')}</h2>
        <Button disabled={!tracks.length} onClick={() => void queue.replace(tracks, 0)}>
          <Play size={16} aria-hidden />
          {t('explore.playAll')}
        </Button>
        <Button disabled={!tracks.length} onClick={() => void enqueue(tracks)}>
          <ListStart size={16} aria-hidden />
          {t('menu.addToQueue')}
        </Button>
      </div>
      <p className={styles.muted}>{t('playlists.offlineHint')}</p>
      {tracks.length > 0 ? <SongList tracks={tracks} /> : <p className={styles.muted}>{t('playlists.offlineEmpty')}</p>}
    </>
  );
}
