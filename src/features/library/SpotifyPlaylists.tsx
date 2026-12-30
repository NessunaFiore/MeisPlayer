import { useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Card } from '../../components/ui/Card/Card';
import { CardGrid } from '../../components/ui/CardGrid/CardGrid';
import { toneOf } from '../../hooks/tone';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { spotify } from '../../services/ipc/downloads';
import { subscribe } from '../../services/ipc/events';
import { playlists } from '../../services/ipc/explore';
import { spotifyImport } from '../../services/ipc/spotifyImport';
import { useSpotifyLists, useSpotifyStatus } from '../../services/queries/downloads';
import { useMenu } from '../../stores/menu';
import { useToasts } from '../../stores/toast';
import { useUi } from '../../stores/ui';
import type { SpotifyPlaylist } from '../../types/generated/SpotifyPlaylist';
import own from '../explore/explore.module.css';
import { codeOf, spotifyErrorKey } from '../settings/spotifyError';
import styles from '../view.module.css';

type Progress = { done: number; total: number };

/** Si ya se importó, tocarla la abre directo; clic derecho permite volver a sincronizar. */
export function SpotifyPlaylists() {
  const t = useT();
  const report = useReport(spotifyErrorKey);
  const client = useQueryClient();
  const push = useToasts((s) => s.push);
  const { navigate, showLibrary } = useUi();
  const status = useSpotifyStatus().data;
  const saved = useQuery({ queryKey: ['playlists'], queryFn: playlists.list });
  const [busy, setBusy] = useState<string | null>(null);
  const [progress, setProgress] = useState<Progress | null>(null);
  useEffect(() => subscribe<Progress>('spotify://import', setProgress), []);
  const lists = useSpotifyLists(status?.authorized === true);
  const savedBySource = new Map(
    (saved.data ?? []).filter((p) => p.source).map((p) => [p.source as string, p]),
  );

  const withoutKeys = async () => {
    if (!(await report(spotify.setMode('public')))) return;
    await client.invalidateQueries({ queryKey: ['downloads', 'spotify'] });
    navigate('downloads');
  };
  const connect = async () => {
    await report(spotify.authorize());
    await client.invalidateQueries({ queryKey: ['downloads', 'spotify'] });
    await client.invalidateQueries({ queryKey: ['spotifyPlaylists'] });
  };
  const bring = async (list: SpotifyPlaylist) => {
    setBusy(list.name);
    setProgress(null);
    let openedId: number | null = null;
    await report(
      spotifyImport.import(list.id, list.name).then(({ playlistId, found, total }) => {
        openedId = playlistId;
        push('info', 'spotify.imported', { found: String(found), total: String(total) });
      }),
    );
    setBusy(null);
    await client.invalidateQueries({ queryKey: ['playlists'] });
    await client.invalidateQueries({ queryKey: ['downloads', 'history'] });
    if (openedId !== null) showLibrary('playlists', String(openedId));
  };
  return (
    <section>
      <h2 className={own.heading}>{t('spotify.title')}</h2>
      {status && !status.hasKeys && (
        <>
          <p className={styles.muted}>{t('spotify.needKeys')}</p>
          <Button onClick={() => navigate('settings')}>{t('nav.settings')}</Button>
        </>
      )}
      {status?.hasKeys && !status.authorized && <Button onClick={() => void connect()}>{t('spotify.connect')}</Button>}
      {status?.authorized && (
        <>
          <p className={styles.muted}>{t('spotify.hint')}</p>
          {lists.isError && (
            <>
              <p className={styles.danger}>{t(spotifyErrorKey(codeOf(lists.error)))}</p>
              <Button variant="primary" onClick={() => void withoutKeys()}>
                {t('spotify.usePublic')}
              </Button>
              <Button onClick={() => void lists.refetch()}>{t('state.retry')}</Button>
            </>
          )}
          {busy !== null && (
            <p role="status">
              {t('spotify.importing', { name: busy, done: String(progress?.done ?? 0), total: String(progress?.total ?? 0) })}
            </p>
          )}
          <CardGrid>
            {lists.data?.map((list) => {
              const existing = savedBySource.get(`spotify:${list.id}`);
              return (
                <Card
                  key={list.id}
                  title={list.name}
                  subtitle={t('playlists.count', { count: String(existing ? existing.tracks : list.tracks) })}
                  tone={toneOf(list.id)}
                  src={list.coverUrl ?? undefined}
                  onClick={() => {
                    if (busy !== null) return;
                    if (existing) showLibrary('playlists', String(existing.id));
                    else void bring(list);
                  }}
                  onContextMenu={
                    existing
                      ? (event) => {
                          event.preventDefault();
                          useMenu.getState().open(event.clientX, event.clientY, [
                            { label: t('explore.refresh'), icon: RefreshCw, run: () => busy === null && void bring(list) },
                          ]);
                        }
                      : undefined
                  }
                />
              );
            })}
          </CardGrid>
        </>
      )}
    </section>
  );
}
