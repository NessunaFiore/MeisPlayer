import { useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { Button } from '../../components/ui/Button/Button';
import { Card } from '../../components/ui/Card/Card';
import { CardGrid } from '../../components/ui/CardGrid/CardGrid';
import { toneOf } from '../../hooks/tone';
import { useT } from '../../i18n';
import { playlists } from '../../services/ipc/explore';
import { useSpotifyLists, useSpotifyStatus } from '../../services/queries/downloads';
import { useMenu } from '../../stores/menu';
import { useSpotifyImport } from '../../stores/spotifyImport';
import { useToasts } from '../../stores/toast';
import { useUi } from '../../stores/ui';
import own from '../explore/explore.module.css';
import { codeOf, spotifyErrorKey } from '../settings/spotifyError';
import { playSaved, savedMenu } from './playlistMenu';

/** En Biblioteca solo aparecen las listas de Spotify ya importadas: listas para abrir y reproducir. */
export function SpotifyPlaylists() {
  const t = useT();
  const client = useQueryClient();
  const push = useToasts((s) => s.push);
  const { navigate, showLibrary } = useUi();
  const status = useSpotifyStatus().data;
  const saved = useQuery({ queryKey: ['playlists'], queryFn: playlists.list });
  const lists = useSpotifyLists(status?.authorized === true);
  const { busyId, busyName, progress, run } = useSpotifyImport();

  const imported = (saved.data ?? []).filter((p) => p.source?.startsWith('spotify:'));
  const remoteById = new Map((lists.data ?? []).map((l) => [`spotify:${l.id}`, l]));
  const onError = (error: unknown) => push('error', spotifyErrorKey(codeOf(error)));

  if (imported.length === 0 && !status?.authorized) return null;

  return (
    <section>
      <h2 className={own.heading}>{t('spotify.title')}</h2>
      {busyName !== null && (
        <p role="status">
          {t('spotify.importing', {
            name: busyName,
            done: String(progress?.done ?? 0),
            total: String(progress?.total ?? 0),
          })}
        </p>
      )}
      {imported.length === 0 ? (
        <Button onClick={() => navigate('settings')}>{t('spotify.importFromSettings')}</Button>
      ) : (
        <CardGrid>
          {imported.map((list) => {
            const remote = list.source ? remoteById.get(list.source) : undefined;
            return (
              <Card
                key={list.id}
                title={list.name}
                subtitle={t('playlists.count', { count: String(list.tracks) })}
                tone={toneOf(list.source ?? list.name)}
                src={list.coverUrl ?? remote?.coverUrl ?? undefined}
                onClick={() => showLibrary('playlists', String(list.id))}
                onPlay={() => playSaved(list)}
                onContextMenu={(event) => {
                  if (remote && busyId === null) {
                    event.preventDefault();
                    useMenu.getState().open(event.clientX, event.clientY, [
                      {
                        label: t('explore.refresh'),
                        icon: RefreshCw,
                        run: () => void run([remote], client, onError),
                      },
                    ]);
                  } else {
                    savedMenu(event, list, t);
                  }
                }}
              />
            );
          })}
        </CardGrid>
      )}
    </section>
  );
}
