import { useQuery } from '@tanstack/react-query';
import { Download, ListPlus, ListStart } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { TableSkeleton } from '../../components/ui/Skeleton/Skeleton';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { useT } from '../../i18n';
import { explore, playlists } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import { useSession } from '../../services/queries/session';
import { useUi } from '../../stores/ui';
import type { Collection } from '../../types/generated/Collection';
import type { Entry } from '../../types/generated/Entry';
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

export function CollectionView({ collection, onBack }: { collection: Collection; onBack?: () => void }) {
  if (collection.kind === 'artist' || collection.kind === 'search') return <ArtistView collection={collection} />;
  return <ListView collection={collection} onBack={onBack} />;
}

const MAX_CHUNKS = 25;

function ListView({ collection, onBack }: { collection: Collection; onBack?: () => void }) {
  const t = useT();
  const storeBack = useUi((s) => s.back);
  const back = onBack ?? storeBack;
  const opened = useUi((s) => s.opened);
  const parent = !onBack && opened.length >= 2 ? opened[opened.length - 2] : undefined;
  const fromArtist = parent && (parent.kind === 'artist' || parent.kind === 'search') ? parent : undefined;
  const options = collectionQuery(collection);
  const page = useQuery(options);
  const [moreItems, setMoreItems] = useState<Entry[]>([]);
  const [loadingMore, setLoadingMore] = useState(false);

  // Carga progresiva por bloques en playlists largas (p. ej. 1400+ pistas) sin bloquear la primera vista.
  useEffect(() => {
    setMoreItems([]);
    const firstToken = page.data?.continuation;
    if (!firstToken) {
      setLoadingMore(false);
      return;
    }
    let alive = true;
    setLoadingMore(true);
    void (async () => {
      let token: string | null = firstToken;
      for (let i = 0; i < MAX_CHUNKS && token && alive; i++) {
        try {
          const chunk = await explore.more(token);
          if (!alive) break;
          if (chunk.items.length > 0) setMoreItems((prev) => [...prev, ...chunk.items]);
          token = chunk.continuation;
        } catch {
          break;
        }
      }
      if (alive) setLoadingMore(false);
    })();
    return () => {
      alive = false;
    };
  }, [collection.id, page.data?.continuation]);

  const sections = useQuery({
    ...options,
    select: (data): Section[] => {
      const [first, ...rest] = data.sections;
      if (!first || moreItems.length === 0) return data.sections;
      return [{ ...first, items: [...first.items, ...moreItems] }, ...rest];
    },
  });
  const artistPage = useQuery({ ...collectionQuery(fromArtist ?? collection), enabled: !!fromArtist });
  const connected = useSession().data?.connected ?? false;
  const account = useQuery({ queryKey: ['accountPlaylists'], queryFn: playlists.account, enabled: connected, retry: 1 });
  // Las de la cuenta ya salen en la biblioteca.
  const inLibrary = account.data?.some(({ id }) => id === collection.id) ?? false;
  const named = { ...collection, title: page.data?.title ?? collection.title };
  const mergedSections = sections.data ?? [];
  const all = mergedSections.flatMap(tracksOf);
  // Las demás secciones son sugerencias.
  const songs = mergedSections.slice(0, 1).flatMap(tracksOf);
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
        <ArtistHero
          name={named.title}
          photo={cover ?? songs[0]?.coverUrl ?? undefined}
          banner={banner}
          round={false}
          artist={fromArtist ? { name: artistPage.data?.title ?? fromArtist.title, photo: artistPhoto } : undefined}
          onBack={back}
          loading={waiting}
          onPlay={all.length > 0 ? () => void queue.replace(all, 0) : undefined}
        />
        {bio && <Biography text={bio} />}
        <div className={styles.row}>
          {actions}
          {loadingMore && <span className={styles.muted}>{t('state.loading')} ({songs.length}…)</span>}
        </div>
        <QueryView query={sections} skeleton={collection.kind === 'mood' ? <RowsSkeleton /> : <TableSkeleton />}>
          {(items) => <Contents sections={items} extra={extra} />}
        </QueryView>
      </div>
    </div>
  );
}
