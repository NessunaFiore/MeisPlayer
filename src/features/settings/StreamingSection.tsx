import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Button } from '../../components/ui/Button/Button';
import { Slider } from '../../components/ui/Slider/Slider';
import { Toggle } from '../../components/ui/Toggle/Toggle';
import { useT } from '../../i18n';
import { clearCache, getCacheStats } from '../../services/ipc/streaming';
import type { Settings } from '../../types/generated/Settings';
import styles from '../view.module.css';
import { useSaveSettings } from './useSaveSettings';

export function StreamingSection({ settings }: { settings: Settings }) {
  const t = useT();
  const save = useSaveSettings();
  const client = useQueryClient();
  const stats = useQuery({ queryKey: ['cache', settings.cacheLimitMb], queryFn: getCacheStats, gcTime: 0 });
  const clear = () => void clearCache().then(() => client.invalidateQueries({ queryKey: ['cache'] }));
  const used = Math.round((stats.data?.usedBytes ?? 0) / 1024 / 1024);
  return (
    <section className={styles.section}>
      <h2>{t('settings.streaming')}</h2>
      <Toggle label={t('settings.youtubeMusic')} checked={settings.youtubeMusicEnabled} onChange={(youtubeMusicEnabled) => save({ youtubeMusicEnabled })} />
      {settings.youtubeMusicEnabled && <Toggle label={t('settings.autoQueue')} checked={settings.autoQueue} onChange={(autoQueue) => save({ autoQueue })} />}
      <span>{`${t('settings.cacheLimit')}: ${settings.cacheLimitMb} MB`}</span>
      <div className={styles.slider}>
        <Slider min={100} max={2048} step={4} value={settings.cacheLimitMb} label={t('settings.cacheLimit')} onChange={(cacheLimitMb) => save({ cacheLimitMb })} />
      </div>
      <div className={styles.row}>
        <span className={styles.muted}>{t('settings.cacheUsed', { used: String(used) })}</span>
        <Button onClick={clear}>{t('settings.clearCache')}</Button>
      </div>
    </section>
  );
}
