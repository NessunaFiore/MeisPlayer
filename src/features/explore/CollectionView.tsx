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
import { ArtistHero } from './ArtistHero';
import { ArtistView } from './ArtistView';
import { Biography } from './Biography';
import { collectionQuery } from './collectionQuery';
import own from './explore.module.css';
import { RowsSkeleton } from './ExploreSkeletons';
import { sameImage } from './sameImage';
import { SectionRow } from './SectionRow';
import { SongTable } from './SongTable';
import { tracksOf } from './tracksOf';

function relatedArtistSections(artistSections: Section[] | undefined, artist: Collection | undefined): Section[] {
  if (!artistSections || !artist) return [];
  const selfName = artist.title.trim().toLowerCase();
  return artistSections
    .filter((section) => section.items.some((e) => e.type === 'collection' && (e.collection.kind === 'artist' || e.collection.kind === 'search')))
    .map((section) => ({
      ...section,
      items: section.items.filter(
        (e) =>
          e.type === 'collection' &&
          e.collection.id !== artist.id &&
          e.collection.title.trim().toLowerCase() !== selfName,
      ),
    }))
    .filter((section) => section.items.length > 0);
}

/** Las canciones de un álbum o lista siempre van en tabla; las recomendaciones, abajo en carruseles. */
function Contents({ sections, extra }: { sections: Section[]; extra: Section[] }) {
  const [first, ...rest] = sections;
  const rows = first ? tracksOf(first) : [];
  const isTrackList = !!first && rows.length > 0 && rows.length === first.items.length;
  if (!isTrackList) {
    return (
      <>
        {sections.map((section, index) => (
          <SectionRow key={index} section={section} />
        ))}
      </>
    );
  }
  const seenTitles = new Set(rest.map((s) => (s.titleKey ?? s.title).toLowerCase()));
  const recommendations = [
    ...rest,
    ...extra.filter((s) => !seenTitles.has((s.titleKey ?? s.title).toLowerCase())),
  ];
  return (
    <>
      <SongTable rows={rows} flow />
      {recommendations.map((section, index) => (
        <SectionRow key={index} section={section} />
      ))}
    </>
  );
}

export function CollectionView({ collection }: { collection: Collection }) {
  if (collection.kind === 'artist' || collection.kind === 'search') return <ArtistView collection={collection} />;
  return <ListView collection={collection} />;
}

function ListView({ collection }: { collection: Collection }) {
  const t = useT();
  const back = useUi((s) => s.back);
  const opened = useUi((s) => s.opened);
  const parent = opened.length >= 2 ? opened[opened.length - 2] : undefined;
  const fromArtist = parent && (parent.kind === 'artist' || parent.kind === 'search') ? parent : undefined;
  const options = collectionQuery(collection);
  const page = useQuery(options);
  const sections = useQuery({ ...options, select: (data) => data.sections });
  const artistPage = useQuery({ ...collectionQuery(fromArtist ?? collection), enabled: !!fromArtist });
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
  const cover = collection.coverUrl ?? page.data?.coverUrl ?? undefined;
  const artistPhoto = fromArtist?.coverUrl ?? artistPage.data?.coverUrl ?? undefined;
  const rawBanner = page.data?.bannerUrl ?? artistPage.data?.bannerUrl;
  const banner = rawBanner && !sameImage(rawBanner, [cover, artistPhoto]) ? rawBanner : undefined;
  const bio = page.data?.description ?? artistPage.data?.description ?? undefined;
  const extra = relatedArtistSections(artistPage.data?.sections, fromArtist);

  const actions = (waiting || songs.length > 0) && (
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
  );

  return (
    <div className={styles.view}>
      <div className={own.scroll}>
        {fromArtist ? (
          <>
            <ArtistHero
              name={named.title}
              photo={cover}
              banner={banner}
              round={false}
              artist={{ name: artistPage.data?.title ?? fromArtist.title, photo: artistPhoto }}
              onBack={back}
              loading={waiting}
              onPlay={all.length > 0 ? () => void queue.replace(all, 0) : undefined}
            />
            {bio && <Biography text={bio} />}
            <div className={styles.row}>{actions}</div>
          </>
        ) : (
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
              {actions}
            </div>
          </div>
        )}
        <QueryView query={sections} skeleton={collection.kind === 'mood' ? <RowsSkeleton /> : <TableSkeleton />}>
          {(items) => <Contents sections={items} extra={extra} />}
        </QueryView>
      </div>
    </div>
  );
}
