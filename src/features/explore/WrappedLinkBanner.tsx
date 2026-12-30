import { Sparkles, X } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { useT } from '../../i18n';
import { link } from '../../services/ipc/link';
import { useLink } from '../../services/queries/link';
import { useToasts } from '../../stores/toast';
import own from './explore.module.css';

function wrappedTargetYear(now = new Date()): number | null {
  const month = now.getMonth();
  const day = now.getDate();
  if (month === 11) return now.getFullYear();
  if (month === 0 && day <= 15) return now.getFullYear() - 1;
  return null;
}

/** Aviso simple de Wrapped en Explorar; solo aparece si hay un teléfono vinculado. */
export function WrappedLinkBanner() {
  const t = useT();
  const push = useToasts((s) => s.push);
  const linkStatus = useLink().data;
  const year = wrappedTargetYear();
  const storageKey = year ? `wrapped_pc_dismissed_${year}` : '';
  const [dismissed, setDismissed] = useState(() => (storageKey ? localStorage.getItem(storageKey) === '1' : true));
  const [busy, setBusy] = useState(false);

  if (!year || dismissed || !linkStatus || linkStatus.devices.length === 0) return null;

  const dismiss = () => {
    localStorage.setItem(storageKey, '1');
    setDismissed(true);
  };

  const openOnPhone = async () => {
    setBusy(true);
    try {
      const sent = await link.openWrapped(year);
      if (sent > 0) {
        push('info', 'wrapped.sentToPhone');
      } else {
        push('info', 'wrapped.phoneOffline');
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={own.wrappedBanner} role="status">
      <div className={own.wrappedText}>
        <Sparkles size={16} aria-hidden />
        <span>{t('wrapped.pcReady', { year: String(year) })}</span>
      </div>
      <div className={own.wrappedActions}>
        <Button variant="primary" disabled={busy} onClick={() => void openOnPhone()}>
          {t('wrapped.openOnPhone')}
        </Button>
        <button type="button" className={own.wrappedClose} aria-label={t('common.close')} onClick={dismiss}>
          <X size={16} aria-hidden />
        </button>
      </div>
    </div>
  );
}
