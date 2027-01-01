import { DurableObject } from 'cloudflare:workers';

const MAX_MESSAGE = 512 * 1024;
const MAX_PHONES = 5;
const PAIR_TTL = 5 * 60_000;
const IDLE_TTL = 2 * 3600_000;
/** Lo que un teléfono espera a su PC; la app se rinde a los 10 s. */
const PC_WAIT = 6_000;
const MAX_HELLO = 1024;
const DEVICE = /^[A-Za-z0-9_-]{4,64}$/;

/**
 * Puente ciego para vinculación PC ↔ Android en redes distintas.
 * Reenvía mensajes cifrados de extremo a extremo (ECDH P-256 + LinkCrypto) sin leer ni guardar música.
 */
export class LinkRelay extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair('ping', 'pong'));
  }

  async fetch(request) {
    const url = new URL(request.url);
    const role = url.searchParams.get('role');
    if (role !== 'pc' && role !== 'phone') return new Response('role', { status: 400 });
    const pairing = url.pathname.startsWith('/link/pair-');
    const device = role === 'phone' && !pairing ? (url.searchParams.get('device') ?? '') : '';
    if (role === 'phone' && !pairing && !DEVICE.test(device)) return new Response('device', { status: 400 });

    const active = this.ctx.getWebSockets();
    if (role === 'phone' && !pairing) {
      const others = active.filter((s) => {
        const a = s.deserializeAttachment();
        return a?.role === 'phone' && a.device !== device;
      });
      if (others.length >= MAX_PHONES) return new Response('full', { status: 409 });
    }

    const { 0: client, 1: server } = new WebSocketPair();

    // Solo sustituye un socket anterior del mismo rol y mismo dispositivo.
    for (const old of active) {
      const a = old.deserializeAttachment();
      if (a?.role === role && a.device === device) {
        old.serializeAttachment(null);
        try { old.close(4002, 'replaced'); } catch { /* ya cerrado */ }
      }
    }

    this.ctx.acceptWebSocket(server);
    server.serializeAttachment({ role, device, pairing });
    const waiting = role === 'phone' && !pairing && !this.pc();
    // Otro teléfono que ya esperaba conserva su plazo.
    if (!waiting || this.phones().length === 1) {
      await this.ctx.storage.setAlarm(Date.now() + (pairing ? PAIR_TTL : waiting ? PC_WAIT : IDLE_TTL));
    }

    if (role === 'pc') {
      for (const s of this.phones()) {
        this.greet(server, s);
        this.notify(s, true);
      }
    } else if (this.pc()) {
      this.notify(server, true);
    }
    return new Response(null, { status: 101, webSocket: client });
  }

  pc() {
    return this.ctx.getWebSockets().find((s) => s.deserializeAttachment()?.role === 'pc') ?? null;
  }

  phones() {
    return this.ctx.getWebSockets().filter((s) => s.deserializeAttachment()?.role === 'phone');
  }

  phone(device) {
    return this.ctx.getWebSockets().find((s) => {
      const a = s.deserializeAttachment();
      return a?.role === 'phone' && a.device === device;
    }) ?? null;
  }

  notify(socket, online) {
    try { socket.send(JSON.stringify({ relay: 'peer', online })); } catch { /* cerrado */ }
  }

  /** Entrega a la PC el saludo del teléfono que llegó antes que ella. */
  greet(pc, phone) {
    const { hello, ...info } = phone.deserializeAttachment();
    if (!hello) return;
    phone.serializeAttachment(info);
    try { pc.send(hello); } catch { /* pc desconectada */ }
  }

  async webSocketMessage(socket, raw) {
    if (typeof raw !== 'string' || raw.length > MAX_MESSAGE) return socket.close(1009, 'big');
    const info = socket.deserializeAttachment();
    if (!info) return socket.close(4001, 'invalid');

    if (info.role === 'phone') {
      const pc = this.pc();
      if (pc) {
        try { pc.send(raw); } catch { /* pc desconectada */ }
      } else if (!info.pairing && raw.length <= MAX_HELLO && raw.includes('"hello"')) {
        socket.serializeAttachment({ ...info, hello: raw });
      }
      return;
    }

    // Mensaje desde la PC: en emparejamiento va al único teléfono; en sesión, al `device` destino.
    if (info.pairing) {
      const target = this.phones()[0] ?? null;
      if (target) {
        try { target.send(raw); } catch { /* teléfono desconectado */ }
      }
      return;
    }

    let device = '';
    try {
      const parsed = JSON.parse(raw);
      if (typeof parsed?.device === 'string') device = parsed.device;
    } catch { return; }
    const target = device ? this.phone(device) : null;
    if (target) {
      try { target.send(raw); } catch { /* teléfono desconectado */ }
    }
  }

  async webSocketClose(socket) {
    this.drop(socket);
  }

  async webSocketError(socket) {
    this.drop(socket);
  }

  drop(socket) {
    const info = socket.deserializeAttachment();
    socket.serializeAttachment(null);
    if (!info) return;
    if (info.role === 'pc') {
      for (const s of this.phones()) this.notify(s, false);
    } else if (info.device) {
      const pc = this.pc();
      if (pc) {
        try { pc.send(JSON.stringify({ t: 'bye', device: info.device })); } catch { /* cerrada */ }
      }
    }
  }

  async alarm() {
    if (this.ctx.getWebSockets().length > 0) {
      const anyPairing = this.ctx.getWebSockets().some((s) => s.deserializeAttachment()?.pairing);
      if (anyPairing) {
        for (const s of this.ctx.getWebSockets()) {
          s.serializeAttachment(null);
          try { s.close(4000, 'expired'); } catch { /* cerrado */ }
        }
      } else {
        // La PC no llegó: el teléfono lo sabe y vuelve a intentarlo más tarde.
        if (!this.pc()) for (const s of this.phones()) this.notify(s, false);
        await this.ctx.storage.setAlarm(Date.now() + IDLE_TTL);
      }
    }
  }
}
