import { History, X } from 'lucide-react';
import { useT } from '../../../i18n';
import { type SearchScope, useSearchHistory } from '../../../stores/searchHistory';
import styles from './SearchHistory.module.css';

type Props = {
  scope: SearchScope;
  open: boolean;
  onSelect: (term: string) => void;
};

/** Desplegable de búsquedas recientes bajo un campo de búsqueda. */
export function SearchHistory({ scope, open, onSelect }: Props) {
  const t = useT();
  const items = useSearchHistory((s) => s[scope]);
  const remove = useSearchHistory((s) => s.remove);
  const clear = useSearchHistory((s) => s.clear);
  if (!open || items.length === 0) return null;

  return (
    <div className={styles.menu} role="listbox" aria-label={t('search.recent')} onMouseDown={(e) => e.preventDefault()}>
      <div className={styles.head}>
        <span>{t('search.recent')}</span>
        <button type="button" className={styles.clear} onClick={() => clear(scope)}>
          {t('search.clearHistory')}
        </button>
      </div>
      <ul className={styles.list}>
        {items.map((term) => (
          <li key={term} className={styles.row}>
            <button type="button" className={styles.pick} onClick={() => onSelect(term)}>
              <History size={14} className={styles.icon} aria-hidden />
              <span>{term}</span>
            </button>
            <button
              type="button"
              className={styles.remove}
              aria-label={t('search.removeHistory')}
              title={t('search.removeHistory')}
              onClick={() => remove(scope, term)}
            >
              <X size={14} aria-hidden />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
