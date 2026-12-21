import { useEffect, useState, type DragEvent } from 'react';
import { Skeleton } from '../../components/ui/Skeleton/Skeleton';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { useReport } from '../../hooks/useReport';
import { useTint } from '../../hooks/useTint';
import { useT } from '../../i18n';
import { lyrics } from '../../services/ipc/lyrics';
import { usePlayer } from '../../stores/player';
import { useToasts } from '../../stores/toast';
import type { LyricsDoc } from '../../types/generated/LyricsDoc';
import { LyricsLines } from './LyricsLines';
import { LyricsToolbar } from './LyricsToolbar';
import styles from './Lyrics.module.css';
import { useLyrics } from './useLyrics';

/** `bare`: dentro de una vista que ya está teñida. `plain`: solo el texto, sin opciones ni fondo. */
export function LyricsPanel({ bare = false, plain = false }: { bare?: boolean; plain?: boolean }) {
  const t = useT();
  const report = useReport();
  const push = useToasts((s) => s.push);
  const track = usePlayer((s) => s.player.item?.track);
  const { doc, loading, set } = useLyrics(track);
  const tint = useTint(track?.coverUrl, 'panel');
  const [full, setFull] = useState(false);
  /** Ajuste hecho y aún sin guardar, por pista. */
  const [changed, setChanged] = useState<string | null>(null);
  const shift = (ms: number) => {
    if (!doc?.synced || !track) return;
    set({ ...doc, offsetMs: doc.offsetMs + ms });
    setChanged(track.id);
  };
  useEffect(() => {
    const keys = (event: KeyboardEvent) => {
      if ((event.target as Element).closest('input, textarea')) return;
      if (event.key === '[') shift(-100);
      if (event.key === ']') shift(100);
      if (event.key === 'Escape') setFull(false);
    };
    window.addEventListener('keydown', keys);
    return () => window.removeEventListener('keydown', keys);
  });
  if (!track) {
    const empty = <EmptyState text={t('lyrics.nothing')} />;
    return plain ? <div className={`${styles.panel} ${styles.bare} ${styles.plain}`}>{empty}</div> : empty;
  }

  const show = (action: Promise<LyricsDoc | null>, missing: boolean) =>
    void report(
      action.then((found) => {
        if (found) set(found);
        else if (missing) push('info', 'lyrics.notFound');
      }),
    );
  const save = () => {
    if (!doc) return;
    void report(lyrics.save(track, doc).then(() => setChanged(null)));
  };
  const drop = (event: DragEvent) => {
    event.preventDefault();
    const file = event.dataTransfer.files[0];
    if (file) show(lyrics.importBytes(track, file), false);
  };
  return (
    <div className={`${styles.panel} ${full ? styles.full : bare || plain ? styles.bare : ''} ${plain ? styles.plain : ''}`} {...(plain || (bare && !full) ? {} : tint)} onDragOver={(e) => e.preventDefault()} onDrop={drop}>
      {!plain && <LyricsToolbar
        synced={doc?.synced ?? false}
        offsetMs={doc?.offsetMs ?? 0}
        changed={changed === track.id}
        full={full}
        onOpen={() => show(lyrics.importFile(track), false)}
        onSearch={() => show(lyrics.search(track), true)}
        onShift={shift}
        onSave={save}
        onFull={() => setFull(!full)}
      />}
      {loading && <Skeleton shape="row" count={5} label={t('state.loading')} />}
      {!loading && !doc && <EmptyState text={t('lyrics.none')} />}
      {doc && <LyricsLines doc={doc} />}
    </div>
  );
}
