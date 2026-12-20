import { AArrowDown, AArrowUp, AlignCenter, AlignLeft, AlignRight, Contrast, FolderOpen, Globe, Maximize2, Minimize2, Minus, Plus, Save } from 'lucide-react';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { useT } from '../../i18n';
import { MAX_SIZE, MIN_SIZE, useLyricsPrefs, type Align } from '../../stores/lyricsPrefs';
import styles from './Lyrics.module.css';

const ALIGNS: Record<Align, { icon: typeof AlignLeft; next: Align }> = {
  left: { icon: AlignLeft, next: 'center' },
  center: { icon: AlignCenter, next: 'right' },
  right: { icon: AlignRight, next: 'left' },
};

type Props = {
  synced: boolean;
  offsetMs: number;
  changed: boolean;
  full: boolean;
  onOpen: () => void;
  onSearch: () => void;
  onShift: (ms: number) => void;
  onSave: () => void;
  onFull: () => void;
};

export function LyricsToolbar(props: Props) {
  const t = useT();
  const { size, align, dim, change } = useLyricsPrefs();
  const shown = `${props.offsetMs > 0 ? '+' : ''}${props.offsetMs} ms`;
  return (
    <div className={styles.toolbar}>
      <IconButton icon={FolderOpen} label={t('lyrics.open')} onClick={props.onOpen} />
      <IconButton icon={Globe} label={t('lyrics.search')} onClick={props.onSearch} />
      <IconButton icon={AArrowDown} label={t('lyrics.smaller')} onClick={() => change({ size: Math.max(MIN_SIZE, size - 2) })} />
      <IconButton icon={AArrowUp} label={t('lyrics.larger')} onClick={() => change({ size: Math.min(MAX_SIZE, size + 2) })} />
      <IconButton icon={ALIGNS[align].icon} label={t('lyrics.align')} onClick={() => change({ align: ALIGNS[align].next })} />
      <IconButton icon={Contrast} label={t('lyrics.dim')} active={dim} onClick={() => change({ dim: !dim })} />
      {props.synced && (
        <span className={styles.sync}>
          <IconButton icon={Minus} label={`${t('lyrics.later')} [`} onClick={() => props.onShift(-100)} />
          <span aria-live="polite">{shown}</span>
          <IconButton icon={Plus} label={`${t('lyrics.earlier')} ]`} onClick={() => props.onShift(100)} />
          <IconButton icon={Save} label={t('lyrics.save')} disabled={!props.changed} onClick={props.onSave} />
        </span>
      )}
      <IconButton icon={props.full ? Minimize2 : Maximize2} label={t('lyrics.fullscreen')} onClick={props.onFull} />
    </div>
  );
}
