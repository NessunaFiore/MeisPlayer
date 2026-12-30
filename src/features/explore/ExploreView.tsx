import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { Button } from '../../components/ui/Button/Button';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { useReport } from '../../hooks/useReport';
import { AccountAvatar } from '../account/AccountAvatar';
import { useT } from '../../i18n';
import { explore } from '../../services/ipc/explore';
import { session } from '../../services/ipc/session';
import { useSession } from '../../services/queries/session';
import { useUi } from '../../stores/ui';
import styles from '../view.module.css';
import { ViewHeader } from '../ViewHeader';
import { CollectionView } from './CollectionView';
import own from './explore.module.css';
import { HomeSkeleton } from './ExploreSkeletons';
import { SectionRow } from './SectionRow';
import { WrappedLinkBanner } from './WrappedLinkBanner';

const FRESH_MS = 10 * 60_000;

function Home() {
  const t = useT();
  const report = useReport();
  const status = useSession().data;
  const home = useQuery({
    queryKey: ['explore', 'home'],
    queryFn: explore.home,
    select: (page) => page.sections,
    staleTime: FRESH_MS,
    retry: 1,
  });
  return (
    <div className={styles.view}>
      {status?.connected && status.accountName && (
        <div className={own.welcome}>
          <AccountAvatar className={own.avatar} />
          <p>{t('account.welcome', { name: status.accountName })}</p>
        </div>
      )}
      <div className={styles.head}>
        <ViewHeader title="nav.explore" />
        <Button onClick={() => void home.refetch()}>
          <RefreshCw size={16} aria-hidden />
          {t('explore.refresh')}
        </Button>
      </div>
      {status?.expired && (
        <div className={own.banner} role="alert">
          <span>{t('account.expired')}</span>
          <Button onClick={() => void report(session.openLogin())}>{t('account.renew')}</Button>
        </div>
      )}
      <WrappedLinkBanner />
      <QueryView query={home} skeleton={<HomeSkeleton />}>
        {(sections) => (
          <div className={own.scroll}>
            {sections.map((section, index) => (
              <SectionRow key={index} section={section} />
            ))}
          </div>
        )}
      </QueryView>
    </div>
  );
}

export function ExploreView() {
  const collection = useUi((s) => s.opened.at(-1));
  if (!collection) return <Home />;
  return <CollectionView key={collection.id + (collection.params ?? '')} collection={collection} />;
}
