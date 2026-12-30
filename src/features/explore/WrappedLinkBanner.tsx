import { Sparkles, X } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { useT } from '../../i18n';
import { link } from '../../services/ipc/link';
import { useLink } from '../../services/queries/link';
import { useToasts } from '../../stores/toast';
import own from './explore.module.css';

type Period = { year: number; quarter: 0 | 1 | 2 | 3; key: string };

function wrappedTargetPeriod(now = new Date()): Period | null {
  const month = now.getMonth();
  const day = now.getDate();
  const year = now.getFullYear();
  if (month === 11) return { year, quarter: 0, key: String(year) };
  if (month === 0 && day <= 15) return { year: year - 1, quarter: 0, key: String(year - 1) };
  if (month === 3 && day <= 15) return { year, quarter: 1, key: `${year}-Q1` };
  if (month === 6 && day <= 15) return { year, quarter: 2, key: `${year}-Q2` };
  if (month === 9 && day <= 15) return { year, quarter: 3, key: `${year}-Q3` };
  return null;
}

/** Aviso simple de Wrapped en Explorar (trimestral Q1–Q3 o anual); solo aparece si hay un teléfono vinculado. */
export function WrappedLinkBanner() {
  const t = useT();
  const push = useToasts((s) => s.push);
  const linkStatus = useLink().data;
  const period = wrappedTargetPeriod();
  const storageKey = period ? `wrapped_pc_dismissed_${period.key}` : '';
  const [dismissed, setDismissed] = useState(() => (storageKey ? localStorage.getItem(storageKey) === '1' : true));
  const [busy, setBusy] = useState(false);

  if (!period || dismissed || !linkStatus || linkStatus.devices.length === 0) return null;

  const yearStr = String(period.year);
  const label =
    period.quarter === 1
      ? t('wrapped.q1', { year: yearStr })
      : period.quarter === 2
        ? t('wrapped.q2', { year: yearStr })
        : period.quarter === 3
          ? t('wrapped.q3', { year: yearStr })
          : yearStr;

  const dismiss = () => {
    localStorage.setItem(storageKey, '1');
    setDismissed(true);
  };

  const openOnPhone = async () => {
    setBusy(true);
    try {
      const sent = await link.openWrapped(period.year);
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
        <span>{t('wrapped.pcReady', { year: label })}</span>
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
