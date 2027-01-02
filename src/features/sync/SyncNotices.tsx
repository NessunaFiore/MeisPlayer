import { ConflictNotice } from './ConflictNotice';
import { ResumeOffer } from './ResumeOffer';
import styles from './notices.module.css';

/** What syncing has to say, out of the way of the rest. */
export function SyncNotices() {
  return (
    <div className={styles.stack}>
      <ConflictNotice />
      <ResumeOffer />
    </div>
  );
}
