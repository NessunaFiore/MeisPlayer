import { keepCoversLocal } from '../services/covers';

/** La ventana solo abre lo que está en el equipo, también las imágenes. El motor limita lo suyo en net.rs. */
const OWN = "img-src 'self' asset: http://asset.localhost http://cover.localhost http://127.0.0.1:* data: blob:";

export function localOnly(): void {
  keepCoversLocal();
  if (document.head.querySelector('meta[data-local-only]')) return;
  const rule = document.createElement('meta');
  rule.httpEquiv = 'Content-Security-Policy';
  rule.content = OWN;
  rule.dataset.localOnly = '';
  document.head.append(rule);
}
