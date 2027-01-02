import { useMemo, useState } from 'react';
import { Toaster } from '../../components/ui/Toast/Toaster';
import { useCdPrefs } from '../../stores/cdPrefs';
import { usePlayer } from '../../stores/player';
import { useLocalMusic } from '../skins/useLocalMusic';
import { useWindowSize } from '../skins/useWindowSize';
import { WindowKeys } from '../skins/WindowKeys';
import styles from './cd.module.css';
import { lastInShuffle } from './discEnd';
import { JewelCase } from './JewelCase';
import { useDiscs } from './useDiscs';
import { Walkman } from './Walkman';

/** Con la caja a la vista y con el walkman solo. */
const WHOLE = { width: 944, height: 556 };
/** Con la tapa abierta hacia un lado. */
const SPREAD = { width: 1180, height: 556 };
const ALONE = { width: 511, height: 556 };
/** Dentro del walkman, encima de su nombre. */
const KEYS = { left: 206, top: 88 };

/** La app como un walkman de CD. Solo reproduce la biblioteca local; de internet, solo la letra y Discord. */
export function CdApp() {
  const { list, current, playing, status, toggle, step } = useLocalMusic();
  const open = useCdPrefs((s) => s.open);
  const [opened, setOpened] = useState(false);
  const itemId = usePlayer((s) => s.player.item?.itemId ?? null);
  const { albums, lists, disc, put, surprise, beside, step: stepDisc } = useDiscs(list, current);
  const number = useMemo(() => (disc?.tracks.findIndex((t) => t.id === current?.id) ?? -1) + 1, [disc, current]);
  const skip = (by: 1 | -1) => (by > 0 && lastInShuffle(usePlayer.getState().queue) ? surprise() : step(by));
  useWindowSize(open ? (opened ? SPREAD : WHOLE) : ALONE, WHOLE);

  return (
    <div className={styles.app} style={SPREAD} data-drag>
      <WindowKeys at={KEYS} />
      <Walkman current={current} number={number} playing={playing} onToggle={toggle} onStep={skip} onDisc={stepDisc} />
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
          onOpened={setOpened}
        />
      )}
      <Toaster />
    </div>
  );
}
