import assert from 'node:assert/strict';
import test from 'node:test';
import { apply, empty, person, position, seeds, song } from '../src/party.js';

const ana = { id: 'a', name: 'Ana', photo: null };
const track = (n) => ({ title: `t${n}`, videoId: String(n).padStart(11, '0') });
const room = (count) => {
  const s = empty();
  for (let n = 1; n <= count; n += 1) assert.equal(apply(s, { t: 'add', track: track(n) }, ana, 0), null);
  return s;
};
const ids = (s) => s.queue.map((i) => i.id).join(' ');

test('la primera canción empieza sola y no se repiten', () => {
  const s = room(2);
  assert.deepEqual([s.current, s.playing, ids(s)], ['s1', true, 's1 s2']);
  assert.equal(apply(s, { t: 'add', track: track(2) }, ana, 0), 'dup');
  assert.equal(s.queue[0].by.name, 'Ana');
});

test('lo que se pide suena a continuación, en orden', () => {
  const s = empty();
  for (const n of [1, 2, 3]) apply(s, { t: 'add', track: track(n), end: true }, ana, 0);
  apply(s, { t: 'add', track: track(4) }, ana, 0);
  apply(s, { t: 'add', track: track(5) }, ana, 0);
  assert.equal(ids(s), 's1 s4 s5 s2 s3');
  // Si ya se pasó de ellas, cuenta desde la que suena.
  apply(s, { t: 'jump', id: 's2' }, ana, 0);
  apply(s, { t: 'add', track: track(6) }, ana, 0);
  assert.equal(ids(s), 's1 s4 s5 s2 s6 s3');
});

test('una lista entera entra seguida y sin repetidas', () => {
  const s = empty();
  for (const n of [1, 2]) apply(s, { t: 'add', track: track(n), end: true }, ana, 0);
  assert.equal(apply(s, { t: 'addMany', tracks: [track(3), track(2), track(4), null] }, ana, 0), null);
  assert.equal(s.queue.map((i) => i.track.title).join(' '), 't1 t3 t4 t2');
  assert.equal(apply(s, { t: 'addMany', tracks: [track(3)] }, ana, 0), 'dup');
  assert.equal(apply(s, { t: 'addMany' }, ana, 0), 'invalid');
});

test('dos "siguiente" a la vez cuentan una', () => {
  const s = room(3);
  assert.equal(apply(s, { t: 'next', from: 's1' }, ana, 10), null);
  assert.equal(apply(s, { t: 'next', from: 's1' }, ana, 11), 'late');
  assert.equal(s.current, 's2');
  apply(s, { t: 'next', from: 's2' }, ana, 20);
  apply(s, { t: 'next', from: 's3' }, ana, 30);
  assert.deepEqual([s.current, s.playing], ['s3', false]);
});

test('el minuto se calcula sin preguntar', () => {
  const s = room(1);
  assert.equal(position(s, 5000), 5000);
  apply(s, { t: 'pause' }, ana, 5000);
  assert.equal(position(s, 9000), 5000);
  apply(s, { t: 'play' }, ana, 10_000);
  apply(s, { t: 'seek', positionMs: 60_000 }, ana, 11_000);
  assert.deepEqual([position(s, 12_000), s.playing], [61_000, true]);
});

test('mover y quitar, incluida la que suena', () => {
  const s = room(4);
  apply(s, { t: 'move', id: 's4', before: 's2' }, ana, 0);
  assert.equal(ids(s), 's1 s4 s2 s3');
  apply(s, { t: 'move', id: 's4', before: null }, ana, 0);
  assert.equal(ids(s), 's1 s2 s3 s4');
  apply(s, { t: 'remove', id: 's1' }, ana, 0);
  assert.equal(s.current, 's2');
  assert.equal(apply(s, { t: 'move', id: 'x' }, ana, 0), 'missing');
});

test('no acepta datos raros', () => {
  assert.equal(song({ title: '' }), null);
  const odd = song({ title: 'a\u0000b', coverUrl: 'javascript:1', videoId: '../x', artists: 'no', extra: 1 });
  assert.deepEqual(odd, { title: 'ab', artists: [], album: null, durationMs: null, coverUrl: null, videoId: null, audiusId: null });
  assert.equal(person({ name: 'x'.repeat(99), photo: 'https://evil.com/a' }).photo, null);
  assert.equal(person({ photo: 'https://yt3.ggpht.com/a' }).photo, 'https://yt3.ggpht.com/a');
  assert.equal(apply(empty(), { t: 'constructor' }, ana, 0), 'invalid');
  assert.deepEqual(seeds(['dQw4w9WgXcQ', 'bad', 'dQw4w9WgXcQ', 'abcdefghijk', '12345678901', 'zzzzzzzzzzz']), [
    'dQw4w9WgXcQ',
    'abcdefghijk',
    '12345678901',
  ]);
});
