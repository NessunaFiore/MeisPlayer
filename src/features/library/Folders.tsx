import { useQuery, useQueryClient } from '@tanstack/react-query';
import { FolderPlus, X } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { library } from '../../services/ipc/library';
import { useScanProgress } from '../../services/queries/library';
import own from './library.module.css';

/** Controles de carpetas vigiladas para integrarlos en la barra única de Biblioteca. */
export function useFolders() {
  const t = useT();
  const report = useReport();
  const client = useQueryClient();
  const progress = useScanProgress();
  const folders = useQuery({ queryKey: ['folders'], queryFn: library.folders });
  const [managing, setManaging] = useState(false);

  const change = async (action: Promise<unknown>) => {
    await report(action);
    await client.invalidateQueries({ queryKey: ['folders'] });
    await client.invalidateQueries({ queryKey: ['songs'] });
  };

  const addButton: ReactNode = (
    <Button variant="primary" onClick={() => void change(library.addFolder())}>
      <FolderPlus size={16} aria-hidden />
      {t('library.addFolder')}
    </Button>
  );

  const listButton: ReactNode = folders.data?.length ? (
    <Button onClick={() => setManaging((v) => !v)}>
      {t('library.folders', { count: String(folders.data.length) })}
    </Button>
  ) : null;

  const panels: ReactNode = (
    <>
      {progress && progress.total > 0 && (
        <div className={own.scan} role="status">
          <span>{t('library.scanning', { done: String(progress.scanned), total: String(progress.total) })}</span>
          <progress value={progress.scanned} max={progress.total} />
        </div>
      )}
      {managing && (
        <ul className={own.folders}>
          {folders.data?.map((path) => (
            <li key={path}>
              <span>{path}</span>
              <IconButton icon={X} label={t('library.removeFolder')} onClick={() => void change(library.removeFolder(path))} />
            </li>
          ))}
        </ul>
      )}
    </>
  );

  return { addButton, listButton, panels };
}
