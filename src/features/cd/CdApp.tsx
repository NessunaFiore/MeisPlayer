import { useMemo } from 'react';
import { Toaster } from '../../components/ui/Toast/Toaster';
import { useCdPrefs } from '../../stores/cdPrefs';
import { usePlayer } from '../../stores/player';
import { useLocalMusic } from '../skins/useLocalMusic';
import { useWindowSize } from '../skins/useWindowSize';
import { WindowKeys } from '../skins/WindowKeys';
import styles from './cd.module.css';
import { JewelCase } from './JewelCase';
import { useDiscs } from './useDiscs';
import { Walkman } from './Walkman';

/** Con la caja a la vista y con el walkman solo. */
const WHOLE = { width: 944, height: 556 };
const ALONE = { width: 511, height: 556 };
const KEYS_LEFT = 206;

/** La app como un walkman de CD. Solo reproduce la biblioteca local; de internet, solo la letra y Discord. */
export function CdApp() {
  const { list, current, playing, status, toggle, step } = useLocalMusic();
  const open = useCdPrefs((s) => s.open);
  const itemId = usePlayer((s) => s.player.item?.itemId ?? null);
  const { albums, lists, disc, put, beside, step: stepDisc } = useDiscs(list, current);
  const number = useMemo(() => (disc?.tracks.findIndex((t) => t.id === current?.id) ?? -1) + 1, [disc, current]);
  useWindowSize(open ? WHOLE : ALONE, WHOLE);

  return (
    <div className={styles.app} style={WHOLE} data-tauri-drag-region>
      <WindowKeys left={KEYS_LEFT} />
      <Walkman current={current} number={number} playing={playing} onToggle={toggle} onStep={step} onDisc={stepDisc} />
      {disc && (
        <JewelCase
          disc={disc}
          itemId={itemId}
          playing={playing || status === 'loading'}
          open={open}
          near={[beside(1), beside(-1)]}
          songs={list}
          albums={albums}
          lists={lists}
          current={current}
          onPut={put}
        />
      )}
      <Toaster />
    </div>
  );
}
