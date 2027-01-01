import { artwork, type Artwork, type Look } from './artwork';
import { Scene, UNIT, type Box, type Pose } from './Scene';
import { CAMERA } from './shaders';
import { tween, type Moving } from './tween';

export type Side = 'front' | 'back';
type Case = Box & Moving & { key: string; leaving: boolean };
type Parts = { canvas: HTMLCanvasElement; card: HTMLElement; shadow: HTMLElement; center: { x: number; y: number } };

const REST: Pose = { x: 0, y: 0, z: 0, turn: 0, door: 0, discY: 0, discZ: 0, discTilt: 0, discShown: 0, shown: 1 };
/** Cajas que se guardan preparadas: la que suena y sus vecinas. */
const KEPT = 8;
const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));
const nameOf = (look: Look) => `${look.key}|${look.title}|${look.cover}`;

/** Mueve la caja: cambiar de disco, abrirse, girar y esconderse. Cada orden nueva cancela la anterior. */
export class Stage {
  private cases: Case[] = [];
  private readonly art = new Map<string, Promise<Artwork>>();
  private order = 0;
  private frame = 0;
  private readonly mouse = { x: 0, y: 0 };

  constructor(private readonly scene: Scene, private readonly parts: Parts, private readonly onSide: (side: Side) => void, private open: boolean) {
    window.addEventListener('pointermove', this.look);
  }

  dispose(): void {
    this.order++;
    window.removeEventListener('pointermove', this.look);
    cancelAnimationFrame(this.frame);
    for (const made of this.art.values()) void made.then(({ skin }) => this.scene.release(skin));
    this.cases = [];
  }

  prepare(look: Look): Promise<Artwork> {
    const name = nameOf(look);
    const made = this.art.get(name) ?? artwork(this.scene, look);
    // Al final de la fila: se descarta la que lleva más tiempo sin usarse.
    this.art.delete(name);
    this.art.set(name, made);
    for (const [old, art] of this.art) {
      if (this.art.size <= KEPT) break;
      if (old === name || this.cases.some((c) => c.key === old)) continue;
      this.art.delete(old);
      void art.then(({ skin }) => this.scene.release(skin));
    }
    return made;
  }

  /** Cambia la caja sin animación. */
  async place(look: Look): Promise<void> {
    const order = ++this.order;
    const art = await this.prepare(look);
    if (order !== this.order) return;
    this.onSide('front');
    this.only(look, art);
  }

  /** La canción cambia: la caja se abre, el disco sube y se desvanece, y la caja se cierra. */
  async play(look: Look): Promise<void> {
    const before = this.current();
    if (!before || !this.open || document.hidden) return this.place(look);
    const order = ++this.order;
    const late = () => order !== this.order;
    this.onSide('front');
    if (before.turn || before.door) await this.move(before, { turn: 0, door: 0, discShown: 0 }, 420);
    const art = await this.prepare(look);
    if (late()) return;
    const box = before.key === nameOf(look) ? before : await this.swap(before, look, art);
    if (late()) return;
    Object.assign(box, { discShown: 1, discY: 0, discZ: 0, discTilt: 0 });
    await this.move(box, { door: Math.PI / 2, turn: -0.2 }, 560);
    if (late()) return;
    await this.move(box, { discZ: 0.55, discY: 0.1, discTilt: -0.16 }, 430);
    if (late()) return;
    void this.move(box, { discY: 0.5, discZ: 0.8, discShown: 0 }, 420);
    await wait(300);
    if (!late()) await this.move(box, { door: 0, turn: 0 }, 520);
  }

  /** Enseña la portada o la contraportada. */
  async turn(side: Side, look: Look): Promise<void> {
    const order = ++this.order;
    const art = await this.prepare(look);
    if (order !== this.order) return;
    const now = this.current();
    const box = now?.key === nameOf(look) ? now : this.only(look, art);
    box.discShown = 0;
    this.onSide(side);
    await this.move(box, { door: 0, turn: side === 'back' ? Math.PI : 0 }, 520);
  }

  /** Esconde o muestra la caja. */
  async setOpen(open: boolean, look: Look): Promise<void> {
    if (open === this.open) return;
    this.open = open;
    const order = ++this.order;
    if (!open) {
      const box = this.current();
      if (box) await this.move(box, { shown: 0, x: 0.5 }, 320);
      if (order === this.order) this.onSide('front');
      return;
    }
    this.onSide('front');
    const art = await this.prepare(look);
    if (order !== this.order) return;
    const box = this.only(look, art);
    Object.assign(box, { shown: 0, x: 0.5 });
    await this.move(box, { shown: 1, x: 0 }, 420);
  }

  private current = () => this.cases.find((c) => !c.leaving);

  private only(look: Look, art: Artwork): Case {
    this.cases = [];
    return this.add(look, art, { shown: this.open ? 1 : 0 });
  }

  private add(look: Look, { skin }: Artwork, pose: Partial<Pose>): Case {
    const box: Case = { ...REST, ...pose, skin, key: nameOf(look), leaving: false, orders: {} };
    this.cases.push(box);
    this.draw();
    return box;
  }

  /** La caja que había cae y se desvanece; la nueva ya viene preparada. */
  private async swap(before: Case, look: Look, art: Artwork): Promise<Case> {
    before.leaving = true;
    void this.move(before, { y: -0.6, shown: 0 }, 300).then(() => {
      this.cases = this.cases.filter((c) => c !== before);
    });
    const box = this.add(look, art, { z: -0.5, shown: 0 });
    await this.move(box, { z: 0, shown: 1 }, 360);
    return box;
  }

  private move = (box: Case, goal: Partial<Pose>, ms: number) => tween(box, goal, ms, this.draw);

  private look = (event: PointerEvent) => {
    this.mouse.x = (event.clientX / window.innerWidth) * 2 - 1;
    this.mouse.y = (event.clientY / window.innerHeight) * 2 - 1;
    this.draw();
  };

  /** Solo se dibuja cuando algo cambia. */
  private draw = () => {
    if (this.frame) return;
    this.frame = requestAnimationFrame(() => {
      this.frame = 0;
      this.scene.render(this.cases, this.parts.center, this.mouse);
      this.pin();
    });
  };

  /** Los textos giran pegados a la caja, en el mismo fotograma. */
  private pin(): void {
    const { card, shadow } = this.parts;
    const box = this.current();
    const away = (box?.x ?? 0) * UNIT;
    const facing = Math.cos(box?.turn ?? 0);
    const seen = box !== undefined && facing < 0 && box.shown > 0.02;
    card.style.visibility = seen ? 'visible' : 'hidden';
    if (seen) {
      card.style.opacity = String(box.shown);
      card.style.transform = `translateX(${away}px) perspective(${CAMERA * UNIT}px) rotateY(${box.turn - Math.PI}rad) translateZ(17px)`;
    }
    shadow.style.opacity = String((box?.shown ?? 0) * 0.8);
    shadow.style.transform = `translateX(${away}px) scaleX(${Math.max(0.12, Math.abs(facing))})`;
  }
}
