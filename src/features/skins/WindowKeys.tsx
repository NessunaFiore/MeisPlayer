import { ArrowLeft, Minus, X } from 'lucide-react';
import type { CSSProperties } from 'react';
import { useT } from '../../i18n';
import { setSkin } from '../../services/ipc/skin';
import { closeWindow, minimizeWindow } from '../../services/ipc/window';
import styles from './skins.module.css';

/** Volver, minimizar y cerrar: sin marco, siempre encima del aparato. */
export function WindowKeys({ at }: { at: CSSProperties }) {
  const t = useT();
  const keys = [
    { label: t('vinyl.home'), Icon: ArrowLeft, run: () => setSkin('standard') },
    { label: t('vinyl.minimize'), Icon: Minus, run: minimizeWindow },
    { label: t('vinyl.close'), Icon: X, run: closeWindow },
  ];
  return (
    <div className={styles.keys} style={at}>
      {keys.map(({ label, Icon, run }) => (
        <button key={label} type="button" aria-label={label} title={label} onClick={() => void run()}>
          <Icon size={17} aria-hidden />
        </button>
      ))}
    </div>
  );
}
