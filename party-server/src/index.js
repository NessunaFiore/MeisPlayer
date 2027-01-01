// Punto de encuentro de la party online y puente cifrado de vinculación de MeisPlayer.
export { LinkRelay } from './link.js';
export { Room } from './room.js';

const ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
const ROOM = /^\/rooms\/([A-HJ-NP-Z2-9]{8})$/;
const LINK = /^\/link\/((?:pair-[a-f0-9]{32})|(?:pc-[A-Za-z0-9_-]{8,64}))$/;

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

    if (pathname === '/') return new Response('MeisPlayer Party');
    return new Response('missing', { status: 404 });
  },
};
