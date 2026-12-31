import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowDown, ArrowUp, Download, FolderOutput, Image, ImageOff, ListMinus, ListStart, Trash2 } from 'lucide-react';
import { useState } from 'react';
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
import { ArtistHero } from '../explore/ArtistHero';
import styles from '../view.module.css';
import { enqueue } from './playlistMenu';
import { NameForm } from './NameForm';
import { SongList } from './SongList';

export function PlaylistDetail({ list, onBack }: { list: PlaylistSummary; onBack: () => void }) {
  const t = useT();
  const report = useReport();
  const client = useQueryClient();
  const push = useToasts((s) => s.push);
  const [confirmDelete, setConfirmDelete] = useState(false);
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

  const header = (
    <>
      <ArtistHero
        name={title}
        photo={list.coverUrl ?? songs[0]?.coverUrl ?? undefined}
        round={false}
        onBack={onBack}
        loading={tracks.isPending}
        onPlay={songs.length ? () => void queue.replace(songs, 0) : undefined}
      />
      <div className={styles.row}>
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
            {!confirmDelete && (
              <Button onClick={() => setConfirmDelete(true)}>
                <Trash2 size={16} aria-hidden />
                {t('playlists.delete')}
              </Button>
            )}
          </>
        )}
      </div>
      {confirmDelete && !list.favorites && (
        <div className={styles.row} role="alert">
          <span>{t('playlists.deleteConfirm', { name: title })}</span>
          <Button variant="primary" onClick={() => void change(playlists.remove(list.id)).then(onBack)}>
            {t('playlists.delete')}
          </Button>
          <Button onClick={() => setConfirmDelete(false)}>{t('common.cancel')}</Button>
        </div>
      )}
      {!list.favorites && (
        <NameForm
          key={list.id}
          label={t('playlists.rename')}
          initial={list.name}
          onSave={(name) => void change(playlists.rename(list.id, name))}
        />
      )}
    </>
  );

  return <SongList tracks={songs} extra={extra} header={header} />;
}
