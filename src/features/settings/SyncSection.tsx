import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Input } from '../../components/ui/Input/Input';
import { QrCode } from '../link/QrCode';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { sync } from '../../services/ipc/sync';
import { useSyncStatus } from '../../services/queries/sync';
import { useToasts } from '../../stores/toast';
import styles from '../view.module.css';

/** Put computers in the same sync group by copying a link. */
export function SyncSection() {
  const t = useT();
  const report = useReport();
  const push = useToasts((s) => s.push);
  const client = useQueryClient();
  const status = useSyncStatus().data;
  const linked = status?.linked;
  const [pasted, setPasted] = useState('');
  const [qr, setQr] = useState<string[] | null>(null);
  const change = async (action: Promise<unknown>) => {
    if (await report(action)) setPasted('');
    setQr(null);
    await client.invalidateQueries({ queryKey: ['sync'] });
  };
  const copy = () =>
    void report(
      sync
        .link()
        .then((link) => navigator.clipboard.writeText(link))
        .then(() => push('info', 'sync.copied')),
    );
  // The QR carries the secret: it is only on screen while asked for.
  const showQr = () => (qr ? setQr(null) : void report(sync.qr().then(setQr)));
  return (
    <section className={styles.section}>
      <h2>{t('sync.title')}</h2>
      <span className={styles.muted}>{t('sync.hint')}</span>
      {linked === true && (
        <>
          <span>{t('sync.linked')}</span>
          {status?.failed && <span>{t('sync.failed')}</span>}
          {status?.spent && <span>{t('sync.spent')}</span>}
          {status?.synced && !status.failed && !status.spent && <span>{t('sync.done')}</span>}
          <Button onClick={() => void change(sync.now())}>{t('sync.now')}</Button>
          <span className={styles.muted}>{t('sync.secret')}</span>
          <Button variant="primary" onClick={copy}>{t('sync.copy')}</Button>
          <Button onClick={showQr}>{t(qr ? 'sync.hideQr' : 'sync.showQr')}</Button>
          {qr && <QrCode rows={qr} label={t('sync.qr')} />}
          <Button onClick={() => void change(sync.leave())}>{t('sync.leave')}</Button>
        </>
      )}
      {linked === false && (
        <>
          {status?.moved && <span>{t('sync.moved')}</span>}
          <Button variant="primary" onClick={() => void change(sync.create())}>{t('sync.create')}</Button>
          <Input type="password" aria-label={t('sync.paste')} placeholder={t('sync.paste')} value={pasted} onChange={(e) => setPasted(e.target.value)} />
          <Button disabled={!pasted.trim()} onClick={() => void change(sync.join(pasted))}>{t('sync.join')}</Button>
        </>
      )}
    </section>
  );
}
