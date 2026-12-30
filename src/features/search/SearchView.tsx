import { useQuery } from '@tanstack/react-query';
import { useEffect, useState, type MouseEvent } from 'react';
import { TableSkeleton, Waiting } from '../../components/ui/Skeleton/Skeleton';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { TrackTable } from '../../components/ui/TrackTable/TrackTable';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { searchCollections, searchTracks } from '../../services/ipc/streaming';
import { streaming } from '../../services/ipc/warm';
import { useFavorites } from '../../services/queries/favorites';
import { useMenu } from '../../stores/menu';
import { usePlayer } from '../../stores/player';
import { useSearchHistory } from '../../stores/searchHistory';
import { useUi } from '../../stores/ui';
import type { Track } from '../../types/generated/Track';
import { CollectionView } from '../explore/CollectionView';
import { SearchSkeleton } from '../explore/ExploreSkeletons';
import own from '../explore/explore.module.css';
import { SectionRow } from '../explore/SectionRow';
import { trackActions } from '../player/trackActions';
import styles from '../view.module.css';
import { ViewHeader } from '../ViewHeader';

const TYPING_PAUSE_MS = 400;
const FRESH_MS = 5 * 60_000;

function Results() {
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
  const rememberSearch = () => {
    if (query) useSearchHistory.getState().add('explore', query);
  };
  const results = useQuery({
    queryKey: ['search', query],
    queryFn: () => searchTracks(query),
    enabled: query !== '',
    staleTime: FRESH_MS,
  });
  const lists = useQuery({
    queryKey: ['search', 'collections', query],
    queryFn: () => searchCollections(query),
    enabled: query !== '',
    staleTime: FRESH_MS,
    retry: false,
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
        <div className={own.scroll} onClickCapture={rememberSearch}>
          {lists.data?.map((section) => <SectionRow key={section.titleKey} section={section} />)}
          {/* Las canciones esperan a las filas de arriba: si no, se moverían justo al ir a pulsarlas. */}
          {lists.isPending ? (
            <Waiting><SearchSkeleton /></Waiting>
          ) : (
            <QueryView query={results} skeleton={<TableSkeleton flow rows={8} />}>
              {(rows) => (
                <TrackTable {...hearts} flow rows={rows} activeId={activeId} onPlay={(_, index) => void queue.replace(rows, index)} onMenu={menu} />
              )}
            </QueryView>
          )}
        </div>
      )}
    </div>
  );
}

export function SearchView() {
  const collection = useUi((s) => s.opened.at(-1));
  return collection ? <CollectionView key={collection.id + (collection.params ?? '')} collection={collection} /> : <Results />;
}
