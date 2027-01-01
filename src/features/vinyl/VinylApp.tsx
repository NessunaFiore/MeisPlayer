import { Toaster } from '../../components/ui/Toast/Toaster';
import { useLocalMusic } from '../skins/useLocalMusic';
import { useWindowSize } from '../skins/useWindowSize';
import { WindowKeys } from '../skins/WindowKeys';
import { Catalog } from './Catalog';
import { DeckControls } from './DeckControls';
import { DeckKnobs } from './DeckKnobs';
import deck from './deck.module.css';
import { CATALOG_WIDTH, INSERT_HEIGHT, KEYS_HEIGHT, KEYS_LEFT, STAGE_PX } from './layout';
import { Record } from './Record';
import { usePanel } from './usePanel';
import { useVinylSounds } from './useVinylSounds';

const FIRST = { width: STAGE_PX.width, height: STAGE_PX.height + KEYS_HEIGHT };

/** La app entera como tocadiscos. Solo reproduce la biblioteca local; de internet, solo la letra y Discord. */
export function VinylApp() {
  const { list, index, current, mine, playing, status, toggle, step } = useLocalMusic();
  const discs = usePanel(1200);
  const sheet = usePanel(480);
  const shelf = discs.mounted || sheet.mounted;
  const height = (discs.mounted && sheet.mounted ? INSERT_HEIGHT : STAGE_PX.height) + KEYS_HEIGHT;
  useVinylSounds(status, mine);
  useWindowSize({ width: STAGE_PX.width + (shelf ? CATALOG_WIDTH : 0), height }, FIRST);

  return (
    <div className={deck.app} style={{ height, paddingTop: KEYS_HEIGHT }}>
      <WindowKeys left={KEYS_LEFT} />
      <main className={deck.stage} style={STAGE_PX}>
        <Record index={Math.max(index, 0)} cover={current?.coverUrl ?? null} title={current?.title ?? ''} artist={current?.artists.join(', ') ?? ''} playing={playing} />
        <DeckControls
          discs={discs.open}
          onDiscs={discs.toggle}
          songs={sheet.open}
          onSongs={sheet.toggle}
          playing={playing}
          mine={mine}
          onToggle={toggle}
          onStep={step}
        />
        <DeckKnobs />
      </main>
      {shelf && <Catalog songs={list} current={current} discs={discs} sheet={sheet} />}
      <Toaster />
    </div>
  );
}
