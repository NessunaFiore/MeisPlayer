import { LogIn, LogOut, RefreshCw, UserRound } from 'lucide-react';
import type { MouseEvent } from 'react';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { session } from '../../services/ipc/session';
import { useSession } from '../../services/queries/session';
import { useMenu } from '../../stores/menu';
import { AccountAvatar } from './AccountAvatar';
import styles from './account.module.css';

/** La foto de la esquina: renovar o cerrar la sesión. */
export function ProfileButton() {
  const t = useT();
  const report = useReport();
  const status = useSession().data;
  const openMenu = useMenu((s) => s.open);
  const open = (event: MouseEvent<HTMLButtonElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const login = () => void report(session.openLogin());
    openMenu(
      box.left,
      box.bottom,
      status?.connected
        ? [
            { label: t('account.renew'), icon: RefreshCw, run: login },
            { label: t('account.signOut'), icon: LogOut, run: () => void report(session.logout()) },
          ]
        : [{ label: t('account.signIn'), icon: LogIn, run: login }],
    );
  };
  return (
    <button type="button" className={styles.profile} aria-label={t('settings.account')} aria-haspopup="menu" onClick={open}>
      {status?.connected && status.photoUrl ? <AccountAvatar /> : <UserRound size={20} aria-hidden />}
    </button>
  );
}
