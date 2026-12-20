import { Flower2, LogOut } from 'lucide-react';
import type { NavItem } from '../../../app/navigation';
import { footerNav, mainNav } from '../../../app/navigation';
import { useT } from '../../../i18n';
import { quitApp } from '../../../services/ipc/window';
import { useUi } from '../../../stores/ui';
import styles from './Sidebar.module.css';

function Item({ item }: { item: NavItem }) {
  const t = useT();
  // Los resultados de streaming son parte de Explorar.
  const view = useUi((s) => (s.view === 'search' ? 'explore' : s.view));
  const navigate = useUi((s) => s.navigate);
  const Icon = item.icon;
  return (
    <button
      type="button"
      className={styles.item}
      aria-current={view === item.id ? 'page' : undefined}
      title={t(item.label)}
      onClick={() => navigate(item.id)}
    >
      <Icon size={20} aria-hidden />
      <span className={styles.label}>{t(item.label)}</span>
    </button>
  );
}

export function Sidebar() {
  const t = useT();
  return (
    <nav className={styles.sidebar} aria-label={t('nav.main')}>
      <div className={styles.brand}>
        <Flower2 size={26} aria-hidden />
        <span className={styles.label}>MeisPlayer</span>
      </div>
      {mainNav.map((item) => (
        <Item key={item.id} item={item} />
      ))}
      <div className={styles.spacer} />
      {footerNav.map((item) => (
        <Item key={item.id} item={item} />
      ))}
      <button type="button" className={styles.item} title={t('nav.quit')} onClick={() => void quitApp()}>
        <LogOut size={20} aria-hidden />
        <span className={styles.label}>{t('nav.quit')}</span>
      </button>
    </nav>
  );
}
