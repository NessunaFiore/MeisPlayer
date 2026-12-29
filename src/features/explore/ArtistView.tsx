import { useQuery } from '@tanstack/react-query';
import { useEffect } from 'react';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { useUi } from '../../stores/ui';
import type { Collection } from '../../types/generated/Collection';
import type { Section } from '../../types/generated/Section';
import styles from '../view.module.css';
import { ArtistHero } from './ArtistHero';
import { Biography } from './Biography';
import { collectionQuery } from './collectionQuery';
import own from './explore.module.css';
import { sameImage } from './sameImage';
import { BiographySkeleton, WorksSkeleton } from './ExploreSkeletons';
import { SectionRow } from './SectionRow';
import { SongTable } from './SongTable';
import { tracksOf } from './tracksOf';

/** Las canciones van en tabla y sus discos, en carruseles. */
function Works({ sections }: { sections: Section[] }) {
  const t = useT();
  const [first] = sections;
  const songs = first ? tracksOf(first) : [];
  const top = !!first && songs.length === first.items.length;
  return (
    <>
      {top && (
        <section>
          <h2 className={own.heading}>{t('explore.topSongs')}</h2>
          <SongTable rows={songs} top />
        </section>
      )}
      {sections.slice(top ? 1 : 0).map((section, index) => (
        <SectionRow key={index} section={section} />
      ))}
    </>
  );
}

export function ArtistView({ collection }: { collection: Collection }) {
  const { back, navigate, setQuery } = useUi();
  const options = collectionQuery(collection);
  const { data: page, isPending } = useQuery(options);
  const sections = useQuery({ ...options, select: (data) => data.sections });
  // Sin una página con ese nombre, al menos se busca.
  const missing = collection.kind === 'search' && page?.sections.length === 0;
  useEffect(() => {
    if (!missing) return;
    setQuery(collection.title);
    navigate('search');
  }, [missing, collection.title, setQuery, navigate]);
  const banner = page?.bannerUrl;
  const all = (page?.sections ?? []).flatMap(tracksOf);
  return (
    <div className={styles.view}>
      <div className={own.scroll}>
        <ArtistHero
          name={page?.title ?? collection.title}
          photo={collection.coverUrl ?? page?.coverUrl ?? undefined}
          banner={banner && !sameImage(banner, [page.coverUrl, collection.coverUrl]) ? banner : undefined}
          onBack={back}
          loading={isPending}
          onPlay={all.length > 0 ? () => void queue.replace(all, 0) : undefined}
        />
        {isPending && <BiographySkeleton />}
        {page?.description && <Biography text={page.description} />}
        <QueryView query={sections} skeleton={<WorksSkeleton />}>
          {(items) => <Works sections={items} />}
        </QueryView>
      </div>
    </div>
  );
}
