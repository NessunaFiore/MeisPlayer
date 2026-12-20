import { useT } from '../../../i18n';
import { useToasts } from '../../../stores/toast';
import styles from './Toaster.module.css';

export function Toaster() {
  const t = useT();
  const toasts = useToasts((s) => s.toasts);
  const dismiss = useToasts((s) => s.dismiss);
  return (
    <div className={styles.stack} aria-live="polite">
      {toasts.map((toast) => (
        <button key={toast.id} type="button" className={styles.toast} data-kind={toast.kind} onClick={() => dismiss(toast.id)}>
          {t(toast.key, toast.params)}
        </button>
      ))}
    </div>
  );
}
