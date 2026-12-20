import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { useT } from '../../i18n';
import { useSession } from '../../services/queries/session';
import styles from './account.module.css';

/** Foto del canal de YouTube elegido; nada sin sesión o sin foto. */
export function AccountAvatar({ className = '' }: { className?: string }) {
  const t = useT();
  const status = useSession().data;
  if (!status?.connected || !status.photoUrl) return null;
  const name = status.accountName ?? 'YouTube';
  return (
    <span className={`${styles.avatar} ${className}`} title={t('account.connected', { name })}>
      <CoverImage key={status.photoUrl} src={status.photoUrl} round />
    </span>
  );
}
