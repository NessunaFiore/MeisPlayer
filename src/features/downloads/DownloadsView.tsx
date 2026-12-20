import { useState } from 'react';
import { Tabs } from '../../components/ui/Tabs/Tabs';
import { useT } from '../../i18n';
import { useBatch } from '../../services/queries/downloads';
import styles from '../view.module.css';
import { ViewHeader } from '../ViewHeader';
import { HistoryTab } from './HistoryTab';
import { LinkTab } from './LinkTab';
import { ReportsTab } from './ReportsTab';
import { SpotifyTab } from './SpotifyTab';
import { WebTab } from './WebTab';

const TABS = {
  url: LinkTab,
  web: WebTab,
  history: HistoryTab,
  reports: ReportsTab,
  spotify: SpotifyTab,
};

type Tab = keyof typeof TABS;

export function DownloadsView() {
  const t = useT();
  const [tab, setTab] = useState<Tab>('url');
  // Se escucha el avance aunque la pestaña abierta sea otra.
  useBatch();
  const tabs = (Object.keys(TABS) as Tab[]).map((id) => ({ id, label: t(`downloads.${id}`) }));
  const Content = TABS[tab];
  return (
    <div className={styles.view}>
      <ViewHeader title="nav.downloads" />
      <Tabs value={tab} tabs={tabs} onChange={setTab} />
      <Content />
    </div>
  );
}
