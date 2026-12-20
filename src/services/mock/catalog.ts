/** Catálogo de ejemplo tipado; las fases siguientes lo sustituyen por datos reales. */
import type { Track } from '../../types/generated/Track';

export type MockCard = { id: string; title: string; subtitle: string; tone: number };

const TITLES = ['Luz de abril', 'Marea baja', 'Ciudad dormida', 'Hilo rojo', 'Cartas al norte', 'Segundo invierno'];
const ARTISTS = ['Ana Rivel', 'Los Faros', 'Niko Vale', 'Cuarteto Sal', 'Mar Ibáñez'];
const ALBUMS = ['Orillas', 'Planos', 'Vuelta', 'Almendro'];

const at = (list: string[], index: number) => list[index % list.length] ?? '';

export const tracks: Track[] = Array.from({ length: 3000 }, (_, i) => ({
  id: `demo:${i}`,
  ref: { kind: 'local', path: '' },
  title: `${at(TITLES, i)} ${i + 1}`,
  artists: [at(ARTISTS, i * 7)],
  album: at(ALBUMS, i * 3),
  durationMs: 150_000 + ((i * 7919) % 120_000),
  coverUrl: null,
  coverKey: null,
}));

const cards = (prefix: string, names: string[], subtitles: string[]): MockCard[] =>
  Array.from({ length: 10 }, (_, i) => ({
    id: `${prefix}:${i}`,
    title: at(names, i),
    subtitle: at(subtitles, i),
    tone: (i % 4) + 1,
  }));

export const albumCards = cards('album', ALBUMS, ARTISTS);
export const artistCards = cards('artist', ARTISTS, ALBUMS);
