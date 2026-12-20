import { Check } from 'lucide-react';
import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { useReport } from '../../hooks/useReport';
import { session } from '../../services/ipc/session';
import type { Profile } from '../../types/generated/Profile';
import styles from './account.module.css';

export function ProfileList({ profiles, current }: { profiles: Profile[]; current: string | null }) {
  const report = useReport();
  const [busy, setBusy] = useState(false);
  const choose = async (id: string) => {
    setBusy(true);
    await report(session.selectProfile(id));
    setBusy(false);
  };
  return (
    <div className={styles.profiles}>
      {profiles.map((profile) => (
        <Button key={profile.id} disabled={busy} onClick={() => void choose(profile.id)}>
          <CoverImage src={profile.photoUrl ?? undefined} round className={styles.photo} />
          <span className={styles.name}>
            {profile.name}
            <small>{profile.byline}</small>
          </span>
          {profile.name === current && <Check size={16} aria-hidden />}
        </Button>
      ))}
    </div>
  );
}
