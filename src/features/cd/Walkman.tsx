import { useEffect, useRef, useState, type ButtonHTMLAttributes, type CSSProperties, type ReactNode } from 'react';
import { useT } from '../../i18n';
import { player, queue } from '../../services/ipc/player';
import { useCdPrefs } from '../../stores/cdPrefs';
import { usePlayer } from '../../stores/player';
import { useToasts } from '../../stores/toast';
import type { Track } from '../../types/generated/Track';
import { bodyOf } from './bodies';
import { Screen, SHOWS } from './Screen';
import { useHold } from './useHold';
import styles from './walkman.module.css';

const VOLUME_STEP = 0.05;
const MODES = [
  { repeat: 'off', shuffle: false, label: 'player.repeat.off' },
  { repeat: 'all', shuffle: false, label: 'player.repeat.all' },
  { repeat: 'one', shuffle: false, label: 'player.repeat.one' },
  { repeat: 'off', shuffle: true, label: 'player.shuffle' },
] as const;

type Spot = { at: [left: number, top: number, width: number, height: number]; round: string };

/** Una tecla es un trozo de la foto del walkman: al pulsarla se hunde. */
function Key({ at: [left, top, width, height], round, label, children, ...rest }: Spot & { label: string; children?: ReactNode } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      className={styles.key}
      style={{ left, top, width, height, borderRadius: round, backgroundPosition: `${-left}px ${-top}px` }}
      aria-label={label}
      title={label}
      {...rest}
    >
      {children}
    </button>
  );
}

type Props = { current: Track | undefined; number: number; playing: boolean; onToggle: () => void; onStep: (by: 1 | -1) => void; onDisc: (by: 1 | -1) => void };

export function Walkman({ current, number, playing, onToggle, onStep, onDisc }: Props) {
  const t = useT();
  const push = useToasts((s) => s.push);
  const { body, open, nextBody, toggleCase } = useCdPrefs();
  const [shows, setShows] = useState(0);
  const [loud, setLoud] = useState(false);
  const quiet = useRef<number>(undefined);
  useEffect(() => () => window.clearTimeout(quiet.current), []);
  const back = useHold(-1, () => onStep(-1));
  const ahead = useHold(1, () => onStep(1));
  const look = bodyOf(body);

  const stop = async () => {
    if (playing) await player.toggle();
    await player.seek(0);
  };
  const changeMode = () => {
    const { shuffle, repeat } = usePlayer.getState().queue;
    const now = MODES.findIndex((m) => m.shuffle === shuffle && (shuffle || m.repeat === repeat));
    const next = MODES[(now + 1) % MODES.length] ?? MODES[0];
    void queue.setShuffle(next.shuffle);
    void queue.setRepeat(next.repeat);
    push('info', next.label);
  };
  const turnVolume = (by: 1 | -1) => {
    void player.setVolume(Math.min(1, Math.max(0, usePlayer.getState().player.volume + by * VOLUME_STEP)));
    setLoud(true);
    window.clearTimeout(quiet.current);
    quiet.current = window.setTimeout(() => setLoud(false), 1200);
  };

  const signs: [left: number, top: number, text: string, plate?: boolean][] = [
    [216, 221, t('cd.case'), true], [262, 221, t('cd.stop'), true], [75, 312, t('cd.screen')], [119, 312, t('cd.mode')],
    [163, 312, t('cd.color')], [213, 311, '−'], [240, 312, 'Vol'], [267, 311, '+'],
  ];
  return (
    <section className={styles.walkman} data-dark={look.dark} style={{ '--body': `url(${look.url})` } as CSSProperties}>
      <img src={look.url} alt="" draggable={false} data-tauri-drag-region />
      <span className={styles.brand}>MeisPlayer</span>
      <span className={styles.model}>Disc</span>
      <Screen current={current} number={number} shows={SHOWS[shows] ?? 'title'} lit={playing} loud={loud} />
      <Key at={[334, 228, 34, 34]} round="50%" label={t(playing ? 'player.pause' : 'player.play')} onClick={onToggle} />
      <Key at={[311, 232, 22, 26]} round="40%" label={t('player.previous')} {...back} />
      <Key at={[369, 232, 22, 26]} round="40%" label={t('player.next')} {...ahead} />
      <Key at={[330, 203, 42, 22]} round="45%" label={t('cd.next')} onClick={() => onDisc(1)}><b>CD ▲</b></Key>
      <Key at={[330, 263, 42, 22]} round="45%" label={t('cd.previous')} onClick={() => onDisc(-1)}><b>CD ▼</b></Key>
      <Key at={[203, 236, 25, 25]} round="50%" label={t('cd.caseToggle')} aria-pressed={open} onClick={toggleCase} />
      <Key at={[249, 236, 25, 25]} round="50%" label={t('cd.stop')} onClick={() => void stop()} />
      <Key at={[61, 293, 27, 14]} round="7px" label={t('cd.screenChange')} onClick={() => setShows((now) => (now + 1) % SHOWS.length)} />
      <Key at={[106, 293, 26, 14]} round="7px" label={t('cd.modeChange')} onClick={changeMode} />
      <Key at={[151, 293, 25, 14]} round="7px" label={t('cd.colorChange')} onClick={nextBody} />
      <Key at={[196, 290, 34, 17]} round="8px 0 0 8px" label={t('cd.quieter')} onClick={() => turnVolume(-1)} />
      <Key at={[250, 290, 34, 17]} round="0 8px 8px 0" label={t('cd.louder')} onClick={() => turnVolume(1)} />
      {signs.map(([left, top, text, plate]) => (
        <span key={`${left}`} className={styles.sign} data-plate={plate} style={{ left, top }} aria-hidden>{text}</span>
      ))}
    </section>
  );
}
