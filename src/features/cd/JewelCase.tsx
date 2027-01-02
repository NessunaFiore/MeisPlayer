import { useEffect, useRef, useState } from 'react';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { useT } from '../../i18n';
import { useCdPrefs } from '../../stores/cdPrefs';
import { useToasts } from '../../stores/toast';
import { discTone } from '../../styles/disc';
import type { Track } from '../../types/generated/Track';
import { BackCover } from './BackCover';
import styles from './cd.module.css';
import type { Disc } from './discs';
import { Handling } from './scene/Handling';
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
  /** La tapa se abrió o se cerró del todo: cambia el sitio que ocupa. */
  onOpened: (opened: boolean) => void;
};

export function JewelCase({ disc, itemId, playing, open, near, onOpened, ...shelf }: Props) {
  const t = useT();
  const area = useRef<HTMLDivElement>(null);
  const handle = useRef<HTMLButtonElement>(null);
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
  const latest = useRef({ disc, near, playing, open, onOpened });
  latest.current = { disc, near, playing, open, onOpened };
  const lastItem = useRef(itemId);
  const look = `${disc.key}|${disc.title}|${disc.cover}`;

  useEffect(() => {
    const surface = canvas.current;
    if (!surface || !card.current || !shadow.current || !area.current || !handle.current) return;
    const scene = Scene.create(surface);
    setFlat(!scene);
    if (!scene) return;
    const onSide = (next: Side) => {
      const { disc: now } = latest.current;
      setSide(next);
      if (next === 'front') return;
      setPrinted(now);
      void made.prepare(now).then((art) => setTone(art.tone));
    };
    const told = { onSide, onOpened: (opened: boolean) => latest.current.onOpened(opened) };
    const made = new Stage(scene, { canvas: surface, card: card.current, shadow: shadow.current, center: CENTER }, told, latest.current.open);
    const handling = new Handling(made, area.current, handle.current);
    setStage(made);
    // Si la gráfica se reinicia, se vuelve a montar todo.
    const lost = (event: Event) => event.preventDefault();
    const back = () => setRestored((n) => n + 1);
    surface.addEventListener('webglcontextlost', lost);
    surface.addEventListener('webglcontextrestored', back);
    return () => {
      surface.removeEventListener('webglcontextlost', lost);
      surface.removeEventListener('webglcontextrestored', back);
      handling.dispose();
      made.dispose();
      latest.current.onOpened(false);
      setSide('front');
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

  // Nada en pantalla indica que la caja se abre: se cuenta una sola vez.
  useEffect(() => {
    const { hinted, hint } = useCdPrefs.getState();
    if (!stage || !open || hinted) return;
    hint();
    useToasts.getState().push('info', 'cd.handle');
  }, [stage, open]);

  const turn = () => {
    if (stage) {
      void stage.flip();
      return;
    }
    setPrinted(disc);
    setSide(side === 'front' ? 'back' : 'front');
  };
  const front = open && side === 'front';
  return (
    <div ref={area} className={styles.area}>
      <div ref={shadow} className={styles.shadow} />
      <canvas ref={canvas} className={styles.canvas} />
      {flat && front && <CoverImage src={disc.cover ?? undefined} tone={1} className={styles.flat} />}
      <button ref={handle} type="button" className={styles.handle} hidden={!open} aria-label={t('cd.handle')} onClick={stage ? undefined : turn} />
      <BackCover ref={card} disc={printed.key === disc.key ? disc : printed} tone={tone} shown={flat && open && side === 'back'} onTurn={turn} {...shelf} />
    </div>
  );
}
