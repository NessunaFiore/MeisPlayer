import { useEffect, useRef, useState } from 'react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { useT } from '../../i18n';
import { discTone } from '../../styles/disc';
import type { Track } from '../../types/generated/Track';
import { BackCover } from './BackCover';
import styles from './cd.module.css';
import type { Disc } from './discs';
import { Scene } from './scene/Scene';
import { Stage, type Side } from './scene/Stage';

/** Centro de la caja dentro de la ventana. */
const CENTER = { x: 730, y: 257 };

type Props = {
  disc: Disc;
  /** La canción puesta: al cambiar, la caja se abre y sale el disco. */
  itemId: string | null;
  playing: boolean;
  open: boolean;
  /** Los discos de al lado, para tener lista su portada. */
  near: (Disc | undefined)[];
  songs: Track[];
  albums: Disc[];
  lists: Disc[];
  current: Track | undefined;
  onPut: (disc: Disc, index?: number) => void;
};

export function JewelCase({ disc, itemId, playing, open, near, ...shelf }: Props) {
  const t = useT();
  const canvas = useRef<HTMLCanvasElement>(null);
  const card = useRef<HTMLDivElement>(null);
  const shadow = useRef<HTMLDivElement>(null);
  const [stage, setStage] = useState<Stage | null>(null);
  const [flat, setFlat] = useState(false);
  const [restored, setRestored] = useState(0);
  const [side, setSide] = useState<Side>('front');
  /** Lo impreso detrás no cambia hasta volver a girar la caja. */
  const [printed, setPrinted] = useState(disc);
  const [tone, setTone] = useState(() => discTone(null));
  const latest = useRef({ disc, near, playing, open });
  latest.current = { disc, near, playing, open };
  const lastItem = useRef(itemId);
  const look = `${disc.key}|${disc.title}|${disc.cover}`;

  useEffect(() => {
    const surface = canvas.current;
    if (!surface || !card.current || !shadow.current) return;
    const scene = Scene.create(surface);
    setFlat(!scene);
    if (!scene) return;
    const made = new Stage(scene, { canvas: surface, card: card.current, shadow: shadow.current, center: CENTER }, setSide, latest.current.open);
    setStage(made);
    // Si la gráfica se reinicia, se vuelve a montar todo.
    const lost = (event: Event) => event.preventDefault();
    const back = () => setRestored((n) => n + 1);
    surface.addEventListener('webglcontextlost', lost);
    surface.addEventListener('webglcontextrestored', back);
    return () => {
      surface.removeEventListener('webglcontextlost', lost);
      surface.removeEventListener('webglcontextrestored', back);
      made.dispose();
      setStage(null);
    };
  }, [restored]);

  useEffect(() => {
    if (!stage) return;
    const now = latest.current;
    const changed = lastItem.current !== itemId;
    lastItem.current = itemId;
    void (changed && now.playing ? stage.play(now.disc) : stage.place(now.disc)).then(() => {
      now.near.forEach((other) => other && void stage.prepare(other));
    });
  }, [stage, itemId, look]);

  useEffect(() => void stage?.setOpen(open, latest.current.disc), [stage, open]);

  const turn = (next: Side) => {
    if (next === 'back') setPrinted(disc);
    if (!stage) {
      setSide(next);
      return;
    }
    if (next === 'back') void stage.prepare(disc).then((art) => setTone(art.tone));
    void stage.turn(next, disc);
  };
  const front = open && side === 'front';
  return (
    <>
      <div ref={shadow} className={styles.shadow} />
      <canvas ref={canvas} className={styles.canvas} />
      {flat && front && <CoverImage src={disc.cover ?? undefined} tone={1} className={styles.flat} />}
      {front && <button type="button" className={styles.hit} aria-label={t('cd.songs')} title={t('cd.songs')} onClick={() => turn('back')} />}
      <BackCover ref={card} disc={printed.key === disc.key ? disc : printed} tone={tone} shown={flat && open && side === 'back'} onTurn={() => turn('front')} {...shelf} />
    </>
  );
}
