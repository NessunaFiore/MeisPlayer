import { useQuery } from '@tanstack/react-query';
import { ArrowLeft, Download, ListPlus, ListStart, Play } from 'lucide-react';
import { Button } from '../../components/ui/Button/Button';
import { TableSkeleton } from '../../components/ui/Skeleton/Skeleton';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { useT } from '../../i18n';
import { playlists } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import { useSession } from '../../services/queries/session';
import { useUi } from '../../stores/ui';
import type { Collection } from '../../types/generated/Collection';
import type { Section } from '../../types/generated/Section';
import { downloadTracks } from '../downloads/startDownload';
import { canSave, enqueue, listOf, saveCollection } from '../library/playlistMenu';
import styles from '../view.module.css';
import { ArtistView } from './ArtistView';
import { collectionQuery } from './collectionQuery';
import own from './explore.module.css';
import { RowsSkeleton } from './ExploreSkeletons';
import { SectionRow } from './SectionRow';
import { SongTable } from './SongTable';
import { tracksOf } from './tracksOf';

/** Una lista de canciones se muestra en tabla; el resto, en carruseles. */
function Contents({ sections }: { sections: Section[] }) {
  const [first] = sections;
  const rows = first ? tracksOf(first) : [];
  if (first && sections.length === 1 && rows.length === first.items.length) return <SongTable rows={rows} />;
  return (
    <div className={own.scroll}>
      {sections.map((section, index) => (
        <SectionRow key={index} section={section} />
      ))}
    </div>
  );
}

export function CollectionView({ collection }: { collection: Collection }) {
  if (collection.kind === 'artist' || collection.kind === 'search') return <ArtistView collection={collection} />;
  return <ListView collection={collection} />;
}

function ListView({ collection }: { collection: Collection }) {
  const t = useT();
  const back = useUi((s) => s.back);
  const options = collectionQuery(collection);
  const page = useQuery(options);
  const sections = useQuery({ ...options, select: (data) => data.sections });
  const connected = useSession().data?.connected ?? false;
  const account = useQuery({ queryKey: ['accountPlaylists'], queryFn: playlists.account, enabled: connected, retry: 1 });
  // Las de la cuenta ya salen en la biblioteca.
  const inLibrary = account.data?.some(({ id }) => id === collection.id) ?? false;
  const named = { ...collection, title: page.data?.title ?? collection.title };
  const all = (page.data?.sections ?? []).flatMap(tracksOf);
  // Las demás secciones son sugerencias.
  const songs = (page.data?.sections ?? []).slice(0, 1).flatMap(tracksOf);
  // Los botones ya ocupan su sitio mientras carga, para que la tabla no baje al llegar.
  const waiting = page.isPending && collection.kind !== 'mood';
  return (
    <div className={styles.view}>
      <div className={styles.head}>
        <div className={styles.row}>
          <Button onClick={back}>
            <ArrowLeft size={16} aria-hidden />
            {t('explore.back')}
          </Button>
          <h1 className={styles.title}>{named.title}</h1>
        </div>
        <div className={styles.row}>
          {(waiting || all.length > 0) && (
            <Button disabled={waiting} onClick={() => void queue.replace(all, 0)}>
              <Play size={16} aria-hidden />
              {t('explore.playAll')}
            </Button>
          )}
          {(waiting || songs.length > 0) && (
            <>
              <Button disabled={waiting} onClick={() => void enqueue(songs)}>
                <ListStart size={16} aria-hidden />
                {t('menu.addToQueue')}
              </Button>
              <Button disabled={waiting} onClick={() => downloadTracks(songs, listOf(named))}>
                <Download size={16} aria-hidden />
                {t('menu.download')}
              </Button>
              {canSave(collection) && !inLibrary && (
                <Button disabled={waiting} onClick={() => saveCollection(named)}>
                  <ListPlus size={16} aria-hidden />
                  {t('playlists.import')}
                </Button>
              )}
            </>
          )}
        </div>
      </div>
      <QueryView query={sections} skeleton={collection.kind === 'mood' ? <RowsSkeleton /> : <TableSkeleton />}>
        {(items) => <Contents sections={items} />}
      </QueryView>
    </div>
  );
}
