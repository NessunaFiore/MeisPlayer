import { Compass, Download, Info, Library, MicVocal, Search, Settings, type LucideIcon } from 'lucide-react';
import type { MessageKey } from '../i18n/keys';

export type ViewId = 'explore' | 'search' | 'library' | 'lyrics' | 'downloads' | 'settings' | 'about';

export type NavItem = { id: ViewId; icon: LucideIcon; label: MessageKey };

export const mainNav: NavItem[] = [
  { id: 'explore', icon: Compass, label: 'nav.explore' },
  { id: 'search', icon: Search, label: 'nav.search' },
  { id: 'library', icon: Library, label: 'nav.library' },
  { id: 'lyrics', icon: MicVocal, label: 'nav.lyrics' },
  { id: 'downloads', icon: Download, label: 'nav.downloads' },
];

export const footerNav: NavItem[] = [
  { id: 'settings', icon: Settings, label: 'nav.settings' },
  { id: 'about', icon: Info, label: 'nav.about' },
];
