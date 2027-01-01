import { DurableObject } from 'cloudflare:workers';
import { apply, empty, person, seeds } from './party.js';

const MEMBERS = 20;
const MESSAGE = 4096;
const LIFE = 12 * 3600_000;
/** Una sala vacía espera este tiempo por si alguien se reconecta. */
const EMPTY = 10 * 60_000;
/** Mensajes seguidos que se admiten; se recuperan 2 por segundo. */
const BURST = 20;

const hex = (bytes) => [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, '0')).join('');
export const digest = async (value) => hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value)));

/** Una sala: recuerda la cola y reparte los avisos. Duerme mientras nadie hace nada. */
export class Room extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.speed = new Map();
    ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair('ping', 'pong'));
    ctx.blockConcurrencyWhile(async () => {
      this.state = await ctx.storage.get('state');
    });
  }

  /** `false` si el código ya se usa. */
  async create(hostKey) {
    if (this.state) return false;
    this.state = { ...empty(), hostKey: await digest(hostKey), ends: Date.now() + LIFE };
    await this.ctx.storage.put('state', this.state);
    await this.ctx.storage.setAlarm(Date.now() + EMPTY);
    return true;
  }

  async fetch() {
    if (!this.state) return new Response('missing', { status: 404 });
    if (this.ctx.getWebSockets().length >= MEMBERS + 5) return new Response('full', { status: 409 });
    const { 0: client, 1: server } = new WebSocketPair();
    this.ctx.acceptWebSocket(server);
    return new Response(null, { status: 101, webSocket: client });
  }

  members(except) {
    const all = new Map();
    for (const socket of this.ctx.getWebSockets()) {
      const who = socket !== except && socket.deserializeAttachment();
      if (who) all.set(who.id, who);
    }
    return [...all.values()];
  }

  broadcast(except) {
    const { hostKey: _, ends: __, serial: ___, asked: ____, ...state } = this.state;
    const line = JSON.stringify({ t: 'state', ...state, members: this.members(except), now: Date.now() });
    for (const socket of this.ctx.getWebSockets()) {
      if (socket !== except && socket.deserializeAttachment()) {
        try { socket.send(line); } catch { /* ya se fue */ }
      }
    }
  }

  tooFast(id) {
    const now = Date.now();
    const old = this.speed.get(id) ?? { left: BURST, at: now };
    const left = Math.min(BURST, old.left + ((now - old.at) / 1000) * 2) - 1;
    this.speed.set(id, { left: Math.max(0, left), at: now });
    return left < 0;
  }

  async webSocketMessage(socket, raw) {
    if (!this.state) return socket.close(4004, 'missing');
    if (typeof raw !== 'string' || raw.length > MESSAGE) return socket.close(1009, 'big');
    let message;
    try { message = JSON.parse(raw); } catch { return socket.close(1007, 'invalid'); }
    if (!message || typeof message !== 'object') return socket.close(1007, 'invalid');
    const who = socket.deserializeAttachment();
    if (!who) return this.join(socket, message);
    if (this.tooFast(who.id)) return socket.send('{"t":"refused","why":"fast"}');
    const why = await this.act(message, who);
    if (why) return socket.send(JSON.stringify({ t: 'refused', why, of: String(message.t).slice(0, 12) }));
    if (!this.state) return;
    await this.ctx.storage.put('state', this.state);
    this.broadcast();
  }

  async join(socket, message) {
    // `me` es secreto de cada app; a los demás solo se les enseña un resumen.
    if (message.t !== 'join' || typeof message.me !== 'string' || message.me.length < 16 || message.me.length > 64) return socket.close(4001, 'invalid');
    const id = (await digest(`meis:${message.me}`)).slice(0, 12);
    const others = this.members();
    if (others.length >= MEMBERS && !others.some((m) => m.id === id)) return socket.close(4009, 'full');
    const host = typeof message.hostKey === 'string' && (await digest(message.hostKey)) === this.state.hostKey;
    // Reconexión: la conexión anterior de la misma app se cierra.
    for (const old of this.ctx.getWebSockets()) if (old !== socket && old.deserializeAttachment()?.id === id) { old.serializeAttachment(null); old.close(4002, 'replaced'); }
    socket.serializeAttachment({ id, ...person(message), seeds: seeds(message.seeds), host });
    if (host && this.state.player === null) this.state.player = id;
    await this.ctx.storage.put('state', this.state);
    await this.ctx.storage.setAlarm(this.state.ends);
    socket.send(JSON.stringify({ t: 'welcome', id, host }));
    this.broadcast();
  }

  async act(message, who) {
    if (message.t === 'mode' || message.t === 'close') {
      if (!who.host) return 'host';
      if (message.t === 'close') { await this.end(); return null; }
      if (message.mode !== 'all' && message.mode !== 'one') return 'invalid';
      const player = message.player ?? who.id;
      if (!this.members().some((m) => m.id === player)) return 'missing';
      Object.assign(this.state, { mode: message.mode, player });
      return null;
    }
    return apply(this.state, message, who, Date.now());
  }

  async webSocketClose(socket) {
    const who = socket.deserializeAttachment();
    socket.serializeAttachment(null);
    if (!who || !this.state) return;
    this.speed.delete(who.id);
    // Si se fue el único que sonaba, la canción espera donde iba.
    if (this.state.mode === 'one' && this.state.player === who.id && this.state.playing) {
      apply(this.state, { t: 'pause' }, who, Date.now());
      await this.ctx.storage.put('state', this.state);
    }
    if (this.members(socket).length === 0) await this.ctx.storage.setAlarm(Math.min(this.state.ends, Date.now() + EMPTY));
    this.broadcast(socket);
  }

  webSocketError(socket) { return this.webSocketClose(socket); }

  async alarm() {
    if (this.members().length > 0 && Date.now() < (this.state?.ends ?? 0)) return this.ctx.storage.setAlarm(this.state.ends);
    await this.end();
  }

  /** No queda nada guardado de la sala. */
  async end() {
    this.state = undefined;
    for (const socket of this.ctx.getWebSockets()) socket.close(4000, 'over');
    await this.ctx.storage.deleteAlarm();
    await this.ctx.storage.deleteAll();
  }
}
