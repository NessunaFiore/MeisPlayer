import { CircleCheck, Monitor, Smartphone, Wifi } from 'lucide-react';
import { useT } from '../../i18n';
import styles from './connection.module.css';

/** PC y teléfono unidos por una línea: puntos que viajan mientras se espera y un visto al conectar. */
export function LinkAnimation({ connected }: { connected: boolean }) {
  const t = useT();
  const Middle = connected ? CircleCheck : Wifi;
  return (
    <div className={styles.stage}>
      <div className={styles.scene} data-connected={connected} aria-hidden>
        <Monitor size={28} />
        <Line />
        <span key={String(connected)} className={styles.middle}>
          <Middle size={28} />
        </span>
        <Line />
        <Smartphone size={28} />
      </div>
      <span aria-live="polite">{t(connected ? 'link.connected' : 'link.waiting')}</span>
    </div>
  );
}

function Line() {
  return (
    <span className={styles.line}>
      <i />
      <i />
      <i />
    </span>
  );
}
