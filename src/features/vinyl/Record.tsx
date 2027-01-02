import deckUrl from '../../assets/vinyl/deck.webp';
import discUrl from '../../assets/vinyl/disc.webp';
import { coverSource } from '../../services/covers';
import styles from './deck.module.css';
import { place } from './layout';
import { DiscTint } from './DiscTint';
import { useSpin } from './useSpin';

type Props = { index: number; cover: string | null; title: string; artist: string; playing: boolean };

/** Caja y disco originales; la etiqueta toma la portada de la canción. */
export function Record({ index, cover, title, artist, playing }: Props) {
  const angle = useSpin(index);
  return (
    <>
      <img className={styles.layer} style={place(172, 23, 976, 786)} src={deckUrl} alt="" draggable={false} data-drag />
      {/* El giro por canción va fuera; el continuo, dentro, para que no se pisen. */}
      <div className={`${styles.layer} ${styles.turn}`} style={{ ...place(66, 16, 788, 788), transform: `rotate(${angle}deg)` }}>
        <div className={styles.spin} data-playing={playing}>
          <img className={styles.disc} src={discUrl} alt="" draggable={false} data-drag />
          <DiscTint cover={cover} />
          {cover && <img className={styles.label} src={coverSource(cover)} alt="" draggable={false} />}
        </div>
      </div>
      <span className={styles.spindle} style={place(446, 396, 28, 28)} aria-hidden />
      {title && (
        <div className={styles.info} style={place(340, 452, 240, 76)}>
          <strong>{title}</strong>
          <small>{artist}</small>
        </div>
      )}
    </>
  );
}
