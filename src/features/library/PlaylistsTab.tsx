import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Card } from '../../components/ui/Card/Card';
import { GridSkeleton, Waiting } from '../../components/ui/Skeleton/Skeleton';
import { CardGrid } from '../../components/ui/CardGrid/CardGrid';
import { useReport } from '../../hooks/useReport';
import { toneOf } from '../../hooks/tone';
import { useT } from '../../i18n';
import { playlists } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import { useSession } from '../../services/queries/session';
import { useUi } from '../../stores/ui';
import own from '../explore/explore.module.css';
import { CollectionView } from '../explore/CollectionView';
import styles from '../view.module.css';
import { NameForm } from './NameForm';
import { OfflinePlaylistDetail } from './OfflinePlaylistDetail';
import { PlaylistDetail } from './PlaylistDetail';
import { collectionMenu, playCollection, playSaved, savedMenu } from './playlistMenu';
import { SpotifyPlaylists } from './SpotifyPlaylists';

/** Listas guardadas y, con sesión, las de la cuenta para abrirlas e importarlas. */
export function PlaylistsTab() {
  const t = useT();
  const report = useReport();
  const client = useQueryClient();
  const { group, showLibrary } = useUi();
  const connected = useSession().data?.connected ?? false;
  const saved = useQuery({ queryKey: ['playlists'], queryFn: playlists.list });
  const offline = useQuery({ queryKey: ['playlists', 'offline'], queryFn: playlists.offlineTracks });
  const account = useQuery({
    queryKey: ['accountPlaylists'],
    queryFn: playlists.account,
    enabled: connected,
    retry: 1,
  });
  const offlineTracks = offline.data ?? [];
  if (group === 'offline') return <OfflinePlaylistDetail tracks={offlineTracks} onBack={() => showLibrary('playlists')} />;
  if (group?.startsWith('account:')) {
    const remoteId = group.slice('account:'.length);
    const remote = account.data?.find((c) => c.id === remoteId);
    if (remote) return <CollectionView key={remote.id} collection={remote} onBack={() => showLibrary('playlists')} />;
  }
  const current = saved.data?.find((list) => String(list.id) === group);
  if (current) return <PlaylistDetail list={current} onBack={() => showLibrary('playlists')} />;

  const create = async (name: string) => {
    await report(playlists.create(name));
    await client.invalidateQueries({ queryKey: ['playlists'] });
  };

  return (
    <div className={own.scroll}>
      <NameForm label={t('playlists.create')} onSave={(name) => void create(name)} />
      <section>
        <h2 className={own.heading}>{t('playlists.saved')}</h2>
        {saved.isPending && <Waiting><GridSkeleton count={4} /></Waiting>}
        <CardGrid>
          {offlineTracks.length > 0 && (
            <Card
              key="offline"
              title={t('playlists.offline')}
              subtitle={t('playlists.count', { count: String(offlineTracks.length) })}
              tone={toneOf('offline')}
              src={offlineTracks[0]?.coverUrl ?? undefined}
              onClick={() => showLibrary('playlists', 'offline')}
              onPlay={() => void queue.replace(offlineTracks, 0)}
            />
          )}
          {saved.data
            ?.filter((list) => !list.source?.startsWith('spotify:'))
            .map((list) => (
            <Card
              key={list.id}
              title={list.favorites ? t('playlists.favorites') : list.name}
              subtitle={t('playlists.count', { count: String(list.tracks) })}
              tone={toneOf(list.name)}
              src={list.coverUrl ?? undefined}
              onClick={() => showLibrary('playlists', String(list.id))}
              onPlay={() => playSaved(list)}
              onContextMenu={(event) => savedMenu(event, list, t)}
            />
          ))}
        </CardGrid>
      </section>
      {connected && (
        <section>
          <h2 className={own.heading}>{t('playlists.account')}</h2>
          {account.isError && <span className={styles.danger}>{t('error.network')}</span>}
          {account.isPending && <Waiting><GridSkeleton count={4} /></Waiting>}
          <CardGrid>
            {account.data?.map((collection) => (
              <Card
                key={collection.id}
                title={collection.title}
                subtitle={collection.subtitle}
                tone={toneOf(collection.id)}
                src={collection.coverUrl ?? undefined}
                onClick={() => showLibrary('playlists', `account:${collection.id}`)}
                onPlay={() => playCollection(collection)}
                onContextMenu={(event) => collectionMenu(event, collection, t, true)}
              />
            ))}
          </CardGrid>
        </section>
      )}
      <SpotifyPlaylists />
    </div>
  );
}
