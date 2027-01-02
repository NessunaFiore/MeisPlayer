import { useQueryClient } from '@tanstack/react-query';
import { Button } from '../../components/ui/Button/Button';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { sync } from '../../services/ipc/sync';
import { useResumeOffer, useSyncEvents } from '../../services/queries/sync';
import styles from './ResumeOffer.module.css';

const clock = (ms: number) => {
  const seconds = Math.floor(ms / 1000);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
};

/** Offers to continue what another device was playing. It never starts by itself. */
export function ResumeOffer() {
  const t = useT();
  const report = useReport();
  const client = useQueryClient();
  useSyncEvents();
  const offer = useResumeOffer().data;
  if (!offer) return null;
  const answer = async (play: boolean) => {
    await report(sync.answer(play));
    await client.invalidateQueries({ queryKey: ['sync', 'offer'] });
  };
  return (
    <aside className={styles.card} role="status">
      <span className={styles.from}>{t('sync.resume', { name: offer.device })}</span>
      <strong className={styles.title}>{offer.title}</strong>
      <span className={styles.from}>{`${offer.artist} · ${clock(offer.positionMs)}`}</span>
      <div className={styles.actions}>
        <Button variant="primary" onClick={() => void answer(true)}>{t('sync.continue')}</Button>
        <Button onClick={() => void answer(false)}>{t('sync.dismiss')}</Button>
      </div>
    </aside>
  );
}
