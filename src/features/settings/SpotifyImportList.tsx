import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, ChevronDown, Music, RefreshCw } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { useT } from '../../i18n';
import { playlists } from '../../services/ipc/explore';
import { useSpotifyImport } from '../../stores/spotifyImport';
import { useToasts } from '../../stores/toast';
import { useUi } from '../../stores/ui';
import type { SpotifyPlaylist } from '../../types/generated/SpotifyPlaylist';
import { codeOf, spotifyErrorKey } from './spotifyError';
import styles from './SpotifyImportList.module.css';

/** Lista desplegable de playlists de Spotify en Ajustes: plegada por defecto para no ocupar toda la pantalla. */
export function SpotifyImportList({ lists }: { lists: SpotifyPlaylist[] }) {
  const t = useT();
  const client = useQueryClient();
  const push = useToasts((s) => s.push);
  const showLibrary = useUi((s) => s.showLibrary);
  const saved = useQuery({ queryKey: ['playlists'], queryFn: playlists.list });
  const { busyId, busyName, progress, queuedIds, run } = useSpotifyImport();
  const [open, setOpen] = useState(false);

  const savedBySource = new Map(
    (saved.data ?? []).filter((p) => p.source).map((p) => [p.source as string, p]),
  );
  const pending = lists.filter((list) => !savedBySource.has(`spotify:${list.id}`));
  const importedCount = lists.length - pending.length;
  const busy = busyId !== null;
  const onError = (error: unknown) => push('error', spotifyErrorKey(codeOf(error)));

  if (lists.length === 0) return null;

  return (
    <div className={styles.wrap}>
      {busyName !== null && (
        <div className={styles.progress} role="status">
          <span>
            {t('spotify.importing', {
              name: busyName,
              done: String(progress?.done ?? 0),
              total: String(progress?.total ?? 0),
            })}
          </span>
          <progress value={progress?.done ?? 0} max={Math.max(progress?.total ?? 1, 1)} />
        </div>
      )}

      <div className={styles.card}>
        <button
          type="button"
          className={styles.toggle}
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          <span className={styles.toggleText}>
            <span className={styles.toggleTitle}>{t('spotify.title')}</span>
            <span className={styles.summary}>
              {t('spotify.importedCount', { done: String(importedCount), total: String(lists.length) })}
            </span>
          </span>
          <ChevronDown size={18} className={styles.chevron} data-open={open || undefined} />
        </button>

        {open && (
          <div className={styles.body}>
            <div className={styles.toolbar}>
              {pending.length > 0 && (
                <Button variant="primary" disabled={busy} onClick={() => void run(pending, client, onError)}>
                  {t('spotify.importAll')}
                </Button>
              )}
              {importedCount > 0 && (
                <Button onClick={() => showLibrary('playlists')}>
                  {t('spotify.seeLists')}
                </Button>
              )}
            </div>

            <div className={styles.rows}>
              {lists.map((list) => {
                const existing = savedBySource.get(`spotify:${list.id}`);
                const active = busyId === list.id;
                const queued = queuedIds.includes(list.id);
                return (
                  <div key={list.id} className={styles.row} data-active={active || undefined}>
                    {list.coverUrl ? (
                      <img className={styles.cover} src={list.coverUrl} alt="" />
                    ) : (
                      <div className={styles.cover}>
                        <Music size={18} />
                      </div>
                    )}
                    <div className={styles.info}>
                      <span className={styles.name}>{list.name}</span>
                      <span className={styles.count}>
                        {t('playlists.count', { count: String(existing ? existing.tracks : list.tracks) })}
                      </span>
                    </div>
                    <div className={styles.actions}>
                      {active ? (
                        <span className={styles.queued}>
                          {progress ? `${progress.done}/${progress.total}` : '…'}
                        </span>
                      ) : queued ? (
                        <span className={styles.queued}>{t('spotify.queued')}</span>
                      ) : existing ? (
                        <>
                          <span className={styles.ready}>
                            <Check size={14} />
                            {t('spotify.ready')}
                          </span>
                          <Button
                            disabled={busy}
                            aria-label={t('explore.refresh')}
                            onClick={() => void run([list], client, onError)}
                          >
                            <RefreshCw size={14} />
                          </Button>
                        </>
                      ) : (
                        <Button disabled={busy} onClick={() => void run([list], client, onError)}>
                          {t('playlists.import')}
                        </Button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
