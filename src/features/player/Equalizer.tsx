import { SlidersVertical } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { Slider } from '../../components/ui/Slider/Slider';
import { useT } from '../../i18n';
import { BANDS, MAX_GAIN, PRESETS, useEqualizer } from '../../stores/equalizer';
import styles from './Equalizer.module.css';

const names = Object.keys(PRESETS) as (keyof typeof PRESETS)[];
const hertz = (band: number) => (band < 1000 ? `${band} Hz` : `${band / 1000} kHz`);
const decibels = (gain: number) => `${gain > 0 ? '+' : ''}${gain} dB`;

/** Botón del reproductor con las bandas y los preajustes. */
export function Equalizer({ below }: { below: boolean }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const { gains, setGains } = useEqualizer();
  useEffect(() => {
    if (!open) return;
    const close = (event: KeyboardEvent) => event.key === 'Escape' && setOpen(false);
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [open]);
  return (
    <>
      <IconButton icon={SlidersVertical} label={t('player.equalizer')} active={open} onClick={() => setOpen(!open)} />
      {open && (
        <section className={styles.panel} data-below={below} aria-label={t('player.equalizer')}>
          <div className={styles.presets}>
            {names.map((name) => (
              <Button key={name} aria-pressed={PRESETS[name].join() === gains.join()} onClick={() => setGains(PRESETS[name])}>
                {t(`equalizer.${name}`)}
              </Button>
            ))}
          </div>
          {BANDS.map((band, index) => (
            <div key={band} className={styles.band}>
              <span>{hertz(band)}</span>
              <Slider
                thumb
                min={-MAX_GAIN}
                max={MAX_GAIN}
                step={1}
                value={gains[index] ?? 0}
                label={hertz(band)}
                formatValue={decibels}
                onChange={(value) => setGains(gains.map((old, at) => (at === index ? value : old)))}
              />
              <span>{decibels(gains[index] ?? 0)}</span>
            </div>
          ))}
        </section>
      )}
    </>
  );
}
