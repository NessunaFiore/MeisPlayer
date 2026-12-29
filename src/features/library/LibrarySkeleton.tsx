import { GridSkeleton, TableSkeleton } from '../../components/ui/Skeleton/Skeleton';
import own from '../explore/explore.module.css';
import { SongsBar } from './SongsBar';

export function LibrarySkeleton({ tab }: { tab: 'songs' | 'albums' | 'artists' }) {
  if (tab === 'songs') {
    return (
      <>
        <SongsBar />
        <TableSkeleton numbered digits={3} />
      </>
    );
  }
  return (
    <div className={own.scroll}>
      <GridSkeleton round={tab === 'artists'} />
    </div>
  );
}
