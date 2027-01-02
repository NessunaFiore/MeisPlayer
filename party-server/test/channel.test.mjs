import assert from 'node:assert/strict';
import test from 'node:test';
import { channelOf } from '../src/channel.js';

const asked = (id) => channelOf(new URL(`https://server/link/pc-${id}?role=pc`).pathname);

test('cualquier identificador de PC encuentra su canal', () => {
  for (const id of ['abcd1234EFGH', 'abc/1234EFGH', 'abc+1234EFGH', '/bcd//34EFG/', '++++////++++']) assert.equal(asked(id), `pc-${id}`);
  for (let i = 0; i < 5000; i += 1) {
    const id = Buffer.from(crypto.getRandomValues(new Uint8Array(9))).toString('base64');
    assert.equal(asked(id), `pc-${id}`);
  }
});

test('lo demás se sigue rechazando', () => {
  for (const path of ['/link/pc-corto', '/link/pc-abc%2F1234EFG', '/link/otro', `/link/pc-${'a'.repeat(65)}`, '/link/pair-abc', '/link/pc-abc.1234EFG']) {
    assert.equal(channelOf(path), undefined, path);
  }
  assert.equal(channelOf(`/link/pair-${'a1'.repeat(16)}`), `pair-${'a1'.repeat(16)}`);
});
