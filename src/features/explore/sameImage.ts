/** Sin el tamaño ni el recorte, que van después del `=`. */
const base = (url: string) => url.split('=', 1)[0];

/** YouTube suele dar como portada la foto de perfil recortada a lo ancho. */
export const sameImage = (banner: string, photos: (string | null | undefined)[]) =>
  photos.some((photo) => !!photo && base(photo) === base(banner));
