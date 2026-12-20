import deckUrl from '../../assets/vinyl/deck.webp';
import discUrl from '../../assets/vinyl/disc.webp';
import styles from './CustomThemes.module.css';

/** El mismo tocadiscos de la apariencia, en pequeño y con las mismas proporciones. */
export function TurntableThumb() {
  return (
    <span className={styles.thumb} aria-hidden>
      <img className={styles.deck} src={deckUrl} alt="" draggable={false} />
      <img className={styles.disc} src={discUrl} alt="" draggable={false} />
      <span className={styles.label} />
    </span>
  );
}
