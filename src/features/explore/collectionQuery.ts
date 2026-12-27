import { explore } from '../../services/ipc/explore';
import type { Collection } from '../../types/generated/Collection';

export const collectionQuery = (collection: Collection) => ({
  queryKey: ['explore', 'collection', collection.id, collection.params],
  queryFn: () => explore.browse(collection),
  retry: 1,
});
