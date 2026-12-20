import { useQuery } from '@tanstack/react-query';
import { CircleAlert, CircleCheck } from 'lucide-react';
import { Button } from '../../components/ui/Button/Button';
import { Select } from '../../components/ui/Select/Select';
import { useT } from '../../i18n';
import { diagnoseFfmpeg } from '../../services/ipc/system';
import { useUi, type Preview } from '../../stores/ui';
import styles from '../view.module.css';

const PREVIEWS = { data: 'settings.previewData', loading: 'settings.previewLoading', empty: 'settings.previewEmpty', error: 'settings.previewError' } as const;

export function DiagnosticsSection() {
  const t = useT();
  const preview = useUi((s) => s.preview);
  const setPreview = useUi((s) => s.setPreview);
  const tools = useQuery({ queryKey: ['ffmpeg'], queryFn: diagnoseFfmpeg, enabled: false, gcTime: 0 });
  return (
    <section className={styles.section}>
      <h2>{t('settings.diagnostics')}</h2>
      <Button disabled={tools.isFetching} onClick={() => void tools.refetch()}>
        {t('settings.checkFfmpeg')}
      </Button>
      {tools.data?.map((tool) => (
        <p key={tool.name} className={styles.row}>
          {tool.ok ? <CircleCheck size={18} aria-hidden /> : <CircleAlert size={18} aria-hidden />}
          {tool.name}: {t(tool.ok ? 'settings.toolOk' : 'settings.toolFail')}
          <span className={styles.muted}>{tool.version}</span>
        </p>
      ))}
      {import.meta.env.DEV && (
        <Select<Preview>
          label={t('settings.preview')}
          value={preview}
          onChange={setPreview}
          options={(Object.keys(PREVIEWS) as Preview[]).map((value) => ({ value, label: t(PREVIEWS[value]) }))}
        />
      )}
    </section>
  );
}
