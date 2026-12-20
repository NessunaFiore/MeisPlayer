import type { Track } from '../../types/generated/Track';

export const VISIBLE = 4;

/** La carátula del frente y las que vienen detrás: primero la cola real, luego la biblioteca. */
export function pickStack(songs: Track[], current: Track | undefined, upcoming: Track[]): Track[] {
  const front = current ?? songs[0];
  if (!front) return [];
  const at = songs.findIndex((s) => s.id === front.id);
  const mine = new Set(songs.map((s) => s.id));
  const following = [...songs.slice(at + 1), ...songs.slice(0, Math.max(at, 0))];
  const stack = [front];
  for (const track of [...upcoming.filter((s) => mine.has(s.id)), ...following]) {
    if (stack.length === VISIBLE) break;
    if (!stack.some((s) => s.id === track.id)) stack.push(track);
  }
  return stack;
}
