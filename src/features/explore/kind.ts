import type { Collection } from '../../types/generated/Collection';

/** Nombres con los que YouTube Music empieza a veces el subtítulo, en los cuatro idiomas. */
const NAMES = /^(álbum|album|single|sencillo|singolo|ep|playlist|lista|lista de reproducción|mix|artista|artist|audiolibro|audiobook)$/i;

function withoutKind(subtitle: string): string {
  const [first = '', ...others] = subtitle.split(' • ');
  return NAMES.test(first.trim()) ? others.join(' • ') : subtitle;
}

/** Cada tipo se reconoce solo por su forma: un disco tras los álbumes, portadas apiladas en las listas. */
export function look({ kind, subtitle }: Collection): { shape?: 'disc' | 'stack'; subtitle: string } {
  switch (kind) {
    case 'album':
      return { shape: 'disc', subtitle: withoutKind(subtitle) };
    case 'playlist':
    case 'mix':
      return { shape: 'stack', subtitle: withoutKind(subtitle) };
    case 'artist':
    case 'search':
      return { subtitle: '' };
    case 'mood':
      return { subtitle };
  }
}
