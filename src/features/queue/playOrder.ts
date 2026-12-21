import type { QueueItem } from '../../types/generated/QueueItem';
import type { QueueSnapshot } from '../../types/generated/QueueSnapshot';

/** Lo que se ve en la cola: la que suena y, después, las que siguen de verdad (también en aleatorio). */
export function playOrder({ items, currentItemId, upcomingIds }: QueueSnapshot): QueueItem[] {
  const byId = new Map(items.map((item) => [item.itemId, item]));
  const current = currentItemId === null ? undefined : byId.get(currentItemId);
  if (!current) return items;
  return [current, ...upcomingIds.flatMap((id) => byId.get(id) ?? [])];
}
