import type { Section } from '../../types/generated/Section';
import type { Track } from '../../types/generated/Track';

export const tracksOf = (section: Section): Track[] =>
  section.items.flatMap((entry) => (entry.type === 'track' ? [entry.track] : []));
