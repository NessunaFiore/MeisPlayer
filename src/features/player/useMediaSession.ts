import { useEffect } from 'react';
import { player } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';

/** Teclas multimedia y panel de Windows: los gestiona WebView2 a partir de la sesión de medios. */
export function useMediaSession() {
  const track = usePlayer((s) => s.player.item?.track);
  const status = usePlayer((s) => s.player.status);

  useEffect(() => {
    if (!('mediaSession' in navigator)) return;
    const actions: [MediaSessionAction, MediaSessionActionHandler][] = [
      ['play', () => void player.toggle()],
      ['pause', () => void player.toggle()],
      ['previoustrack', () => void player.previous()],
      ['nexttrack', () => void player.next()],
      ['seekto', (details) => void player.seek(Math.round((details.seekTime ?? 0) * 1000))],
    ];
    for (const [action, handler] of actions) navigator.mediaSession.setActionHandler(action, handler);
    return () => actions.forEach(([action]) => navigator.mediaSession.setActionHandler(action, null));
  }, []);

  useEffect(() => {
    if (!('mediaSession' in navigator)) return;
    navigator.mediaSession.metadata = track
      ? new MediaMetadata({
          title: track.title,
          artist: track.artists.join(', '),
          album: track.album ?? '',
          artwork: track.coverUrl ? [{ src: track.coverUrl }] : [],
        })
      : null;
  }, [track]);

  useEffect(() => {
    if (!('mediaSession' in navigator)) return;
    navigator.mediaSession.playbackState = status === 'playing' || status === 'loading' ? 'playing' : track ? 'paused' : 'none';
  }, [status, track]);
}
