import { FolderOpen } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Select } from '../../components/ui/Select/Select';
import { Toggle } from '../../components/ui/Toggle/Toggle';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { downloads } from '../../services/ipc/downloads';
import { library } from '../../services/ipc/library';
import { useSetBatch } from '../../services/queries/downloads';
import { useDownloadOptions } from '../../stores/downloadOptions';
import type { Batch } from '../../types/generated/Batch';
import styles from './Downloads.module.css';

/** Carpeta, formato, letra y los botones de la descarga. */
export function BatchControls({ batch }: { batch: Batch }) {
  const t = useT();
  const report = useReport();
  const setBatch = useSetBatch();
  const changed = useDownloadOptions((s) => s.changed);
  const change = useDownloadOptions((s) => s.change);
  const [confirming, setConfirming] = useState(false);
  const options = batch.running ? batch.options : { ...batch.options, ...changed };
  const run = (action: Promise<Batch>) => void report(action.then(setBatch));
  const choose = async () => {
    const folder = await library.pickFolder();
    if (folder) change({ folder });
    return folder;
  };
  const start = async () => {
    const folder = options.folder || (await choose());
    if (folder) run(downloads.start({ ...options, folder }));
  };
  const clear = () => {
    if (!confirming) return setConfirming(true);
    setConfirming(false);
    run(downloads.clear());
  };
  return (
    <div className={styles.bar}>
      <Button disabled={batch.running} onClick={() => void choose()}>
        <FolderOpen size={16} aria-hidden />
        <span className={styles.folder}>{options.folder || t('downloads.chooseFolder')}</span>
      </Button>
      <Select
        label={t('downloads.format')}
        value={options.format}
        onChange={(format) => change({ format })}
        options={[{ value: 'mp3', label: 'MP3' }, { value: 'm4a', label: 'M4A' }]}
      />
      <Toggle label={t('downloads.lyrics')} checked={options.lyrics} onChange={(lyrics) => change({ lyrics })} />
      {!batch.running && (
        <Button variant="primary" disabled={!batch.jobs.some((job) => job.selected)} onClick={() => void start()}>
          {t('downloads.start')}
        </Button>
      )}
      {batch.running && (
        <>
          <Button variant="primary" onClick={() => run(batch.paused ? downloads.resume() : downloads.pause())}>
            {t(batch.paused ? 'downloads.resume' : 'downloads.pause')}
          </Button>
          <Button onClick={() => run(downloads.stop())}>{t('downloads.stop')}</Button>
        </>
      )}
      {!batch.running && batch.jobs.length > 0 && (
        <Button onClick={clear} onBlur={() => setConfirming(false)}>
          {t(confirming ? 'downloads.clearConfirm' : 'downloads.clear')}
        </Button>
      )}
    </div>
  );
}
