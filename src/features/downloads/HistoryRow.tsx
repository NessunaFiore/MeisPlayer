import { Download, FolderOpen, Play, Trash2 } from 'lucide-react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { useT } from '../../i18n';
import { downloads } from '../../services/ipc/downloads';
import { library } from '../../services/ipc/library';
import { queue } from '../../services/ipc/player';
import { useSetBatch } from '../../services/queries/downloads';
import { useToasts } from '../../stores/toast';
import type { DownloadRecord } from '../../types/generated/DownloadRecord';
import { errorKey } from '../player/errorKey';
import { statusOf } from './historyFilter';
import styles from './Downloads.module.css';

type Props = { record: DownloadRecord; onChange: (action: Promise<unknown>) => Promise<void> };

export function HistoryRow({ record, onChange }: Props) {
  const t = useT();
  const setBatch = useSetBatch();
  const push = useToasts((s) => s.push);
  const { song, path } = record;
  const status = statusOf(record);
  const detail = {
    done: t('status.completed'),
    missing: t('downloads.missing'),
    failed: record.reason ? t(errorKey(record.reason)) : t('status.error'),
  }[status];
  const redownload = () =>
    onChange(
      downloads.retry(record.id).then((batch) => {
        setBatch(batch);
        push('info', 'toast.added');
      }),
    );
  return (
    <li className={styles.entry} data-state={status}>
      <CoverImage src={song.coverUrl ?? undefined} className={styles.cover} />
      <span className={styles.names}>
        <span>{song.title}</span>
        <span className={styles.muted}>{song.artist}</span>
      </span>
      <span className={styles.muted}>{record.date.slice(0, 10)}</span>
      <span className={styles.state}>{detail}</span>
      <span className={styles.actions}>
        {status === 'done' && path !== '' && (
          <>
            <IconButton icon={Play} label={t('player.play')} onClick={() => void onChange(queue.openFiles([path]))} />
            <IconButton icon={FolderOpen} label={t('downloads.openFolder')} onClick={() => void onChange(library.showInFolder(path))} />
          </>
        )}
        <IconButton icon={Download} label={t('downloads.redownload')} onClick={() => void redownload()} />
        <IconButton icon={Trash2} label={t('menu.remove')} onClick={() => void onChange(downloads.removeHistory(record.id))} />
      </span>
    </li>
  );
}
