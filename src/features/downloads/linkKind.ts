import type { MessageKey } from '../../i18n/keys';

/** Qué se está buscando, según el enlace. Una radio de YouTube solo aporta la canción señalada. */
export function searchingKey(link: string): MessageKey {
  if (/[/:]album[/:]|[?&]list=OLAK5uy/.test(link)) return 'downloads.findingAlbum';
  const radio = /[?&](list=RD|start_radio=1)/.test(link);
  if (/[/:]playlist[/:]/.test(link) || (/[?&]list=/.test(link) && !radio)) return 'downloads.findingPlaylist';
  return 'downloads.findingTrack';
}
