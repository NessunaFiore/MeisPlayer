import { useEffect } from 'react';
import { RightPanel } from '../components/layout/RightPanel/RightPanel';
import { Sidebar } from '../components/layout/Sidebar/Sidebar';
import { TopBar } from '../components/layout/TopBar/TopBar';
import { ContextMenu } from '../components/ui/ContextMenu/ContextMenu';
import { Toaster } from '../components/ui/Toast/Toaster';
import { onDownloadsRequested } from '../features/downloads/startDownload';
import { useDownloadNotices } from '../features/downloads/useDownloadNotices';
import { PlayerBar } from '../features/player/PlayerBar';
import { ProfilePrompt } from '../features/account/ProfilePrompt';
import { PropertiesDialog } from '../features/library/PropertiesDialog';
import { usePlayback } from '../features/player/usePlayback';
import { SyncNotices } from '../features/sync/SyncNotices';
import { useLibraryEvents } from '../services/queries/library';
import { useLinkEvents } from '../services/queries/link';
import { useOnlineEvents } from '../services/queries/online';
import { usePartyEvents } from '../services/queries/party';
import { useSessionEvents } from '../services/queries/session';
import { useUi } from '../stores/ui';
import styles from './Shell.module.css';
import { ViewOutlet } from './ViewOutlet';

export function Shell() {
  const panel = useUi((s) => s.panel);
  const top = useUi((s) => s.view === 'library');
  const libraryDetail = useUi((s) => s.view === 'library' && s.group !== null && s.libraryTab !== 'songs');
  /** Karaoke queda solo para la letra: sin reproductor, buscador ni panel. */
  const karaoke = useUi((s) => s.view === 'lyrics');
  usePlayback();
  useSessionEvents();
  useLinkEvents();
  usePartyEvents();
  useOnlineEvents();
  useLibraryEvents();
  useDownloadNotices();
  useEffect(() => onDownloadsRequested(() => useUi.getState().navigate('downloads')), []);
  return (
    <div className={styles.shell} data-player={karaoke ? 'none' : top ? 'top' : 'bottom'}>
      <Sidebar />
      <div className={styles.workspace} data-panel={panel ?? undefined}>
        {!libraryDetail && <TopBar floating={karaoke} />}
        <div className={styles.content}>
          <main className={styles.main}>
            <ViewOutlet />
          </main>
          {panel && !karaoke && <RightPanel tab={panel} />}
        </div>
      </div>
      {!karaoke && <PlayerBar top={top} />}
      <Toaster />
      <SyncNotices />
      <ContextMenu />
      <ProfilePrompt />
      <PropertiesDialog />
    </div>
  );
}
