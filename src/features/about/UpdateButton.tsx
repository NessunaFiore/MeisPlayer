import { Button } from '../../components/ui/Button/Button';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { updates } from '../../services/ipc/update';
import { useInstall, useReadyUpdate } from './useUpdate';

/** Sale junto al perfil cuando la versión nueva ya está descargada: solo falta instalarla. */
export function UpdateButton() {
  const t = useT();
  const report = useReport();
  const ready = useReadyUpdate(false).data;
  const { busy, setBusy } = useInstall();
  if (!ready) return null;
  const install = () => {
    setBusy(true);
    void report(updates.install().finally(() => setBusy(false)));
  };
  return <Button variant="primary" disabled={busy} onClick={install}>{t('update.now')}</Button>;
}
