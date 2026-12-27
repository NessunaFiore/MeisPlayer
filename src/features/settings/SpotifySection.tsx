import { Select } from '../../components/ui/Select/Select';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { spotify } from '../../services/ipc/downloads';
import { useSpotifyStatus } from '../../services/queries/downloads';
import styles from '../downloads/Downloads.module.css';
import view from '../view.module.css';
import { SpotifyAccount } from './SpotifyAccount';
import { spotifyErrorKey } from './spotifyError';

/** Cómo se leen los enlaces y las listas de Spotify: sin claves o con la API. */
export function SpotifySection() {
  const t = useT();
  const report = useReport(spotifyErrorKey);
  const account = useSpotifyStatus();
  const status = account.data;
  if (!status) return null;
  const api = status.mode === 'api';
  return (
    <section className={view.section}>
      <h2>{t('downloads.spotify')}</h2>
      <Select
        label={t('spotify.mode')}
        value={status.mode}
        onChange={(mode) => void report(spotify.setMode(mode)).then(() => account.refetch())}
        options={[
          { value: 'public', label: t('spotify.public') },
          { value: 'api', label: t('spotify.api') },
        ]}
      />
      <p className={styles.muted}>{t(api ? 'spotify.apiHint' : 'spotify.publicHint')}</p>
      {api ? <SpotifyAccount status={status} /> : <p className={styles.notice}>{t('spotify.limit')}</p>}
    </section>
  );
}
