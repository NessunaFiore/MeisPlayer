import { Button } from '../../components/ui/Button/Button';
import { Toggle } from '../../components/ui/Toggle/Toggle';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { link } from '../../services/ipc/link';
import { useLink } from '../../services/queries/link';
import type { Settings } from '../../types/generated/Settings';
import { LinkAnimation } from '../link/LinkAnimation';
import { QrCode } from '../link/QrCode';
import own from '../link/link.module.css';
import styles from '../view.module.css';
import { useSaveSettings } from './useSaveSettings';

/** Vincular un teléfono por la red Wi-Fi. */
export function LinkSection({ settings }: { settings: Settings }) {
  const t = useT();
  const save = useSaveSettings();
  const report = useReport();
  const status = useLink().data;
  const code = status?.code;
  const connected = status?.devices.some((d) => d.online) ?? false;
  return (
    <section className={styles.section}>
      <h2>{t('link.title')}</h2>
      <span className={styles.muted}>{t('link.hint')}</span>
      <Toggle label={t('link.enable')} checked={settings.linkEnabled} onChange={(linkEnabled) => save({ linkEnabled })} />
      {settings.linkEnabled && status?.listening && (
        <>
          {(code || connected) && <LinkAnimation connected={!code} />}
          <span className={styles.muted}>{t('link.firewall')}</span>
          {code ? (
            <>
              <span>{t('link.steps')}</span>
              {status.qr && <QrCode rows={status.qr} label={t('link.qr')} />}
              <span className={styles.muted}>{t('link.noCamera')}</span>
              <span className={own.code}>{`${code.slice(0, 4)}-${code.slice(4)}`}</span>
              <span className={styles.muted}>{t('link.address', { name: status.name, address: status.address ?? '-' })}</span>
              <Button onClick={() => void report(link.pair(false))}>{t('link.cancel')}</Button>
            </>
          ) : (
            <Button variant="primary" onClick={() => void report(link.pair(true))}>{t('link.add')}</Button>
          )}
          {status.devices.map((device) => (
            <div key={device.id} className={own.device}>
              <span>
                {device.name} <span className={own.muted}>{t(device.online ? 'link.online' : 'link.offline')}</span>
              </span>
              <Button onClick={() => void report(link.forget(device.id))}>{t('link.forget')}</Button>
            </div>
          ))}
        </>
      )}
    </section>
  );
}
