import { X } from 'lucide-react';
import { LyricsPanel } from '../../../features/lyrics/LyricsPanel';
import { QueuePanel } from '../../../features/queue/QueuePanel';
import { toneOf } from '../../../hooks/tone';
import { useTint } from '../../../hooks/useTint';
import { useT } from '../../../i18n';
import { usePlayer } from '../../../stores/player';
import { CoverImage } from '../../ui/CoverImage/CoverImage';
import { useUi, type PanelTab } from '../../../stores/ui';
import { IconButton } from '../../ui/IconButton/IconButton';
import { Tabs } from '../../ui/Tabs/Tabs';
import styles from './RightPanel.module.css';

export function RightPanel({ tab }: { tab: PanelTab }) {
  const t = useT();
  const togglePanel = useUi((s) => s.togglePanel);
  const closePanel = useUi((s) => s.closePanel);
  const track = usePlayer((s) => s.player.item?.track);
  const tint = useTint(track?.coverUrl, 'panel');
  return (
    <aside className={styles.panel}>
      <div className={styles.head}>
        <Tabs
          value={tab}
          onChange={(next) => next !== tab && togglePanel(next)}
          tabs={[
            { id: 'queue', label: t('player.queue') },
            { id: 'lyrics', label: t('player.lyrics') },
          ]}
        />
        <IconButton icon={X} label={t('panel.close')} onClick={closePanel} />
      </div>
      <div className={styles.body} {...(tab === 'lyrics' ? tint : {})}>
        {tab === 'queue' ? (
          <QueuePanel />
        ) : (
          <div className={styles.lyrics}>
            {track && <CoverImage key={track.id} src={track.coverUrl ?? undefined} tone={toneOf(track.id)} className={styles.cover} />}
            <LyricsPanel bare />
          </div>
        )}
      </div>
    </aside>
  );
}
