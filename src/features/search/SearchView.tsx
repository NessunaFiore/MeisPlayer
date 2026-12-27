import { useQuery } from '@tanstack/react-query';
import { useEffect, useState, type MouseEvent } from 'react';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { TrackTable } from '../../components/ui/TrackTable/TrackTable';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { searchTracks } from '../../services/ipc/streaming';
import { streaming } from '../../services/ipc/warm';
import { useFavorites } from '../../services/queries/favorites';
import { useMenu } from '../../stores/menu';
import { usePlayer } from '../../stores/player';
import { useUi } from '../../stores/ui';
import type { Track } from '../../types/generated/Track';
import { trackActions } from '../player/trackActions';
import styles from '../view.module.css';
import { ViewHeader } from '../ViewHeader';

const TYPING_PAUSE_MS = 400;

export function SearchView() {
  const t = useT();
  const typed = useUi((s) => s.query.trim());
  const [query, setQuery] = useState(typed);
  const hearts = useFavorites();
  const activeId = usePlayer((s) => s.player.item?.track.id);
  const openMenu = useMenu((s) => s.open);
  useEffect(() => {
    const timer = setTimeout(() => setQuery(typed), TYPING_PAUSE_MS);
    return () => clearTimeout(timer);
  }, [typed]);
  const results = useQuery({
    queryKey: ['search', query],
    queryFn: () => searchTracks(query),
    enabled: query !== '',
  });
  // El primer resultado es el que más se elige: se prepara sin esperar al clic.
  const best = results.data?.[0];
  useEffect(() => {
    if (best) streaming.warm(best);
  }, [best]);
  const menu = (event: MouseEvent, track: Track) => {
    event.preventDefault();
    openMenu(event.clientX, event.clientY, trackActions(track, t));
  };
  return (
    <div className={styles.view}>
      <ViewHeader title="nav.search" />
      {query === '' ? (
        <EmptyState text={t('search.hint')} />
      ) : (
        <QueryView query={results} shape="row">
          {(rows) => (
            <TrackTable {...hearts} rows={rows} activeId={activeId} onPlay={(_, index) => void queue.replace(rows, index)} onMenu={menu} />
          )}
        </QueryView>
      )}
    </div>
  );
}
