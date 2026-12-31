import { FileAudio } from 'lucide-react';
import { useDeferredValue, useMemo } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Input } from '../../components/ui/Input/Input';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { Tabs } from '../../components/ui/Tabs/Tabs';
import { useT } from '../../i18n';
import { pickAudioFiles } from '../../services/ipc/files';
import { queue } from '../../services/ipc/player';
import { useSongs } from '../../services/queries/library';
import { useToasts } from '../../stores/toast';
import { useUi } from '../../stores/ui';
import styles from '../view.module.css';
import { ViewHeader } from '../ViewHeader';
import { useFolders } from './Folders';
import { filterTracks } from './groups';
import { GroupsTab } from './GroupsTab';
import own from './library.module.css';
import { LibrarySkeleton } from './LibrarySkeleton';
import { PlaylistsTab } from './PlaylistsTab';
import { SongsTab } from './SongsTab';

export function LibraryView() {
  const t = useT();
  const { libraryTab: tab, group, librarySearch: search, setLibrarySearch: setSearch, showLibrary } = useUi();
  const push = useToasts((s) => s.push);
  const songs = useSongs();
  const folders = useFolders();
  const inDetail = group !== null && tab !== 'songs';
  const deferredSearch = useDeferredValue(search);
  const filtered = useMemo(() => (songs.data ? filterTracks(songs.data, deferredSearch) : []), [songs.data, deferredSearch]);

  const openFiles = async () => {
    const paths = await pickAudioFiles();
    if (paths.length) await queue.openFiles(paths).catch(() => push('error', 'toast.openFailed'));
  };
  const tabs = (['songs', 'albums', 'artists', 'playlists'] as const).map((id) => ({ id, label: t(`library.${id}`) }));

  return (
    <div className={styles.view}>
      {!inDetail && (
        <>
          <ViewHeader title="nav.library" />
          <div className={styles.head}>
            <Tabs value={tab} tabs={tabs} onChange={(id) => showLibrary(id)} />
            <div className={own.toolbar}>
              {tab !== 'playlists' && (
                <Input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder={t('library.search')}
                  aria-label={t('library.search')}
                />
              )}
              {folders.addButton}
              <Button onClick={() => void openFiles()}>
                <FileAudio size={16} aria-hidden />
                {t('library.openFiles')}
              </Button>
              {folders.listButton}
            </div>
          </div>
          {folders.panels}
        </>
      )}
      {tab === 'playlists' ? (
        <PlaylistsTab />
      ) : (
        <QueryView query={songs} skeleton={<LibrarySkeleton tab={tab} />}>
          {(all) =>
            tab === 'songs' ? (
              <SongsTab tracks={filtered} all={all} />
            ) : (
              <GroupsTab kind={tab} songs={filtered} />
            )
          }
        </QueryView>
      )}
    </div>
  );
}
