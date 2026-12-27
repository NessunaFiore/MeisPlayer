import { useState, type FormEvent } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Input } from '../../components/ui/Input/Input';
import { Skeleton } from '../../components/ui/Skeleton/Skeleton';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { downloads, spotify } from '../../services/ipc/downloads';
import { useBatch, useSetBatch, useSpotifyStatus } from '../../services/queries/downloads';
import { BatchControls } from './BatchControls';
import { JobList } from './JobList';
import { spotifyErrorKey } from '../settings/spotifyError';
import styles from './Downloads.module.css';

export function LinkTab() {
  const t = useT();
  const report = useReport();
  const reportSpotify = useReport(spotifyErrorKey);
  const setBatch = useSetBatch();
  const batch = useBatch();
  const account = useSpotifyStatus();
  const [input, setInput] = useState('');
  const [reading, setReading] = useState(false);
  const [offerPublic, setOfferPublic] = useState(false);
  const read = async () => {
    setReading(true);
    setOfferPublic(false);
    const done = await (input.includes('spotify') ? reportSpotify : report)(downloads.add(input).then(setBatch));
    setReading(false);
    if (done) setInput('');
    // Si falla el modo API, se puede seguir sin claves.
    else setOfferPublic(account.data?.mode === 'api' && input.includes('spotify'));
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (input.trim() !== '' && !reading) void read();
  };
  const withoutKeys = async () => {
    if (!(await report(spotify.setMode('public')))) return;
    await account.refetch();
    await read();
  };
  return (
    <>
      <form className={styles.bar} onSubmit={submit}>
        <Input
          className={styles.grow}
          placeholder={t('downloads.paste')}
          aria-label={t('downloads.url')}
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <Button type="submit" variant="primary" disabled={reading}>
          {t('downloads.fetch')}
        </Button>
        {offerPublic && <Button onClick={() => void withoutKeys()}>{t('spotify.usePublic')}</Button>}
      </form>
      {batch.data && <BatchControls batch={batch.data} />}
      {reading || !batch.data ? (
        <Skeleton shape="row" count={6} label={t('state.loading')} />
      ) : (
        <JobList batch={batch.data} />
      )}
    </>
  );
}
