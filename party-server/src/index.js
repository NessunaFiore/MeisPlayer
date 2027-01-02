// Punto de encuentro de la party online, puente cifrado de vinculación y buzón cifrado entre equipos.
export { LinkRelay } from './link.js';
export { Room } from './room.js';
export { Vault } from './vault-object.js';

const ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
const ROOM = /^\/rooms\/([A-HJ-NP-Z2-9]{8})$/;
// El identificador de la PC es base64: puede llevar «+» y «/».
const LINK = /^\/link\/((?:pair-[a-f0-9]{32})|(?:pc-[A-Za-z0-9+/_-]{8,64}))$/;
const VAULT = /^\/vaults\/([0-9a-f]{32})\/slots(?:\/[a-z0-9-]{16,32})?$/;
const BEARER = /^Bearer [0-9a-f]{64}$/;

const random = (length) => [...crypto.getRandomValues(new Uint8Array(length))].map((b) => ALPHABET[b % 32]).join('');

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    const ip = request.headers.get('CF-Connecting-IP') ?? 'local';

    if (pathname === '/rooms' && request.method === 'POST') {
      if (!(await env.NEW_ROOMS.limit({ key: ip })).success) return new Response('fast', { status: 429 });
      for (let i = 0; i < 3; i += 1) {
        const code = random(8);
        const hostKey = random(24);
        if (await env.ROOMS.getByName(code).create(hostKey)) return Response.json({ code, hostKey }, { status: 201 });
      }
      return new Response('busy', { status: 503 });
    }

    const code = ROOM.exec(pathname)?.[1];
    if (code) {
      if (request.headers.get('Upgrade') !== 'websocket') return new Response('websocket', { status: 426 });
      if (!(await env.JOINS.limit({ key: ip })).success) return new Response('fast', { status: 429 });
      return env.ROOMS.getByName(code).fetch(request);
    }

    const channel = LINK.exec(pathname)?.[1];
    if (channel) {
      if (request.headers.get('Upgrade') !== 'websocket') return new Response('websocket', { status: 426 });
      if (!(await env.LINK_CONNECTS.limit({ key: ip })).success) return new Response('fast', { status: 429 });
      return env.LINKS.getByName(channel).fetch(request);
    }

    const vault = VAULT.exec(pathname)?.[1];
    if (vault) {
      if (!BEARER.test(request.headers.get('Authorization') ?? '')) return new Response('auth', { status: 401 });
      if (!(await env.SYNCS.limit({ key: ip })).success) return new Response('fast', { status: 429 });
      try {
        return await env.VAULTS.getByName(vault).fetch(request);
      } catch {
        // Out of daily quota, or a passing failure: the apps wait instead of insisting.
        return new Response('busy', { status: 503 });
      }
    }
    if (pathname === '/') return new Response('MeisPlayer Party');
    return new Response('missing', { status: 404 });
  },
};
