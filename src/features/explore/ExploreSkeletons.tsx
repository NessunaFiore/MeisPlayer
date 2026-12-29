import { CarouselSkeleton, TableSkeleton, TextLine } from '../../components/ui/Skeleton/Skeleton';
import artist from './artist.module.css';
import own from './explore.module.css';

/** Primero los artistas, en redondo, y después las demás filas. */
export function HomeSkeleton() {
  return (
    <div className={own.scroll}>
      <CarouselSkeleton round single />
      <CarouselSkeleton />
      <CarouselSkeleton />
    </div>
  );
}

export function RowsSkeleton() {
  return (
    <div className={own.scroll}>
      <CarouselSkeleton />
      <CarouselSkeleton />
      <CarouselSkeleton />
    </div>
  );
}

/** Artistas, listas y, al final, las canciones. */
export function SearchSkeleton() {
  return (
    <>
      <CarouselSkeleton round />
      <CarouselSkeleton />
      <TableSkeleton flow rows={8} />
    </>
  );
}

export function BiographySkeleton() {
  return (
    <div className={artist.bio} style={{ width: '100%' }} aria-hidden>
      <div style={{ width: '100%' }}>
        <TextLine width="100%" />
        <TextLine width="80%" />
      </div>
      <TextLine width="64px" />
    </div>
  );
}

export function WorksSkeleton() {
  return (
    <>
      <section>
        <h2 className={own.heading}><TextLine width="240px" /></h2>
        <TableSkeleton flow numbered rows={10} />
      </section>
      <CarouselSkeleton />
    </>
  );
}
