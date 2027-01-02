import { useEffect, useState } from 'react';
import { coverSource } from '../services/covers';
import { dominantColor } from './dominant';

const SIDE = 32;
const known = new Map<string, string | null>();

/** La misma portada en pequeño: para saber su color basta con eso. */
export function thumbnail(cover: string): string {
  return /googleusercontent\.com|ggpht\.com/.test(cover) ? cover.replace(/=w\d+-h\d+/, '=w60-h60') : cover;
}

function read(cover: string, done: (color: string | null) => void): () => void {
  const image = new Image();
  image.crossOrigin = 'anonymous';
  image.onload = () => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = SIDE;
    const context = canvas.getContext('2d', { willReadFrequently: true });
    if (!context) return;
    context.drawImage(image, 0, 0, SIDE, SIDE);
    done(dominantColor(context.getImageData(0, 0, SIDE, SIDE).data));
  };
  image.onerror = () => done(null);
  image.src = coverSource(cover);
  return () => {
    image.onload = image.onerror = null;
  };
}

/** Color de la portada. Mientras se calcula el de una nueva, sigue el anterior: así no hay parpadeo al cambiar. */
export function useCoverColor(cover: string | null): string | null {
  const [shown, setShown] = useState<string | null>(null);
  const [, setLoaded] = useState<string>();
  const color = cover ? known.get(cover) : null;
  if (color !== undefined && color !== shown) setShown(color);
  useEffect(() => {
    if (!cover || known.has(cover)) return;
    return read(cover, (found) => {
      known.set(cover, found);
      setLoaded(cover);
    });
  }, [cover]);
  return color === undefined ? shown : color;
}
