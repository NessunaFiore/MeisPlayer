import { X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { party } from '../../services/ipc/party';
import type { OnlineStatus } from '../../types/generated/OnlineStatus';
import type { PartyStatus } from '../../types/generated/PartyStatus';
import { QrCode } from '../link/QrCode';
import { QueuePanel } from '../queue/QueuePanel';
import { OnlineRoom } from './OnlineRoom';
import { OnlineStart } from './OnlineStart';
import styles from './party.module.css';

interface Props {
  status: PartyStatus;
  online: OnlineStatus;
  below: boolean;
  onClose: () => void;
}

/** Party en casa (el QR y los invitados a un lado, la cola al otro) o party online. */
export function PartyPanel({ status, online, below, onClose }: Props) {
  const t = useT();
  const report = useReport();
  useEffect(() => {
    const close = (event: KeyboardEvent) => event.key === 'Escape' && onClose();
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [onClose]);
  return (
    <section className={styles.panel} data-below={below} data-open={Boolean(status.url ?? online.code)} aria-label={t('party.title')}>
      <header className={styles.head}>
        <strong>{t('party.title')}</strong>
        <IconButton icon={X} label={t('party.hide')} onClick={onClose} />
      </header>
      {online.code ? (
        <OnlineRoom status={online} />
      ) : status.url ? (
        <div className={styles.columns}>
          <div className={styles.side}>
            {status.qr && <QrCode rows={status.qr} label={t('party.qr')} />}
            <span className={styles.muted}>{t('party.scan')}</span>
            <span className={styles.url}>{status.url}</span>
            <Guests names={status.guests} />
            <Button onClick={() => void report(party.stop())}>{t('party.stop')}</Button>
          </div>
          <div className={styles.queue}>
            <strong>{t('player.queue')}</strong>
            <QueuePanel by={status.by} />
          </div>
        </div>
      ) : (
        <Choose />
      )}
    </section>
  );
}

/** En casa, con una página web para los invitados; u online, entre personas con MeisPlayer. */
function Choose() {
  const t = useT();
  const report = useReport();
  const [far, setFar] = useState(false);
  return (
    <>
      <div className={styles.join}>
        <Button variant={far ? 'secondary' : 'primary'} aria-pressed={!far} onClick={() => setFar(false)}>{t('online.home')}</Button>
        <Button variant={far ? 'primary' : 'secondary'} aria-pressed={far} onClick={() => setFar(true)}>{t('online.title')}</Button>
      </div>
      {far ? (
        <OnlineStart />
      ) : (
        <div className={styles.side}>
          <span>{t('party.intro')}</span>
          <span className={styles.muted}>{t('link.firewall')}</span>
          <Button variant="primary" onClick={() => void report(party.start())}>{t('party.start')}</Button>
        </div>
      )}
    </>
  );
}

function Guests({ names }: { names: string[] }) {
  const t = useT();
  return (
    <div>
      <strong>{t('party.guests', { count: String(names.length) })}</strong>
      <p className={styles.muted}>{names.length ? names.map((name) => name || t('party.nameless')).join(', ') : t('party.nobody')}</p>
    </div>
  );
}
