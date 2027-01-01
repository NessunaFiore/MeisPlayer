import { Monitor, Smartphone } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { link } from '../../services/ipc/link';
import { usePlayer } from '../../stores/player';
import type { LinkDevice } from '../../types/generated/LinkDevice';
import styles from './link.module.css';

type Status = 'link.playing' | 'link.paused' | 'link.offline' | 'link.moveHere' | 'link.idle';

/** Dónde suena la música: tocar otro dispositivo la pasa allí en el mismo punto. */
export function DeviceList({ devices }: { devices: LinkDevice[] }) {
  const t = useT();
  const report = useReport();
  const hasSong = usePlayer((s) => s.here.item !== null);
  const status = usePlayer((s) => s.here.status);
  const active = usePlayer((s) => s.away?.id);
  const here = status === 'playing' || status === 'loading';
  const remote = devices.find((d) => d.id === active) ?? devices.find((d) => d.online && d.playback?.track);
  const away = !here && Boolean(active || (remote && !hasSong));
  const phone = (device: LinkDevice): Status => {
    if (!device.online) return 'link.offline';
    if (device.playback?.playing) return 'link.playing';
    if (away && device === remote) return 'link.paused';
    return hasSong ? 'link.moveHere' : 'link.idle';
  };
  const local: Status = here ? 'link.playing' : away ? 'link.moveHere' : hasSong ? 'link.paused' : 'link.idle';
  return (
    <div className={styles.list}>
      <Row icon={Monitor} name={t('link.thisPc')} status={local} selected={!away} onClick={() => remote && away && void report(link.pull(remote.id))} />
      {devices.map((device) => (
        <Row
          key={device.id}
          icon={Smartphone}
          name={device.name}
          status={phone(device)}
          selected={away && device === remote}
          disabled={!device.online}
          onClick={() => !(away && device === remote) && hasSong && void report(link.push(device.id))}
        />
      ))}
    </div>
  );
}

interface RowProps {
  icon: LucideIcon;
  name: string;
  status: Status;
  selected: boolean;
  disabled?: boolean;
  onClick: () => void;
}

function Row({ icon: Icon, name, status, selected, disabled, onClick }: RowProps) {
  const t = useT();
  return (
    <button type="button" className={styles.row} aria-pressed={selected} disabled={disabled} onClick={onClick}>
      <Icon size={20} aria-hidden />
      <span className={styles.name}>{name}</span>
      <span className={styles.muted}>{t(status)}</span>
    </button>
  );
}
