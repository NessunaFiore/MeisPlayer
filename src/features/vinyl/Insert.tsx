import { useState, type CSSProperties } from 'react';
import { Tabs } from '../../components/ui/Tabs/Tabs';
import { useCoverColor } from '../../hooks/useCoverColor';
import { useT } from '../../i18n';
import { usePlayer } from '../../stores/player';
import { luminance } from '../../styles/palette';
import type { Track } from '../../types/generated/Track';
import { LyricsPanel } from '../lyrics/LyricsPanel';
import styles from './insert.module.css';
import { LibraryRows } from './LibraryRows';
import { Playing } from './Playing';

type Tab = 'playing' | 'library' | 'lyrics';

/** `cover`: la carátula de la que toma el color. `alone`: sin discos encima. */
type Props = { songs: Track[]; cover: Track | undefined; current: Track | undefined; alone: boolean; closing: boolean; onClosed: () => void };

/** La hoja que viene dentro de la funda, con el color de la portada. */
export function Insert({ songs, cover, current, alone, closing, onClosed }: Props) {
  const t = useT();
  const empty = usePlayer((s) => s.queue.items.length === 0);
  const [tab, setTab] = useState<Tab>(empty ? 'library' : 'playing');
  const color = useCoverColor(cover?.coverUrl ?? null);
  const tint = color ? ({ '--insert-bg': color, '--insert-fg': luminance(color) > 0.4 ? 'var(--color-record)' : 'var(--color-record-text)' } as CSSProperties) : undefined;
  return (
    <section
      className={closing ? `${styles.insert} ${styles.closing}` : styles.insert}
      style={tint}
      data-alone={alone}
      aria-label={t('library.songs')}
      onAnimationEnd={(e) => closing && e.target === e.currentTarget && onClosed()}
    >
      <Tabs
        value={tab}
        onChange={setTab}
        tabs={[
          { id: 'playing', label: t('vinyl.playing') },
          { id: 'library', label: t('nav.library') },
          { id: 'lyrics', label: t('player.lyrics') },
        ]}
      />
      {tab === 'playing' && <Playing />}
      {tab === 'library' && <LibraryRows songs={songs} current={current} />}
      {tab === 'lyrics' && <LyricsPanel plain />}
    </section>
  );
}
