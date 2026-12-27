import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Card } from '../../components/ui/Card/Card';
import { CardGrid } from '../../components/ui/CardGrid/CardGrid';
import { toneOf } from '../../hooks/tone';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { spotify } from '../../services/ipc/downloads';
import { subscribe } from '../../services/ipc/events';
import { spotifyImport } from '../../services/ipc/spotifyImport';
import { useSpotifyLists, useSpotifyStatus } from '../../services/queries/downloads';
import { useToasts } from '../../stores/toast';
import { useUi } from '../../stores/ui';
import type { SpotifyPlaylist } from '../../types/generated/SpotifyPlaylist';
import own from '../explore/explore.module.css';
import { codeOf, spotifyErrorKey } from '../settings/spotifyError';
import styles from '../view.module.css';

type Progress = { done: number; total: number };

/** Elegir una lista la copia a "Guardadas"; suena desde YouTube Music. */
export function SpotifyPlaylists() {
  const t = useT();
  const report = useReport(spotifyErrorKey);
  const client = useQueryClient();
  const push = useToasts((s) => s.push);
  const navigate = useUi((s) => s.navigate);
  const status = useSpotifyStatus().data;
  const [busy, setBusy] = useState<string | null>(null);
  const [progress, setProgress] = useState<Progress | null>(null);
  useEffect(() => subscribe<Progress>('spotify://import', setProgress), []);
  const lists = useSpotifyLists(status?.authorized === true);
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
    await report(
      spotifyImport.import(list.id, list.name).then(({ found, total }) =>
        push('info', 'spotify.imported', { found: String(found), total: String(total) }),
      ),
    );
    setBusy(null);
    await client.invalidateQueries({ queryKey: ['playlists'] });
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
            {lists.data?.map((list) => (
              <Card
                key={list.id}
                title={list.name}
                subtitle={t('playlists.count', { count: String(list.tracks) })}
                tone={toneOf(list.id)}
                src={list.coverUrl ?? undefined}
                onClick={() => busy === null && void bring(list)}
              />
            ))}
          </CardGrid>
        </>
      )}
    </section>
  );
}
