import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';

// index.js reexports classes that need the Workers runtime: only its routing is loaded here.
const source = fs.readFileSync(new URL('../src/index.js', import.meta.url), 'utf8').replace(/^export \{.*$/gm, '');
const { default: server } = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`);

const ask = async (path) => {
  let channel = null;
  const env = {
    LINK_CONNECTS: { limit: async () => ({ success: true }) },
    LINKS: { getByName: (name) => ((channel = name), { fetch: () => new Response('relay') }) },
  };
  const request = new Request(`https://server${path}`, { headers: { 'X-Test': '1' } });
  request.headers.get = (name) => (name === 'Upgrade' ? 'websocket' : null);
  const { status } = await server.fetch(request, env);
  return { status, channel };
};

test('a computer whose base64 id has a slash or a plus reaches the relay', async () => {
  for (const id of ['abcd1234EFGH', 'abc/1234EFGH', 'abc+1234EFGH', '/bcd1234EFG/']) {
    assert.deepEqual(await ask(`/link/pc-${id}?role=pc`), { status: 200, channel: `pc-${id}` });
  }
});

test('anything else is still refused', async () => {
  for (const path of ['/link/pc-corto', '/link/pc-abc%2F1234EFG', '/link/other', `/link/pc-${'a'.repeat(65)}`]) {
    assert.equal((await ask(path)).status, 404, path);
  }
});
