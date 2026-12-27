import { useOnline } from '../../services/queries/online';
import { useParty } from '../../services/queries/party';
import { OnlineQueue } from '../party/OnlineQueue';
import { LocalQueue } from './LocalQueue';

/** La cola, igual en el panel lateral y en el de la party: en una sala online es la de todos. */
export function QueuePanel() {
  const room = useOnline().data?.room;
  const party = useParty().data;
  return room ? <OnlineQueue room={room} /> : <LocalQueue by={party?.url ? party.by : undefined} />;
}
