import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Download, Play } from 'lucide-react';
import type { MouseEvent } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { TrackTable } from '../../components/ui/TrackTable/TrackTable';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { explore, playlists } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import { useMenu } from '../../stores/menu';
import { usePlayer } from '../../stores/player';
import { useToasts } from '../../stores/toast';
import { useUi } from '../../stores/ui';
import type { Collection } from '../../types/generated/Collection';
import type { Section } from '../../types/generated/Section';
import type { Track } from '../../types/generated/Track';
import { trackActions } from '../player/trackActions';
import styles from '../view.module.css';
import own from './explore.module.css';
import { SectionRow } from './SectionRow';
import { tracksOf } from './tracksOf';

/** Una lista de canciones se muestra en tabla; el resto, en carruseles. */
function Contents({ sections }: { sections: Section[] }) {
  const t = useT();
  const openMenu = useMenu((s) => s.open);
  const activeId = usePlayer((s) => s.player.item?.track.id);
  const [first] = sections;
  const rows = first ? tracksOf(first) : [];
  if (sections.length !== 1 || !first || rows.length !== first.items.length) {
    return (
      <div className={own.scroll}>
        {sections.map((section, index) => (
          <SectionRow key={index} section={section} />
        ))}
      </div>
    );
  }
  const menu = (event: MouseEvent, track: Track) => {
    event.preventDefault();
    openMenu(event.clientX, event.clientY, trackActions(track, t));
  };
  return (
    <TrackTable rows={rows} activeId={activeId} onPlay={(_, index) => void queue.replace(rows, index)} onMenu={menu} />
  );
}

export function CollectionView({ collection }: { collection: Collection }) {
  const t = useT();
  const back = useUi((s) => s.back);
  const push = useToasts((s) => s.push);
  const report = useReport();
  const client = useQueryClient();
  const options = {
    queryKey: ['explore', 'collection', collection.id, collection.params],
    queryFn: () => explore.browse(collection),
    retry: 1,
  };
  const page = useQuery(options);
  const sections = useQuery({ ...options, select: (data) => data.sections });
  const all = (page.data?.sections ?? []).flatMap(tracksOf);
  const save = async () => {
    if (await report(playlists.import(collection.id, collection.title))) {
      push('info', 'toast.imported');
      await client.invalidateQueries({ queryKey: ['playlists'] });
    }
  };
  return (
    <div className={styles.view}>
      <div className={styles.head}>
        <div className={styles.row}>
          <Button onClick={back}>
            <ArrowLeft size={16} aria-hidden />
            {t('explore.back')}
          </Button>
          <h1 className={styles.title}>{page.data?.title ?? collection.title}</h1>
        </div>
        <div className={styles.row}>
          {all.length > 0 && (
            <Button onClick={() => void queue.replace(all, 0)}>
              <Play size={16} aria-hidden />
              {t('explore.playAll')}
            </Button>
          )}
          {collection.kind === 'playlist' && all.length > 0 && (
            <Button onClick={() => void save()}>
              <Download size={16} aria-hidden />
              {t('playlists.import')}
            </Button>
          )}
        </div>
      </div>
      <QueryView query={sections} shape="row">
        {(items) => <Contents sections={items} />}
      </QueryView>
    </div>
  );
}
