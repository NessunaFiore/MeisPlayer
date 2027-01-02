import { lazy, Suspense } from 'react';
import { MiniApp } from '../features/miniPlayer/MiniApp';
import { isMiniWindow } from '../services/ipc/mini';
import { useUpdateNotice } from '../features/about/useUpdate';
import { NewsDialog } from '../features/news/NewsDialog';
import { LanguagePicker } from '../features/onboarding/LanguagePicker';
import { useTheme } from '../hooks/useTheme';
import { useSettings, useSettingsSync } from '../services/queries/settings';
import { useSyncEvents } from '../services/queries/sync';
import { NEWS, useNews } from '../stores/news';
import { ErrorBoundary } from './ErrorBoundary';
import { Providers } from './providers';
import { Shell } from './Shell';

// Cada tema se carga solo si es el elegido.
const VinylApp = lazy(() => import('../features/vinyl/VinylApp').then((m) => ({ default: m.VinylApp })));
const CdApp = lazy(() => import('../features/cd/CdApp').then((m) => ({ default: m.CdApp })));

function Root() {
  const settings = useSettings();
  const news = useNews((s) => s.seen !== NEWS);
  useSettingsSync();
  useSyncEvents();
  useTheme(settings.data);
  const custom = !!settings.data && settings.data.skin !== 'standard';
  // Los temas personalizados no buscan versiones nuevas.
  useUpdateNotice(isMiniWindow() || custom ? undefined : settings.data);
  if (settings.isPending) return null;
  if (isMiniWindow()) return <MiniApp />;
  return (
    <>
      <Suspense>{settings.data?.skin === 'vinyl' ? <VinylApp /> : settings.data?.skin === 'cd' ? <CdApp /> : <Shell />}</Suspense>
      {settings.data && settings.data.language === null && <LanguagePicker />}
      {news && !custom && settings.data && settings.data.language !== null && <NewsDialog />}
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
