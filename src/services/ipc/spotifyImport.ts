import type { ImportResult } from '../../types/generated/ImportResult';
import type { SpotifyPlaylist } from '../../types/generated/SpotifyPlaylist';
import { call } from './invoke';

export const spotifyImport = {
  playlists: () => call<SpotifyPlaylist[]>('spotify_playlists'),
  import: (id: string, name: string, coverUrl: string | null = null) =>
    call<ImportResult>('spotify_import', { id, name, coverUrl }),
};
