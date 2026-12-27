import { Button } from '../../components/ui/Button/Button';
import { Carousel } from '../../components/ui/Carousel/Carousel';
import { useT } from '../../i18n';
import type { MessageKey } from '../../i18n/keys';
import { useUi } from '../../stores/ui';
import type { Section } from '../../types/generated/Section';
import { useArtistPhotos } from '../library/useArtistPhotos';
import { EntryCard } from './EntryCard';
import styles from './explore.module.css';
import { tracksOf } from './tracksOf';

export function SectionRow({ section }: { section: Section }) {
  const t = useT();
  const open = useUi((s) => s.open);
  const title = section.titleKey ? t(section.titleKey as MessageKey) : section.title;
  const artists = section.items.some((e) => e.type === 'collection' && e.collection.kind === 'search');
  const photos = useArtistPhotos(0, artists);
  const moods = section.items.flatMap((e) =>
    e.type === 'collection' && e.collection.kind === 'mood' ? [e.collection] : [],
  );

  if (moods.length === section.items.length) {
    return (
      <section>
        {title && <h2 className={styles.heading}>{title}</h2>}
        <div className={styles.moods}>
          {moods.map((mood) => (
            <Button key={mood.id + (mood.params ?? '')} onClick={() => open(mood)}>
              {mood.title}
            </Button>
          ))}
        </div>
      </section>
    );
  }

  const siblings = tracksOf(section);
  return (
    <Carousel title={title}>
      {section.items.map((entry, index) => (
        <EntryCard
          key={index}
          entry={entry}
          siblings={siblings}
          photo={entry.type === 'collection' ? photos[entry.collection.title] : undefined}
        />
      ))}
    </Carousel>
  );
}
