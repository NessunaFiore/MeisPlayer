import { useQuery } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { Input } from '../../components/ui/Input/Input';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { formatTime } from '../../hooks/format';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { downloads } from '../../services/ipc/downloads';
import { searchTracks } from '../../services/ipc/streaming';
import { useSetBatch } from '../../services/queries/downloads';
import { useToasts } from '../../stores/toast';
import type { Track } from '../../types/generated/Track';
import styles from './Downloads.module.css';

export function WebTab() {
  const t = useT();
  const report = useReport();
  const setBatch = useSetBatch();
  const push = useToasts((s) => s.push);
  const [typed, setTyped] = useState('');
  const [query, setQuery] = useState('');
  const results = useQuery({
    queryKey: ['search', query],
    queryFn: () => searchTracks(query),
    enabled: query !== '',
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    setQuery(typed.trim());
  };
  const add = async (track: Track) => {
    if (await report(downloads.addTracks([track], null, null).then(setBatch))) push('info', 'toast.added');
  };
  return (
    <>
      <form className={styles.bar} onSubmit={submit}>
        <Input
          className={styles.grow}
          placeholder={t('topbar.search')}
          aria-label={t('downloads.web')}
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
        />
        <Button type="submit" variant="primary">{t('downloads.searchButton')}</Button>
      </form>
      {query === '' ? (
        <EmptyState text={t('downloads.webHint')} />
      ) : (
        <QueryView query={results} shape="row">
          {(tracks) => (
            <ul className={styles.list}>
              {tracks.map((track) => (
                <li key={track.id} className={styles.result}>
                  <CoverImage src={track.coverUrl ?? undefined} className={styles.cover} />
                  <span className={styles.names}>
                    <span>{track.title}</span>
                    <span className={styles.muted}>{track.artists.join(', ')}</span>
                  </span>
                  <span className={styles.muted}>{track.durationMs ? formatTime(track.durationMs) : ''}</span>
                  <IconButton icon={Plus} label={t('downloads.add')} onClick={() => void add(track)} />
                </li>
              ))}
            </ul>
          )}
        </QueryView>
      )}
    </>
  );
}
