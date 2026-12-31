import { Search } from 'lucide-react';
import { useState } from 'react';
import { UpdateButton } from '../../../features/about/UpdateButton';
import { ProfileButton } from '../../../features/account/ProfileButton';
import { useT } from '../../../i18n';
import { useSearchHistory } from '../../../stores/searchHistory';
import { useUi } from '../../../stores/ui';
import { Input } from '../../ui/Input/Input';
import { SearchHistory } from '../../ui/SearchHistory/SearchHistory';
import styles from './TopBar.module.css';

/** `floating`: en Karaoke va encima de la letra. */
export function TopBar({ floating = false }: { floating?: boolean }) {
  const t = useT();
  const { view, query, setQuery, navigate, clearOpened } = useUi();
  const addHistory = useSearchHistory((s) => s.add);
  const [historyOpen, setHistoryOpen] = useState(false);
  // Solo busca en streaming: la biblioteca y las descargas tienen sus propios campos.
  const searchable = view === 'explore' || view === 'search';

  const applySearch = (term: string, save = false) => {
    setQuery(term);
    if (!term.trim()) {
      if (view === 'search') navigate('explore');
      return;
    }
    navigate('search');
    clearOpened();
    if (save) addHistory('explore', term);
  };

  return (
    <header className={styles.bar} data-floating={floating || undefined}>
      {searchable && (
        <div className={styles.search}>
          <Search size={16} aria-hidden />
          <Input
            type="search"
            value={query}
            placeholder={t('topbar.search')}
            aria-label={t('topbar.search')}
            className={styles.input}
            onClick={() => setHistoryOpen(true)}
            onBlur={() => setHistoryOpen(false)}
            onChange={(event) => {
              setHistoryOpen(false);
              applySearch(event.target.value);
            }}
            onKeyDown={(event) => {
              if (event.key === 'Escape') {
                setHistoryOpen(false);
              } else if (event.key === 'Enter' && query.trim()) {
                addHistory('explore', query);
                setHistoryOpen(false);
              }
            }}
          />
          <SearchHistory
            scope="explore"
            open={historyOpen}
            onSelect={(term) => {
              applySearch(term, true);
              setHistoryOpen(false);
            }}
          />
        </div>
      )}
      <div className={styles.account}>
        <UpdateButton />
        <ProfileButton />
      </div>
    </header>
  );
}
