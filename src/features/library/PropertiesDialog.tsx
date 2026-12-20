import { Button } from '../../components/ui/Button/Button';
import { Dialog } from '../../components/ui/Dialog/Dialog';
import { formatTime } from '../../hooks/format';
import { useT } from '../../i18n';
import { useProperties } from './properties';
import styles from './library.module.css';

export function PropertiesDialog() {
  const t = useT();
  const { track, close } = useProperties();
  if (!track) return null;
  const rows: [string, string][] = [
    [t('table.title'), track.title],
    [t('table.artist'), track.artists.join(', ')],
    [t('table.album'), track.album ?? ''],
    [t('table.duration'), track.durationMs ? formatTime(track.durationMs) : ''],
    [t('library.file'), track.ref.kind === 'local' ? track.ref.path : ''],
  ];
  return (
    <Dialog title={t('menu.properties')}>
      <dl className={styles.properties}>
        {rows.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <Button variant="primary" onClick={close}>
        {t('common.close')}
      </Button>
    </Dialog>
  );
}
