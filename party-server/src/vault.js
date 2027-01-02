// Encrypted mailbox shared by one person's devices. Each device writes only its own copy; content is opaque here.
export const MAX_SLOT = 1_000_000;
export const MAX_DEVICES = 10;
const DAY = 24 * 3600_000;
/** An unused mailbox is deleted after this long; sooner while only one device has used it. */
export const KEEP = 180 * DAY;
export const KEEP_ALONE = 14 * DAY;
/** Moving the expiry writes a row, so it only moves when it falls this short. */
const SLACK = 7 * DAY;

const SEEN = /^([a-z0-9-]{16,32}):(\d{1,15})$/;
const hex = (bytes) => [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, '0')).join('');
const digest = async (value) => hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value)));

/** Reads a request body keeping at most `max` bytes in memory; null when it is longer. */
export async function readCapped(stream, max) {
  if (!stream) return '';
  const chunks = [];
  let size = 0;
  // The rest is still consumed: answering with the body unread breaks the connection.
  for await (const chunk of stream) {
    size += chunk.byteLength;
    if (size <= max) chunks.push(chunk);
    else chunks.length = 0;
  }
  return size > max ? null : new Blob(chunks).text();
}

/** "device:rev,device:rev" as a map: the copies the caller already has. */
export function parseSeen(text) {
  return new Map((text ?? '').split(',').map((part) => SEEN.exec(part)).filter(Boolean).map(([, device, rev]) => [device, Number(rev)]));
}

async function extend(storage, devices, now) {
  const until = now + (devices > 1 ? KEEP : KEEP_ALONE);
  const current = await storage.getAlarm();
  if (current === null || current < until - SLACK) await storage.setAlarm(until);
}

/**
 * One sync is one request: POST leaves this device's copy, if it changed, and answers with the
 * others' copies that are not in `seen`. Reading alone writes nothing.
 * PUT closes the mailbox with a last notice: what removed devices still know is of no use on it.
 * `read` returns the body, or null when it is too big; `mayCreate` is asked before a new mailbox.
 */
export async function handle(storage, { method, device, token, seen, read, mayCreate }, now) {
  const given = await digest(token);
  const auth = await storage.get('auth');
  if (auth && auth !== given) return { status: 401 };

  // The group moved to another key: this is all that is left to say, to everyone who still asks.
  const closed = await storage.get('closed');
  if (closed) {
    if (method !== 'POST') return { status: 204 };
    const { device: from, rev, data } = closed;
    return { status: 200, json: { mine: rev, slots: from === device ? [] : [{ device: from, rev, data }] } };
  }

  if (method === 'PUT' && device) {
    const data = await read();
    if (!data) return { status: 413 };
    if (!auth && !(await mayCreate())) return { status: 429 };
    await wipe(storage);
    await storage.put('auth', given);
    await storage.put('closed', { device, rev: now, data });
    await storage.setAlarm(now + KEEP);
    return { status: 204 };
  }

  if (method === 'POST' && device) {
    const body = await read();
    if (body === null) return { status: 413 };
    const slots = await storage.list({ prefix: 'slot:' });
    const old = slots.get(`slot:${device}`);
    let mine = old?.rev ?? 0;
    if (body) {
      if (!old && slots.size >= MAX_DEVICES) return { status: 409 };
      // The first write creates the mailbox: whoever knows its name and token owns it.
      if (!auth) {
        if (!(await mayCreate())) return { status: 429 };
        await storage.put('auth', given);
      }
      // Never repeats a number, even if this device left and came back.
      mine = Math.max(mine + 1, now);
      await storage.put(`slot:${device}`, { rev: mine, data: body });
    }
    if (auth || body) await extend(storage, slots.size + (old || !body ? 0 : 1), now);
    const known = parseSeen(seen);
    const others = [...slots]
      .map(([key, slot]) => ({ device: key.slice(5), ...slot }))
      .filter((slot) => slot.device !== device)
      .map(({ device: id, rev, data }) => (known.get(id) === rev ? { device: id, rev } : { device: id, rev, data }));
    return { status: 200, json: { mine, slots: others } };
  }

  if (!auth) return { status: 404 };
  if (method === 'DELETE' && device) {
    await storage.delete(`slot:${device}`);
    if ((await storage.list({ prefix: 'slot:' })).size === 0) await wipe(storage);
    return { status: 204 };
  }
  return { status: 405 };
}

async function wipe(storage) {
  await storage.deleteAlarm();
  await storage.deleteAll();
}
