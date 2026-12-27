import type { FormEvent } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Input } from '../../components/ui/Input/Input';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { downloads, spotify } from '../../services/ipc/downloads';
import { useLinkReader } from '../../stores/linkReader';
import { useBatch, useSetBatch, useSpotifyStatus } from '../../services/queries/downloads';
import { BatchControls } from './BatchControls';
import { JobList } from './JobList';
import { searchingKey } from './linkKind';
import { spotifyErrorKey } from '../settings/spotifyError';
import styles from './Downloads.module.css';

export function LinkTab() {
  const t = useT();
  const report = useReport();
  const reportSpotify = useReport(spotifyErrorKey);
  const setBatch = useSetBatch();
  const batch = useBatch();
  const account = useSpotifyStatus();
  const { input, reading, offerPublic } = useLinkReader();
  const set = useLinkReader.setState;
  const read = async () => {
    set({ reading: true, offerPublic: false });
    const done = await (input.includes('spotify') ? reportSpotify : report)(downloads.add(input).then(setBatch));
    // Si falla el modo API, se puede seguir sin claves.
    if (done) set({ reading: false, input: '' });
    else set({ reading: false, offerPublic: account.data?.mode === 'api' && input.includes('spotify') });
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
          readOnly={reading}
          onChange={(e) => set({ input: e.target.value })}
        />
        <Button type="submit" variant="primary" disabled={reading}>
          {t('downloads.fetch')}
        </Button>
        {offerPublic && <Button onClick={() => void withoutKeys()}>{t('spotify.usePublic')}</Button>}
      </form>
      {batch.data && <BatchControls batch={batch.data} />}
      {reading && <span className={styles.muted} role="status">{t(searchingKey(input))}</span>}
      {/* Lo nuevo entra arriba: mientras se lee el enlace, la lista de siempre sigue a la vista. */}
      {batch.data && (!reading || batch.data.jobs.length > 0) && <JobList batch={batch.data} />}
    </>
  );
}
