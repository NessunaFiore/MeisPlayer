import { PartyPopper } from 'lucide-react';
import { useState } from 'react';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { useT } from '../../i18n';
import { useOnline } from '../../services/queries/online';
import { useParty } from '../../services/queries/party';
import { PartyPanel } from './PartyPanel';

/** Abre y cierra el panel; la party sigue aunque el panel esté cerrado. */
export function PartyButton({ below }: { below: boolean }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const status = useParty().data;
  const room = useOnline().data;
  return (
    <>
      <IconButton icon={PartyPopper} label={t('party.title')} active={open || Boolean(status?.url ?? room?.code)} onClick={() => setOpen(!open)} />
      {open && status && room && <PartyPanel status={status} online={room} below={below} onClose={() => setOpen(false)} />}
    </>
  );
}
