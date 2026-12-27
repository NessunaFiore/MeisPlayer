import { useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Input } from '../../components/ui/Input/Input';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { spotify } from '../../services/ipc/downloads';
import { useSpotifyLists, useSpotifyStatus } from '../../services/queries/downloads';
import { useUi } from '../../stores/ui';
import type { SpotifyStatus } from '../../types/generated/SpotifyStatus';
import styles from '../downloads/Downloads.module.css';
import view from '../view.module.css';
import { SpotifyGuide } from './SpotifyGuide';
import { codeOf, spotifyErrorKey } from './spotifyError';

/** Con la API: claves y permiso en un solo paso; conectada, solo queda desconectar. */
export function SpotifyAccount({ status }: { status: SpotifyStatus }) {
  const t = useT();
  const report = useReport(spotifyErrorKey);
  const client = useQueryClient();
  const account = useSpotifyStatus();
  const lists = useSpotifyLists(status.authorized);
  const showLibrary = useUi((s) => s.showLibrary);
  const [id, setId] = useState('');
  const [secret, setSecret] = useState('');
  const [waiting, setWaiting] = useState(false);
  const after = async (action: Promise<unknown>) => {
    const done = await report(action);
    client.removeQueries({ queryKey: ['spotifyPlaylists'] });
    await account.refetch();
    return done;
  };
  const connect = async () => {
    setWaiting(true);
    await after(spotify.authorize());
    setWaiting(false);
  };
  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (!(await after(spotify.setKeys(id.trim(), secret.trim())))) return;
    setId('');
    setSecret('');
    await connect();
  };
  const disconnect = <Button onClick={() => void after(spotify.forget())}>{t('spotify.disconnect')}</Button>;
  if (status.authorized) {
    return (
      <>
        <p role="status" className={lists.isError ? view.danger : undefined}>
          {t(lists.isError ? spotifyErrorKey(codeOf(lists.error)) : 'spotify.connected')}
        </p>
        <div className={styles.bar}>
          {lists.isError ? (
            <>
              <Button variant="primary" onClick={() => void after(spotify.setMode('public'))}>
                {t('spotify.usePublic')}
              </Button>
              <Button onClick={() => void lists.refetch()}>{t('state.retry')}</Button>
            </>
          ) : (
            <Button variant="primary" onClick={() => showLibrary('playlists')}>
              {t('spotify.seeLists')}
            </Button>
          )}
          {disconnect}
        </div>
      </>
    );
  }
  return (
    <>
      <p className={styles.notice}>{t('spotify.premium')}</p>
      {status.hasKeys ? (
        <div className={styles.bar}>
          <Button variant="primary" disabled={waiting} onClick={() => void connect()}>
            {t(waiting ? 'spotify.waiting' : 'spotify.connect')}
          </Button>
          {disconnect}
          <span className={styles.muted}>{t('spotify.keysSaved')}</span>
        </div>
      ) : (
        <form className={styles.bar} onSubmit={(e) => void save(e)}>
          <Input placeholder="Client ID" aria-label="Client ID" autoComplete="off" value={id} onChange={(e) => setId(e.target.value)} />
          <Input type="password" placeholder="Client Secret" aria-label="Client Secret" autoComplete="off" value={secret} onChange={(e) => setSecret(e.target.value)} />
          <Button type="submit" variant="primary" disabled={id === '' || secret === '' || waiting}>
            {t('spotify.saveKeys')}
          </Button>
        </form>
      )}
      <SpotifyGuide />
    </>
  );
}
