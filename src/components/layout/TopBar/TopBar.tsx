import { ListMusic, MicVocal, Search } from 'lucide-react';
import { ProfileButton } from '../../../features/account/ProfileButton';
import { useT } from '../../../i18n';
import { useUi } from '../../../stores/ui';
import { IconButton } from '../../ui/IconButton/IconButton';
import { Input } from '../../ui/Input/Input';
import styles from './TopBar.module.css';

/** `minimal`: en Karaoke solo queda el perfil. */
export function TopBar({ minimal = false }: { minimal?: boolean }) {
  const t = useT();
  const { view, query, panel, setQuery, navigate, togglePanel } = useUi();
  // Solo busca en streaming: la biblioteca y las descargas tienen sus propios campos.
  const searchable = view === 'explore' || view === 'search';
  return (
    <header className={styles.bar}>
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
      <ProfileButton />
      {!minimal && (
        <>
          <IconButton icon={ListMusic} label={t('player.queue')} active={panel === 'queue'} onClick={() => togglePanel('queue')} />
          <IconButton icon={MicVocal} label={t('player.lyrics')} active={panel === 'lyrics'} onClick={() => togglePanel('lyrics')} />
        </>
      )}
    </header>
  );
}
