import { useQuery } from '@tanstack/react-query';
import { Dialog } from '../../components/ui/Dialog/Dialog';
import { useT } from '../../i18n';
import { session } from '../../services/ipc/session';
import { useSession } from '../../services/queries/session';
import { ProfileList } from './ProfileList';

/** Tras iniciar sesión, si la cuenta tiene varios canales, pregunta cuál usar. */
export function ProfilePrompt() {
  const t = useT();
  const status = useSession().data;
  const pending = !!status?.connected && !status.profileChosen && !status.expired;
  const profiles = useQuery({ queryKey: ['profiles'], queryFn: session.profiles, enabled: pending, retry: 1 });
  if (!pending || (profiles.data?.length ?? 0) < 2) return null;
  return (
    <Dialog title={t('account.chooseProfile')}>
      <ProfileList profiles={profiles.data ?? []} current={null} />
    </Dialog>
  );
}
