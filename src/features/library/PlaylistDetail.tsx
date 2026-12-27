import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowDown, ArrowLeft, ArrowUp, Download, FolderOutput, Image, ImageOff, ListMinus, ListStart, Play, Trash2 } from 'lucide-react';
import { Button } from '../../components/ui/Button/Button';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { playlists } from '../../services/ipc/explore';
import { library } from '../../services/ipc/library';
import { queue } from '../../services/ipc/player';
import { useToasts } from '../../stores/toast';
import type { PlaylistSummary } from '../../types/generated/PlaylistSummary';
import type { Track } from '../../types/generated/Track';
import { downloadTracks } from '../downloads/startDownload';
import styles from '../view.module.css';
import { enqueue } from './playlistMenu';
import { NameForm } from './NameForm';
import { SongList } from './SongList';

export function PlaylistDetail({ list, onBack }: { list: PlaylistSummary; onBack: () => void }) {
  const t = useT();
  const report = useReport();
  const client = useQueryClient();
  const push = useToasts((s) => s.push);
  const tracks = useQuery({ queryKey: ['playlists', list.id], queryFn: () => playlists.tracks(list.id) });
  const songs = tracks.data ?? [];
  const title = list.favorites ? t('playlists.favorites') : list.name;

  const change = async (action: Promise<unknown>) => {
    await report(action);
    await client.invalidateQueries({ queryKey: ['playlists'] });
  };
  const exportList = async () => {
    const target = await library.pickFolder();
    if (target && (await report(playlists.export(list.id, title, target)))) push('info', 'toast.exported');
  };
  const chooseCover = async () => {
    const path = await library.pickImage();
    if (path) await change(playlists.setCover(list.id, path));
  };
  const extra = (track: Track, index: number) => [
    ...(index > 0
      ? [{ label: t('menu.moveUp'), icon: ArrowUp, run: () => void change(playlists.move(list.id, index, index - 1)) }]
      : []),
    ...(index < songs.length - 1
      ? [{ label: t('menu.moveDown'), icon: ArrowDown, run: () => void change(playlists.move(list.id, index, index + 1)) }]
      : []),
    { label: t('menu.removeFromPlaylist'), icon: ListMinus, run: () => void change(playlists.drop(list.id, track.id)) },
  ];

  return (
    <>
      <div className={styles.row}>
        <Button onClick={onBack}>
          <ArrowLeft size={16} aria-hidden />
          {t('explore.back')}
        </Button>
        <h2>{title}</h2>
        <Button disabled={!songs.length} onClick={() => void queue.replace(songs, 0)}>
          <Play size={16} aria-hidden />
          {t('explore.playAll')}
        </Button>
        <Button disabled={!songs.length} onClick={() => void enqueue(songs)}>
          <ListStart size={16} aria-hidden />
          {t('menu.addToQueue')}
        </Button>
        <Button disabled={!songs.some((song) => song.ref.kind === 'stream')} onClick={() => downloadTracks(songs)}>
          <Download size={16} aria-hidden />
          {t('menu.download')}
        </Button>
        <Button disabled={!songs.length} onClick={() => void exportList()}>
          <FolderOutput size={16} aria-hidden />
          {t('playlists.export')}
        </Button>
        {!list.favorites && (
          <>
            <Button onClick={() => void chooseCover()}>
              <Image size={16} aria-hidden />
              {t('playlists.cover')}
            </Button>
            <Button onClick={() => void change(playlists.setCover(list.id, null))}>
              <ImageOff size={16} aria-hidden />
              {t('playlists.noCover')}
            </Button>
            <Button onClick={() => void change(playlists.remove(list.id)).then(onBack)}>
              <Trash2 size={16} aria-hidden />
              {t('playlists.delete')}
            </Button>
          </>
        )}
      </div>
      {!list.favorites && (
        <NameForm
          key={list.id}
          label={t('playlists.rename')}
          initial={list.name}
          onSave={(name) => void change(playlists.rename(list.id, name))}
        />
      )}
      <SongList tracks={songs} extra={extra} />
    </>
  );
}
