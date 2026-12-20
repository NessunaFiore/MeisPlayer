import { MiniApp } from '../features/miniPlayer/MiniApp';
import { isMiniWindow } from '../services/ipc/mini';
import { VinylApp } from '../features/vinyl/VinylApp';
import { useUpdateNotice } from '../features/about/useUpdate';
import { LanguagePicker } from '../features/onboarding/LanguagePicker';
import { useTheme } from '../hooks/useTheme';
import { useSettings, useSettingsSync } from '../services/queries/settings';
import { ErrorBoundary } from './ErrorBoundary';
import { Providers } from './providers';
import { Shell } from './Shell';

function Root() {
  const settings = useSettings();
  useSettingsSync();
  useTheme(settings.data);
  useUpdateNotice(!!settings.data?.autoUpdateCheck && !isMiniWindow());
  if (settings.isPending) return null;
  if (isMiniWindow()) return <MiniApp />;
  return (
    <>
      {settings.data?.skin === 'vinyl' ? <VinylApp /> : <Shell />}
      {settings.data && settings.data.language === null && <LanguagePicker />}
    </>
  );
}

export function App() {
  return (
    <Providers>
      <ErrorBoundary>
        <Root />
      </ErrorBoundary>
    </Providers>
  );
}
