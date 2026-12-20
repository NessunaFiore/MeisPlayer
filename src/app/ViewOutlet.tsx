import type { ComponentType } from 'react';
import { AboutView } from '../features/about/AboutView';
import { DownloadsView } from '../features/downloads/DownloadsView';
import { ExploreView } from '../features/explore/ExploreView';
import { LibraryView } from '../features/library/LibraryView';
import { LyricsView } from '../features/lyrics/LyricsView';
import { SearchView } from '../features/search/SearchView';
import { SettingsView } from '../features/settings/SettingsView';
import { useUi } from '../stores/ui';
import { ErrorBoundary } from './ErrorBoundary';
import type { ViewId } from './navigation';

const VIEWS: Record<ViewId, ComponentType> = {
  explore: ExploreView,
  search: SearchView,
  library: LibraryView,
  lyrics: LyricsView,
  downloads: DownloadsView,
  settings: SettingsView,
  about: AboutView,
};

export function ViewOutlet() {
  const view = useUi((s) => s.view);
  const View = VIEWS[view];
  return (
    <ErrorBoundary key={view}>
      <View />
    </ErrorBoundary>
  );
}
