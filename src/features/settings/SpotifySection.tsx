import { useState, type FormEvent } from 'react';
import step1 from '../../assets/spotify/step1.jpg';
import step2 from '../../assets/spotify/step2.jpg';
import step3 from '../../assets/spotify/step3.jpg';
import { Button } from '../../components/ui/Button/Button';
import { Input } from '../../components/ui/Input/Input';
import { Select } from '../../components/ui/Select/Select';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { spotify } from '../../services/ipc/downloads';
import { useSpotifyStatus } from '../../services/queries/downloads';
import styles from '../downloads/Downloads.module.css';
import view from '../view.module.css';

const STEPS = [
  { image: step1, text: 'spotify.step1' },
  { image: step2, text: 'spotify.step2' },
  { image: step3, text: 'spotify.step3' },
] as const;

/** Cómo se leen los enlaces y las listas de Spotify: sin claves o con la API. */
export function SpotifySection() {
  const t = useT();
  const report = useReport();
  const account = useSpotifyStatus();
  const [id, setId] = useState('');
  const [secret, setSecret] = useState('');
  const [waiting, setWaiting] = useState(false);
  const after = async (action: Promise<unknown>) => {
    const done = await report(action);
    await account.refetch();
    return done;
  };
  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (!(await after(spotify.setKeys(id, secret)))) return;
    setId('');
    setSecret('');
  };
  const connect = async () => {
    setWaiting(true);
    await after(spotify.authorize());
    setWaiting(false);
  };
  const status = account.data;
  if (!status) return null;
  return (
    <section className={view.section}>
      <h2>{t('downloads.spotify')}</h2>
      <Select
        label={t('spotify.mode')}
        value={status.mode}
        onChange={(mode) => void after(spotify.setMode(mode))}
        options={[
          { value: 'public', label: t('spotify.public') },
          { value: 'api', label: t('spotify.api') },
        ]}
      />
      <p className={styles.muted}>{t(status.mode === 'api' ? 'spotify.apiHint' : 'spotify.publicHint')}</p>
      {status.mode === 'api' && (
        <>
          <form className={styles.bar} onSubmit={(e) => void save(e)}>
            <Input placeholder="Client ID" aria-label="Client ID" autoComplete="off" value={id} onChange={(e) => setId(e.target.value)} />
            <Input type="password" placeholder="Client Secret" aria-label="Client Secret" autoComplete="off" value={secret} onChange={(e) => setSecret(e.target.value)} />
            <Button type="submit" variant="primary" disabled={id === '' || secret === ''}>
              {t('spotify.saveKeys')}
            </Button>
          </form>
          <div className={styles.bar}>
            <Button disabled={!status.hasKeys || waiting} onClick={() => void connect()}>
              {t(waiting ? 'spotify.waiting' : 'spotify.connect')}
            </Button>
            {status.hasKeys && <Button onClick={() => void after(spotify.forget())}>{t('spotify.forget')}</Button>}
            <span className={styles.muted}>
              {t(status.authorized ? 'spotify.connected' : status.hasKeys ? 'spotify.keysSaved' : 'spotify.noKeys')}
            </span>
          </div>
          <details>
            <summary>{t('spotify.how')}</summary>
            <ol className={styles.steps}>
            {STEPS.map((step) => (
              <li key={step.text}>
                <p>{t(step.text)}</p>
                <img src={step.image} alt={t(step.text)} loading="lazy" />
              </li>
            ))}
            </ol>
          </details>
        </>
      )}
    </section>
  );
}
