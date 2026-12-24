import { call } from './invoke';

export const artists = {
  /** Nombre del artista -> dirección de su foto guardada. */
  photos: () => call<Record<string, string>>('artist_photos'),
};
