import { DurableObject } from 'cloudflare:workers';
import { handle, MAX_SLOT, readCapped } from './vault.js';

export class Vault extends DurableObject {
  async fetch(request) {
    const [, , , , device] = new URL(request.url).pathname.split('/');
    const token = request.headers.get('Authorization').slice('Bearer '.length);
    const ip = request.headers.get('CF-Connecting-IP') ?? 'local';
    let taken = false;
    const read = () => {
      taken = true;
      return readCapped(request.body, MAX_SLOT);
    };
    const mayCreate = async () => (await this.env.NEW_VAULTS.limit({ key: ip })).success;
    const asked = { method: request.method, device, token, seen: request.headers.get('X-Seen'), read, mayCreate };
    const { status, json } = await handle(this.ctx.storage, asked, Date.now());
    // A refused request may still carry a body: drop it without keeping it.
    if (!taken) await readCapped(request.body, 0);
    return json ? Response.json(json, { status }) : new Response(null, { status });
  }

  async alarm() {
    await this.ctx.storage.deleteAll();
  }
}
