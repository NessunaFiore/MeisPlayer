import { Search } from 'lucide-react';
import { UpdateButton } from '../../../features/about/UpdateButton';
import { ProfileButton } from '../../../features/account/ProfileButton';
import { useT } from '../../../i18n';
import { useUi } from '../../../stores/ui';
import { Input } from '../../ui/Input/Input';
import styles from './TopBar.module.css';

/** `floating`: en Karaoke va encima de la letra. */
export function TopBar({ floating = false }: { floating?: boolean }) {
  const t = useT();
  const { view, query, setQuery, navigate } = useUi();
  // Solo busca en streaming: la biblioteca y las descargas tienen sus propios campos.
  const searchable = view === 'explore' || view === 'search';
  return (
    <header className={styles.bar} data-floating={floating || undefined}>
      {searchable && (
        <label className={styles.search}>
          <Search size={16} aria-hidden />
          <Input
            type="search"
            value={query}
            placeholder={t('topbar.search')}
            aria-label={t('topbar.search')}
            className={styles.input}
            onChange={(event) => {
              setQuery(event.target.value);
              navigate('search');
            }}
          />
        </label>
      )}
      <div className={styles.account}>
        <UpdateButton />
        <ProfileButton />
      </div>
    </header>
  );
}
