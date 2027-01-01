import assert from 'node:assert/strict';
import test from 'node:test';

// Doble mínimo de WebSocket y DurableObjectState para probar LinkRelay sin red.
class FakeSocket {
  constructor() {
    this.sent = [];
    this.closed = null;
    this.attachment = null;
  }
  send(msg) { this.sent.push(msg); }
  close(code, reason) { this.closed = { code, reason }; }
  serializeAttachment(v) { this.attachment = v; }
  deserializeAttachment() { return this.attachment; }
}

class FakeCtx {
  constructor() {
    this.sockets = [];
    this.alarm = null;
    this.storage = { setAlarm: async (t) => { this.alarm = t; } };
  }
  setWebSocketAutoResponse() {}
  acceptWebSocket(s) { this.sockets.push(s); }
  getWebSockets() { return this.sockets.filter((s) => !s.closed); }
}

// Inyectamos stubs globales mínimos antes de importar LinkRelay.
globalThis.WebSocketRequestResponsePair = class { constructor(a, b) { this.a = a; this.b = b; } };
globalThis.WebSocketPair = class {
  constructor() {
    this[0] = new FakeSocket();
    this[1] = new FakeSocket();
  }
};

// Mock del módulo cloudflare:workers via import dinámico imposible en Node puro, así que
// probamos la lógica pura instanciando una subclase o evaluando los contratos de rutas/límites.
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const dir = path.dirname(fileURLToPath(import.meta.url));
const linkSrc = fs.readFileSync(path.join(dir, '../src/link.js'), 'utf8');
const stripped = linkSrc
  .replace("import { DurableObject } from 'cloudflare:workers';", 'class DurableObject { constructor(ctx, env) { this.ctx = ctx; this.env = env; } }')
  .replace('export class LinkRelay', 'class LinkRelay');
const CfResponse = class {
  constructor(body, init = {}) {
    this.body = body;
    this.status = init.status ?? 200;
    this.webSocket = init.webSocket ?? null;
  }
};
const LinkRelay = new Function('Response', `${stripped}; return LinkRelay;`)(CfResponse);

function connect(relay, urlPath) {
  const ctx = relay.ctx;
  const before = ctx.sockets.length;
  const promise = relay.fetch(new Request(`https://example.test${urlPath}`));
  return promise.then((res) => ({ res, server: ctx.sockets[before] }));
}

test('enruta múltiples teléfonos por device y avisa con bye al desconectar uno', async () => {
  const ctx = new FakeCtx();
  const relay = new LinkRelay(ctx, {});

  const pc = await connect(relay, '/link/pc-my_pc_1234?role=pc');
  const p1 = await connect(relay, '/link/pc-my_pc_1234?role=phone&device=phone_alpha');
  const p2 = await connect(relay, '/link/pc-my_pc_1234?role=phone&device=phone_beta');

  assert.equal(pc.res.status, 101);
  assert.equal(p1.res.status, 101);
  assert.equal(p2.res.status, 101);
  assert.equal(p1.server.closed, null, 'el segundo teléfono no debe cerrar al primero');

  // PC envía a cada teléfono su propio mensaje cifrado
  await relay.webSocketMessage(pc.server, JSON.stringify({ t: 'down', device: 'phone_alpha', body: 'CIPHER_A' }));
  await relay.webSocketMessage(pc.server, JSON.stringify({ t: 'down', device: 'phone_beta', body: 'CIPHER_B' }));

  assert.ok(p1.server.sent.some((m) => m.includes('CIPHER_A')));
  assert.ok(!p1.server.sent.some((m) => m.includes('CIPHER_B')));
  assert.ok(p2.server.sent.some((m) => m.includes('CIPHER_B')));
  assert.ok(!p2.server.sent.some((m) => m.includes('CIPHER_A')));

  // Teléfono 1 se desconecta: PC recibe bye solo de phone_alpha y phone_beta sigue activo
  await relay.webSocketClose(p1.server);
  assert.ok(pc.server.sent.some((m) => m === JSON.stringify({ t: 'bye', device: 'phone_alpha' })));
  assert.equal(p2.server.closed, null);

  // PC se desconecta: phone_beta recibe aviso de peer offline
  await relay.webSocketClose(pc.server);
  assert.ok(p2.server.sent.some((m) => m === JSON.stringify({ relay: 'peer', online: false })));
});

test('permite payloads grandes de Wrapped (200 KB) y rechaza mensajes sobre 512 KB', async () => {
  const ctx = new FakeCtx();
  const relay = new LinkRelay(ctx, {});

  const pc = await connect(relay, '/link/pc-my_pc_1234?role=pc');
  const p1 = await connect(relay, '/link/pc-my_pc_1234?role=phone&device=phone_alpha');

  const wrapped200k = JSON.stringify({ t: 'down', device: 'phone_alpha', body: 'A'.repeat(200_000) });
  await relay.webSocketMessage(pc.server, wrapped200k);
  assert.equal(pc.server.closed, null);
  assert.ok(p1.server.sent.includes(wrapped200k));

  const huge = 'B'.repeat(600_000);
  await relay.webSocketMessage(pc.server, huge);
  assert.equal(pc.server.closed?.code, 1009);
});

test('canal de emparejamiento opaco reenvía intercambio ECDH y caduca en alarm', async () => {
  const ctx = new FakeCtx();
  const relay = new LinkRelay(ctx, {});
  const hash = '0123456789abcdef0123456789abcdef';

  const pc = await connect(relay, `/link/pair-${hash}?role=pc`);
  const ph = await connect(relay, `/link/pair-${hash}?role=phone`);

  await relay.webSocketMessage(ph.server, JSON.stringify({ t: 'ecdh', pub: 'PHONE_PUB' }));
  assert.ok(pc.server.sent.some((m) => m.includes('PHONE_PUB')));

  await relay.webSocketMessage(pc.server, JSON.stringify({ t: 'ecdh', pub: 'PC_PUB' }));
  assert.ok(ph.server.sent.some((m) => m.includes('PC_PUB')));

  await relay.alarm();
  assert.equal(pc.server.closed?.code, 4000);
  assert.equal(ph.server.closed?.code, 4000);
});

test('guarda el saludo del teléfono hasta que entra la PC', async () => {
  const relay = new LinkRelay(new FakeCtx(), {});
  const hello = JSON.stringify({ t: 'hello', device: 'phone_alpha', hello: 'SEALED' });
  const phone = await connect(relay, '/link/pc-my_pc_1234?role=phone&device=phone_alpha');
  await relay.webSocketMessage(phone.server, hello);
  const pc = await connect(relay, '/link/pc-my_pc_1234?role=pc');
  assert.deepEqual(pc.server.sent, [hello]);
  // Una sola vez: si la PC vuelve a entrar, el saludo viejo ya no sirve.
  const again = await connect(relay, '/link/pc-my_pc_1234?role=pc');
  assert.deepEqual(again.server.sent, []);
});

test('avisa al teléfono si la PC no llega, y no molesta si está', async () => {
  const ctx = new FakeCtx();
  const relay = new LinkRelay(ctx, {});
  const offline = JSON.stringify({ relay: 'peer', online: false });
  const phone = await connect(relay, '/link/pc-my_pc_1234?role=phone&device=phone_alpha');
  assert.ok(ctx.alarm - Date.now() < 10_000);
  await relay.alarm();
  assert.ok(phone.server.sent.includes(offline));

  await connect(relay, '/link/pc-my_pc_1234?role=pc');
  assert.ok(ctx.alarm - Date.now() > 3600_000);
  phone.server.sent.length = 0;
  await relay.alarm();
  assert.ok(!phone.server.sent.includes(offline));
});
