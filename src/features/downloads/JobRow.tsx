import { CircleAlert, CircleCheck, Clock, FolderOpen, Loader, RefreshCw, SkipForward, type LucideIcon } from 'lucide-react';
import { useEffect } from 'react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { useT } from '../../i18n';
import type { MessageKey } from '../../i18n/keys';
import { downloads } from '../../services/ipc/downloads';
import { library } from '../../services/ipc/library';
import type { Job } from '../../types/generated/Job';
import type { JobStatus } from '../../types/generated/JobStatus';
import { formatTime } from '../../hooks/format';
import { errorKey } from '../player/errorKey';
import { isActive, isDone } from './jobs';
import styles from './Downloads.module.css';

const STATES: Record<JobStatus, { icon: LucideIcon; label: MessageKey }> = {
  pending: { icon: Clock, label: 'status.pending' },
  downloading: { icon: Loader, label: 'status.downloading' },
  converting: { icon: RefreshCw, label: 'status.converting' },
  done: { icon: CircleCheck, label: 'status.completed' },
  skipped: { icon: SkipForward, label: 'status.skipped' },
  failed: { icon: CircleAlert, label: 'status.error' },
};

type Props = { job: Job; locked: boolean; onSelect: (selected: boolean) => void };

export function JobRow({ job, locked, onSelect }: Props) {
  const t = useT();
  const { song, status, path } = job;
  const { icon: Icon, label } = STATES[status];
  const why = errorKey(job.reason ?? 'generic');
  const bare = song.coverUrl === null && song.origin === 'spotify';
  // La portada debe verse antes de descargar: se pide si la lista no la trajo.
  useEffect(() => {
    if (bare) void downloads.preview(job.id).catch(() => undefined);
  }, [bare, job.id]);
  return (
    <li className={styles.job} data-state={status} data-active={isActive(job) || undefined}>
      <input
        type="checkbox"
        checked={job.selected}
        disabled={locked || isDone(job)}
        aria-label={song.title}
        onChange={(e) => onSelect(e.target.checked)}
      />
      <CoverImage src={song.coverUrl ?? undefined} className={styles.cover} />
      <span className={styles.names}>
        <span>{song.title}</span>
        <span className={styles.muted}>{[song.artist, song.album].filter(Boolean).join(' · ')}</span>
      </span>
      <span className={styles.muted}>{song.durationMs > 0 ? formatTime(song.durationMs) : ''}</span>
      <span className={styles.state}>
        <Icon size={16} aria-hidden />
        <span>
          {t(why === 'error.generic' ? label : why)}
          {status === 'downloading' ? ` ${job.percent}%` : ''}
        </span>
        {isActive(job) && <progress max={100} value={job.percent} aria-label={t(label)} />}
      </span>
      {path ? (
        <IconButton icon={FolderOpen} label={t('downloads.openFolder')} onClick={() => void library.showInFolder(path).catch(() => undefined)} />
      ) : (
        <span />
      )}
    </li>
  );
}
