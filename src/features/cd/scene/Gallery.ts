import { artwork, type Artwork, type Look } from './artwork';
import type { Scene } from './Scene';

/** Cajas que se guardan preparadas: la que suena y sus vecinas. */
const KEPT = 8;

export const nameOf = (look: Look) => `${look.key}|${look.title}|${look.cover}`;

/** Las portadas ya preparadas. Descarta la que lleva más tiempo sin usarse. */
export class Gallery {
  private readonly made = new Map<string, Promise<Artwork>>();

  constructor(private readonly scene: Scene, private readonly inUse: (name: string) => boolean) {}

  get(look: Look): Promise<Artwork> {
    const name = nameOf(look);
    const art = this.made.get(name) ?? artwork(this.scene, look);
    // Al final de la fila.
    this.made.delete(name);
    this.made.set(name, art);
    for (const [old, other] of this.made) {
      if (this.made.size <= KEPT) break;
      if (old === name || this.inUse(old)) continue;
      this.made.delete(old);
      void other.then(({ skin }) => this.scene.release(skin));
    }
    return art;
  }

  dispose(): void {
    for (const art of this.made.values()) void art.then(({ skin }) => this.scene.release(skin));
    this.made.clear();
  }
}
