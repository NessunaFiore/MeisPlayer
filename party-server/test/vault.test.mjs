import assert from 'node:assert/strict';
import test from 'node:test';
import { handle, KEEP, KEEP_ALONE, MAX_DEVICES, MAX_SLOT, parseSeen, readCapped } from '../src/vault.js';

const DAY = 24 * 3600_000;

/** Counts what Cloudflare bills as rows written: each put, delete and setAlarm. */
const memory = () => {
  const map = new Map();
  return {
    map,
    alarm: null,
    written: 0,
    get: async (key) => map.get(key),
    async put(key, value) { this.written += 1; map.set(key, structuredClone(value)); },
    async delete(key) { this.written += 1; return map.delete(key); },
    deleteAll: async () => map.clear(),
    list: async ({ prefix }) => new Map([...map].filter(([key]) => key.startsWith(prefix))),
    getAlarm: async function getAlarm() { return this.alarm; },
    async setAlarm(at) { this.written += 1; this.alarm = at; },
    async deleteAlarm() { this.alarm = null; },
  };
};

const token = 'a'.repeat(64);
const pc = 'pc'.repeat(8);
const phone = 'ph'.repeat(8);
const ask = (storage, method, device, { body = '', seen, now = 1000, mayCreate = async () => true, by = token } = {}) =>
  handle(storage, { method, device, token: by, seen, read: async () => body, mayCreate }, now);
const sync = (storage, device, options) => ask(storage, 'POST', device, options);

test('one request leaves a copy and brings the others', async () => {
  const storage = memory();
  const first = await sync(storage, pc, { body: 'one' });
  assert.deepEqual(first, { status: 200, json: { mine: 1000, slots: [] } });
  const second = await sync(storage, phone, { body: 'two' });
  assert.deepEqual(second.json.slots, [{ device: pc, rev: 1000, data: 'one' }]);
  assert.deepEqual((await sync(storage, pc)).json, { mine: 1000, slots: [{ device: phone, rev: 1000, data: 'two' }] });
});

test('a copy already seen is named but not sent again', async () => {
  const storage = memory();
  await sync(storage, pc, { body: 'one' });
  const seen = `${pc}:1000`;
  assert.deepEqual((await sync(storage, phone, { seen })).json.slots, [{ device: pc, rev: 1000 }]);
  await sync(storage, pc, { body: 'new' });
  assert.deepEqual((await sync(storage, phone, { seen })).json.slots, [{ device: pc, rev: 1001, data: 'new' }]);
});

test('looking without changes writes nothing', async () => {
  const storage = memory();
  await sync(storage, pc, { body: 'one' });
  await sync(storage, phone, { body: 'two' });
  const before = storage.written;
  await sync(storage, pc, { now: 2000 });
  await sync(storage, phone, { now: 3000, seen: `${pc}:1000` });
  assert.equal(storage.written, before);
  await sync(storage, pc, { body: 'again', now: 4000 });
  assert.equal(storage.written, before + 1, 'a change is one row');
});

test('a number is never reused, even after leaving and coming back', async () => {
  const storage = memory();
  await sync(storage, phone, { body: 'stays' });
  await sync(storage, pc, { body: 'one', now: 1000 });
  await ask(storage, 'DELETE', pc);
  assert.equal((await sync(storage, pc, { body: 'two', now: 2000 })).json.mine, 2000);
});

test('another token gets nothing and changes nothing', async () => {
  const storage = memory();
  await sync(storage, pc, { body: 'mine' });
  for (const method of ['POST', 'DELETE']) {
    let read = false;
    const asked = { method, device: pc, token: 'b'.repeat(64), read: async () => (read = true, 'x') };
    assert.equal((await handle(storage, asked, 1000)).status, 401);
    assert.equal(read, false, 'the body is not read before the token is accepted');
  }
  assert.equal((await sync(storage, phone)).json.slots[0].data, 'mine');
});

test('the token itself is not stored', async () => {
  const storage = memory();
  await sync(storage, pc, { body: 'x' });
  assert.ok(![...storage.map.values()].some((value) => JSON.stringify(value).includes(token)));
});

test('asking for a mailbox that does not exist does not create it', async () => {
  const storage = memory();
  assert.deepEqual((await sync(storage, pc)).json, { mine: 0, slots: [] });
  assert.equal((await ask(storage, 'DELETE', pc)).status, 404);
  assert.equal(storage.map.size + storage.written, 0);
});

test('creating mailboxes is limited, using one is not', async () => {
  const storage = memory();
  const refuse = { body: 'x', mayCreate: async () => false };
  assert.equal((await sync(storage, pc, refuse)).status, 429);
  assert.equal(storage.map.size, 0);
  await sync(storage, pc, { body: 'x' });
  assert.equal((await sync(storage, phone, refuse)).status, 200);
});

test('limits the size of a copy and the number of devices', async () => {
  const storage = memory();
  assert.equal((await sync(storage, pc, { body: null })).status, 413);
  for (let n = 0; n < MAX_DEVICES; n += 1) {
    assert.equal((await sync(storage, `device-number-${n}`, { body: 'x' })).status, 200);
  }
  assert.equal((await sync(storage, pc, { body: 'x' })).status, 409);
  assert.equal((await sync(storage, 'device-number-0', { body: 'y' })).status, 200);
});

test('removing the last device removes everything', async () => {
  const storage = memory();
  await sync(storage, pc, { body: 'x' });
  await sync(storage, phone, { body: 'y' });
  assert.equal((await ask(storage, 'DELETE', phone)).status, 204);
  assert.deepEqual((await sync(storage, pc)).json.slots, []);
  assert.equal((await ask(storage, 'DELETE', pc)).status, 204);
  assert.equal(storage.map.size, 0);
  assert.equal(storage.alarm, null);
});

test('once closed, whoever has the old token can only read the notice', async () => {
  const storage = memory();
  await sync(storage, pc, { body: 'x' });
  await sync(storage, phone, { body: 'y' });
  assert.equal((await ask(storage, 'PUT', pc, { body: 'moved', by: 'b'.repeat(64) })).status, 401);
  assert.equal((await ask(storage, 'PUT', pc, { body: 'moved', now: 2000 })).status, 204);
  const notice = { mine: 2000, slots: [{ device: pc, rev: 2000, data: 'moved' }] };
  for (const method of ['DELETE', 'PUT', 'POST']) await ask(storage, method, phone, { body: 'mine', now: 3000 });
  await ask(storage, 'DELETE', pc);
  assert.deepEqual((await sync(storage, phone, { body: 'mine' })).json, notice);
  assert.ok(![...storage.map.keys()].some((key) => key.startsWith('slot:')), 'no copies are left');
});

test('a whole mailbox cannot be erased at once', async () => {
  const storage = memory();
  await sync(storage, pc, { body: 'x' });
  assert.equal((await ask(storage, 'DELETE')).status, 405);
  assert.equal((await sync(storage, phone)).json.slots.length, 1);
});

test('expires sooner while one device uses it, and the date moves at most once a week', async () => {
  const storage = memory();
  await sync(storage, pc, { body: 'x', now: 0 });
  assert.equal(storage.alarm, KEEP_ALONE);
  await sync(storage, phone, { body: 'y', now: 0 });
  assert.equal(storage.alarm, KEEP);
  await sync(storage, pc, { now: 6 * DAY });
  assert.equal(storage.alarm, KEEP);
  await sync(storage, pc, { now: 8 * DAY });
  assert.equal(storage.alarm, 8 * DAY + KEEP);
});

test('what is not a device and a number is ignored', () => {
  assert.deepEqual([...parseSeen(`${pc}:12,junk,${phone}:x,:3`)], [[pc, 12]]);
  assert.equal(parseSeen(null).size, 0);
});

test('the body is capped by bytes while it is read', async () => {
  const stream = (...chunks) => new Blob(chunks).stream();
  assert.equal(await readCapped(stream('ab', 'cd'), 4), 'abcd');
  assert.equal(await readCapped(stream('ab', 'cde'), 4), null);
  // Three characters, six bytes.
  assert.equal(await readCapped(stream('\u00f1\u00f1\u00f1'), 5), null);
  assert.equal(await readCapped(null, 4), '');
  assert.ok(MAX_SLOT > 0);
});
