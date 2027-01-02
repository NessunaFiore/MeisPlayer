let local = false;

/** Desde aquí ninguna portada sale a internet. */
export function keepCoversLocal(): void {
  local = true;
}

/** Dirección de la que se pinta una portada: sin internet, la copia guardada con la canción. */
export function coverSource(url: string): string {
  return local && url.startsWith('https://') ? `http://cover.localhost/web?u=${encodeURIComponent(url)}` : url;
}
