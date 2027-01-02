import type { Artwork, Look } from './artwork';
import { Gallery, nameOf } from './Gallery';
import { pick, type Spot } from './pick';
import { Scene, UNIT, type Box } from './Scene';
import { pin } from './pin';
import { edgeInSight, LEAN, placesOf, REST, seenFromBehind, unwound, type Pose } from './stance';
import { halt, tween, type Moving } from './tween';

export type Side = 'front' | 'back';
type Case = Box & Moving & { key: string; leaving: boolean };
type Parts = { canvas: HTMLCanvasElement; card: HTMLElement; shadow: HTMLElement; center: { x: number; y: number } };
type Told = { onSide: (side: Side) => void; onOpened: (opened: boolean) => void };

/** La caja abierta: la tapa hacia un lado y todo un poco más lejos. `slide` deja sitio a la tapa. */
const OPENED: Partial<Pose> = { door: 2.62, spread: 0.95, size: 0.8, slide: 110, lean: 0.04 };
const CLOSED: Partial<Pose> = { door: 0, spread: 0, size: 1, slide: 0 };
const OPEN_TURN = -0.42;
const SETTLED: Partial<Pose> = { z: 0, discY: 0, discZ: 0, discTilt: 0, held: 0, discTurn: 0, discLean: 0 };
const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));

/** Mueve la caja: cambiar de disco, abrirse, girar y esconderse. Cada orden nueva cancela la anterior. */
export class Stage {
  private cases: Case[] = [];
  private readonly gallery: Gallery;
  private order = 0;
  private frame = 0;
  private readonly mouse = { x: 0, y: 0 };
  private side: Side = 'front';
  /** La abrió quien la usa: se queda abierta hasta que la cierre. */
  private opened = false;
  /** El disco está en la mano. */
  holding = false;
  private spinning = 0;

  constructor(private readonly scene: Scene, private readonly parts: Parts, private readonly told: Told, private open: boolean) {
    this.gallery = new Gallery(scene, (name) => this.cases.some((box) => box.key === name));
    window.addEventListener('pointermove', this.look);
  }

  dispose(): void {
    this.order++;
    window.removeEventListener('pointermove', this.look);
    cancelAnimationFrame(this.frame);
    cancelAnimationFrame(this.spinning);
    this.gallery.dispose();
    this.cases = [];
  }

  prepare = (look: Look): Promise<Artwork> => this.gallery.get(look);

  /** Cambia la caja sin animación. */
  async place(look: Look): Promise<void> {
    const now = this.current();
    if (now?.key === nameOf(look) && (this.opened || now.door === 0)) return;
    const order = ++this.order;
    const art = await this.prepare(look);
    if (order !== this.order) return;
    if (this.opened && now) this.reprint(now, look, art);
    else this.only(look, art);
  }

  /** La canción cambia: la caja se abre, el disco sube y se desvanece, y la caja se cierra. */
  async play(look: Look): Promise<void> {
    const before = this.current();
    if (!before || !this.open || this.opened || document.hidden) return this.place(look);
    const order = ++this.order;
    const late = () => order !== this.order;
    before.turn = unwound(before.turn);
    if (before.turn || before.door || before.lean) await this.move(before, { ...CLOSED, turn: 0, lean: 0 }, 420);
    this.told.onOpened(false);
    const art = await this.prepare(look);
    if (late()) return;
    const box = before.key === nameOf(look) ? before : await this.swap(before, look, art);
    if (late()) return;
    Object.assign(box, SETTLED, { discShown: 1 });
    await this.move(box, { door: Math.PI / 2, turn: -0.2 }, 560);
    if (late()) return;
    await this.move(box, { discZ: 0.55, discY: 0.1, discTilt: -0.16 }, 430);
    if (late()) return;
    void this.move(box, { discY: 0.5, discZ: 0.8, discShown: 0 }, 420);
    await wait(300);
    if (late()) return;
    await this.move(box, { door: 0, turn: 0 }, 520);
    // Con la caja ya cerrada, el disco vuelve a su sitio sin que se vea.
    if (!late()) Object.assign(box, SETTLED, { discShown: 1 });
  }

  /** Da la vuelta a la caja, o al disco si está en la mano. */
  async flip(): Promise<void> {
    const box = this.grab();
    if (!box) return;
    box.turn = unwound(box.turn);
    await this.move(box, { turn: seenFromBehind(box.turn) ? 0 : box.turn < 0 ? -Math.PI : Math.PI, lean: 0 }, 520);
  }

  /** Abre o cierra la caja; al cerrarla, el disco vuelve dentro. */
  async setDoor(opened: boolean): Promise<void> {
    const box = this.grab();
    if (!box || opened === this.opened) return;
    const order = ++this.order;
    this.opened = opened;
    box.turn = unwound(box.turn);
    if (opened) {
      this.told.onOpened(true);
      await this.move(box, { ...OPENED, turn: OPEN_TURN }, 760);
      return;
    }
    await this.store(box);
    if (order !== this.order) return;
    await this.move(box, { ...CLOSED, turn: 0, lean: 0 }, 620);
    if (order === this.order) this.told.onOpened(false);
  }

  /** Esconde o muestra la caja. */
  async setOpen(open: boolean, look: Look): Promise<void> {
    if (open === this.open) return;
    this.open = open;
    const order = ++this.order;
    if (!open) {
      const box = this.current();
      if (box) await this.move(box, { shown: 0, x: box.x + 0.5 }, 320);
      if (order !== this.order) return;
      if (this.opened) this.told.onOpened(false);
      this.opened = this.holding = false;
      this.cases = [];
      return;
    }
    const art = await this.prepare(look);
    if (order !== this.order) return;
    const box = this.only(look, art);
    Object.assign(box, { shown: 0, x: 0.5 });
    await this.move(box, { shown: 1, x: 0 }, 420);
  }

  /** Qué hay bajo el cursor. */
  spot(x: number, y: number): Spot | null {
    const box = this.current();
    if (!box || box.shown < 0.5) return null;
    const { center } = this.parts;
    return pick(placesOf(box, this.mouse), (x - center.x - box.slide) / UNIT, (center.y - y) / UNIT, !this.opened && edgeInSight(box.turn));
  }

  /** Ilumina el canto si el cursor está en él. Sin cursor, lo apaga. */
  hover(x: number | null, y = 0): Spot | null {
    const box = this.current();
    const spot = x === null ? null : this.spot(x, y);
    if (box && box.glow !== (spot === 'edge')) {
      box.glow = spot === 'edge';
      this.draw();
    }
    return spot;
  }

  tap(x: number, y: number): void {
    const spot = this.spot(x, y);
    const box = this.current();
    if (!box) return;
    if (this.holding) void this.store(box);
    else if (spot === 'edge') void this.setDoor(true);
    else if (!this.opened) void (spot && this.flip());
    else if (spot === 'disc') void this.take(box);
    else if (spot) void this.setDoor(false);
  }

  /** Con el teclado: de lado se abre, abierta se cierra y si no, da la vuelta. */
  press(): void {
    const box = this.current();
    if (!box) return;
    if (this.opened) void this.setDoor(false);
    else if (edgeInSight(box.turn)) void this.setDoor(true);
    else void this.flip();
  }

  /** La mano manda: se detiene lo que se estuviera moviendo. */
  grab(): Case | undefined {
    const box = this.current();
    cancelAnimationFrame(this.spinning);
    if (!box) return;
    box.glow = false;
    halt(box, ['turn', 'lean', 'discTurn', 'discLean']);
    if (this.opened || box.door === 0) return box;
    // Se estaba abriendo sola o cerrando: termina de cerrarse.
    this.order++;
    void this.move(box, { ...CLOSED, ...SETTLED }, 300).then(() => {
      box.discShown = 1;
      if (!this.opened) this.told.onOpened(false);
    });
    return box;
  }

  drag(turn: number, lean: number): void {
    const box = this.current();
    if (!box) return;
    const within = (value: number) => Math.min(LEAN, Math.max(-LEAN, value));
    if (this.holding) Object.assign(box, { discTurn: box.discTurn + turn, discLean: within(box.discLean + lean) });
    else Object.assign(box, { turn: box.turn + turn, lean: within(box.lean + lean) });
    this.draw();
  }

  /** Al soltarla sigue un poco; si acaba casi de frente o de espaldas, se endereza. */
  release(speed: number): void {
    const box = this.current();
    if (!box) return;
    const part = this.holding ? 'discTurn' : 'turn';
    void this.move(box, this.holding ? { discLean: 0 } : { lean: 0 }, 700);
    const go = (now: number) => {
      if (Math.abs(now) > 0.004) {
        this.drag(now, 0);
        this.spinning = requestAnimationFrame(() => go(now * 0.94));
        return;
      }
      const flat = Math.round(box[part] / Math.PI) * Math.PI;
      if (Math.abs(box[part] - flat) < 0.2) void this.move(box, { [part]: flat }, 420);
    };
    cancelAnimationFrame(this.spinning);
    go(speed);
  }

  private async take(box: Case): Promise<void> {
    this.holding = true;
    Object.assign(box, { discTurn: -0.35, discLean: 0 });
    void this.move(box, { z: -1.3 }, 620);
    await this.move(box, { discZ: 0.35 }, 240);
    if (this.holding) await this.move(box, { held: 1 }, 560);
  }

  private async store(box: Case): Promise<void> {
    if (!this.holding) return;
    this.holding = false;
    cancelAnimationFrame(this.spinning);
    box.discTurn = unwound(box.discTurn);
    void this.move(box, { z: 0 }, 620);
    await this.move(box, { held: 0 }, 460);
    await this.move(box, { discZ: 0 }, 200);
  }

  /** Otra portada en la misma caja, que se queda como estaba. */
  private reprint(box: Case, look: Look, { skin }: Artwork): void {
    Object.assign(box, { skin, key: nameOf(look) });
    this.draw();
  }

  private current = () => this.cases.find((c) => !c.leaving);

  private only(look: Look, art: Artwork): Case {
    this.cases = [];
    this.told.onOpened(this.opened);
    return this.add(look, art, { shown: this.open ? 1 : 0 });
  }

  private add(look: Look, { skin }: Artwork, pose: Partial<Pose>): Case {
    const box: Case = { ...REST, ...pose, skin, key: nameOf(look), leaving: false, glow: false, orders: {} };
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
      const { center } = this.parts;
      this.scene.render(this.cases, { x: center.x + (this.current()?.slide ?? 0), y: center.y }, this.mouse);
      this.pin();
    });
  };

  /** Los textos giran pegados a la caja, en el mismo fotograma. */
  private pin(): void {
    const { card, shadow } = this.parts;
    const box = this.current() ?? { ...REST, shown: 0 };
    const side = seenFromBehind(box.turn) ? 'back' : 'front';
    if (side !== this.side) {
      this.side = side;
      this.told.onSide(side);
    }
    pin(card, shadow, box, this.mouse);
  }
}
