import { MonitorSmartphone } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { party } from '../../services/ipc/party';
import { useLink } from '../../services/queries/link';
import { DeviceList } from './DeviceList';
import styles from './link.module.css';
import { RemoteCard } from './RemoteCard';

/** Botón del reproductor: aparece cuando hay algún teléfono vinculado. */
export function DevicesButton({ below }: { below: boolean }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const report = useReport();
  const status = useLink().data;
  useEffect(() => {
    if (!open) return;
    const close = (event: KeyboardEvent) => event.key === 'Escape' && setOpen(false);
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [open]);
  if (!status?.listening || status.devices.length === 0) return null;
  const online = status.devices.some((d) => d.online);
  return (
    <>
      <IconButton icon={MonitorSmartphone} label={t('link.devices')} active={open || online} onClick={() => setOpen(!open)} />
      {open && (
        <div className={styles.panel} data-below={below} role="group" aria-label={t('link.devices')}>
          <strong>{t('link.devices')}</strong>
          <DeviceList devices={status.devices} />
          {status.devices.filter((d) => d.online && d.playback?.party).map((device) => (
            <div key={device.id} className={styles.device}>
              <span>{t('party.remote', { name: device.name })}</span>
              <Button onClick={() => void report(party.open(device.id))}>{t('party.open')}</Button>
            </div>
          ))}
          {status.devices.filter((d) => d.online && d.playback?.track).map((device) => (
            <RemoteCard key={device.id} device={device} />
          ))}
        </div>
      )}
    </>
  );
}
