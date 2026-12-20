import { useEffect, useState } from 'react';
import { dominantColor } from './dominant';

const SIDE = 32;

export function useCoverColor(cover: string | null): string | null {
  const [found, setFound] = useState<{ cover: string; color: string | null }>();
  useEffect(() => {
    if (!cover) return;
    const image = new Image();
    image.crossOrigin = 'anonymous';
    image.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = SIDE;
      const context = canvas.getContext('2d', { willReadFrequently: true });
      if (!context) return;
      context.drawImage(image, 0, 0, SIDE, SIDE);
      setFound({ cover, color: dominantColor(context.getImageData(0, 0, SIDE, SIDE).data) });
    };
    image.src = cover;
    return () => {
      image.onload = null;
    };
  }, [cover]);
  return found && found.cover === cover ? found.color : null;
}
