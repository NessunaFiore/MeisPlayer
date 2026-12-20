import { useState } from 'react';
import type { Track } from '../../types/generated/Track';

/** Hojear la biblioteca sin reproducir; al cambiar lo que suena se vuelve a ello. */
export function useBrowse(songs: Track[], current: Track | undefined) {
  const [state, setState] = useState({ playing: current?.id, id: current?.id });
  if (state.playing !== current?.id) setState({ playing: current?.id, id: current?.id });
  const front = songs.find((s) => s.id === state.id) ?? current ?? songs[0];
  const step = (by: number) => {
    if (!front) return;
    const at = songs.findIndex((s) => s.id === front.id);
    const next = songs[(at + by + songs.length) % songs.length];
    setState({ playing: current?.id, id: next?.id });
  };
  return { front, step };
}
