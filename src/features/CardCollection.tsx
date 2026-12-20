import { Card } from '../components/ui/Card/Card';
import type { MockCard } from '../services/mock/catalog';
import { useToasts } from '../stores/toast';

/** Tarjetas de ejemplo; abrirlas llega con los datos reales. */
export function CardCollection({ items, round }: { items: MockCard[]; round?: boolean }) {
  const push = useToasts((s) => s.push);
  return items.map((item) => (
    <Card key={item.id} title={item.title} subtitle={item.subtitle} tone={item.tone} round={round} onClick={() => push('info', 'toast.demo')} />
  ));
}
