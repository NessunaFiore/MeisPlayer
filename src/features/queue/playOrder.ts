import type { QueueItem } from '../../types/generated/QueueItem';
import type { QueueSnapshot } from '../../types/generated/QueueSnapshot';

/** La cola entera en el orden en que suena (también en aleatorio): lo escuchado, la actual y lo que sigue. */
export function playOrder({ items, currentItemId, playedIds, upcomingIds }: QueueSnapshot): QueueItem[] {
  const byId = new Map(items.map((item) => [item.itemId, item]));
  const current = currentItemId === null ? undefined : byId.get(currentItemId);
  if (!current) return items;
  const found = (ids: string[]) => ids.flatMap((id) => byId.get(id) ?? []);
  return [...found(playedIds), current, ...found(upcomingIds)];
}
