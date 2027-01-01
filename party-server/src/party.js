// Reglas de una sala. No sabe nada de conexiones: recibe el estado y lo que alguien pidió.

export const QUEUE_LIMIT = 200;
const VIDEO = /^[A-Za-z0-9_-]{11}$/;
const AUDIUS = /^[A-Za-z0-9]{1,24}$/;
const PHOTO = /^https:\/\/[a-z0-9-]+\.(googleusercontent|ggpht)\.com\//;

export const text = (value, limit) =>
  // Sin caracteres de control.
  typeof value === 'string' ? value.replace(/\p{Cc}/gu, '').trim().slice(0, limit) : '';

const photo = (value) => (typeof value === 'string' && value.length <= 400 && PHOTO.test(value) ? value : null);
const match = (pattern, value) => (typeof value === 'string' && pattern.test(value) ? value : null);
const millis = (value) => (Number.isFinite(value) ? Math.min(Math.max(0, Math.round(value)), 86_400_000) : 0);

export const person = ({ name, photo: url }) => ({ name: text(name, 24), photo: photo(url) });

/** Hasta 3 semillas de YouTube por persona para recomendaciones conjuntas en la party. */
export const seeds = (raw) =>
  (Array.isArray(raw) ? raw : [])
    .map((id) => match(VIDEO, id))
    .filter(Boolean)
    .filter((id, i, arr) => arr.indexOf(id) === i)
    .slice(0, 3);

/** Solo lo necesario para que cada app encuentre la canción. */
export function song(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const title = text(raw.title, 200);
  if (!title) return null;
  const cover = typeof raw.coverUrl === 'string' && raw.coverUrl.startsWith('https://') && raw.coverUrl.length <= 500 ? raw.coverUrl : null;
  return {
    title,
    artists: (Array.isArray(raw.artists) ? raw.artists : []).slice(0, 5).map((a) => text(a, 100)).filter(Boolean),
    album: text(raw.album, 200) || null,
    durationMs: millis(raw.durationMs) || null,
    coverUrl: cover,
    videoId: match(VIDEO, raw.videoId),
    audiusId: match(AUDIUS, raw.audiusId),
  };
}

export const empty = () => ({ mode: 'all', player: null, queue: [], current: null, playing: false, positionMs: 0, at: 0, serial: 0, asked: null });

/** Minuto por el que va ahora. */
export const position = (state, now) => state.positionMs + (state.playing ? now - state.at : 0);

function jump(state, index, now) {
  state.current = state.queue[index].id;
  state.positionMs = 0;
  state.at = now;
  state.playing = true;
}

/**
 * Aplica un mensaje. Devuelve null si cambió algo, o el motivo por el que no.
 * `from` es la canción que veía quien lo pidió: si dos personas pulsan "siguiente" a la vez, solo cuenta una.
 */
export function apply(state, message, who, now) {
  const at = (id) => state.queue.findIndex((item) => item.id === id);
  const current = at(state.current);
  switch (message.t) {
    case 'add': {
      const track = song(message.track);
      if (!track) return 'invalid';
      if (state.queue.length >= QUEUE_LIMIT) return 'full';
      const key = track.videoId ?? track.audiusId;
      if (key && state.queue.slice(Math.max(0, current)).some((i) => (i.track.videoId ?? i.track.audiusId) === key)) return 'dup';
      state.serial += 1;
      const item = { id: `s${state.serial}`, track, by: { id: who.id, ...person(who) } };
      // Suena a continuación, detrás de las que ya se pidieron. Con `end`, después de todas.
      const last = message.end === true || current < 0;
      const place = last ? state.queue.length : Math.max(current, at(state.asked)) + 1;
      state.queue.splice(place, 0, item);
      if (!last) state.asked = item.id;
      if (state.current === null) jump(state, place, now);
      return null;
    }
    case 'addMany': {
      if (!Array.isArray(message.tracks)) return 'invalid';
      const end = message.end === true;
      const answers = message.tracks.slice(0, 50).map((track) => apply(state, { t: 'add', track, end }, who, now));
      // Las repetidas se saltan; solo es un error si no entró ninguna.
      return answers.includes(null) ? null : (answers.at(-1) ?? 'invalid');
    }
    case 'remove': {
      const index = at(message.id);
      if (index < 0) return 'missing';
      state.queue.splice(index, 1);
      if (index !== current) return null;
      if (index < state.queue.length) jump(state, index, now);
      else Object.assign(state, { current: null, playing: false, positionMs: 0 });
      return null;
    }
    case 'move': {
      const index = at(message.id);
      const before = message.before == null ? state.queue.length : at(message.before);
      if (index < 0 || before < 0 || index === before) return 'missing';
      const [item] = state.queue.splice(index, 1);
      state.queue.splice(index < before ? before - 1 : before, 0, item);
      return null;
    }
    case 'next':
    case 'previous': {
      if (message.from !== state.current || current < 0) return 'late';
      const index = current + (message.t === 'next' ? 1 : -1);
      if (index < 0) jump(state, 0, now);
      // Al acabar la última se queda en pausa al principio.
      else if (index >= state.queue.length) Object.assign(state, { playing: false, positionMs: 0, at: now });
      else jump(state, index, now);
      return null;
    }
    case 'jump': {
      const index = at(message.id);
      if (index < 0) return 'missing';
      jump(state, index, now);
      return null;
    }
    case 'play':
    case 'pause':
    case 'seek':
      if (current < 0) return 'missing';
      state.positionMs = Number.isFinite(message.positionMs) ? millis(message.positionMs) : position(state, now);
      state.at = now;
      if (message.t !== 'seek') state.playing = message.t === 'play';
      return null;
    default:
      return 'invalid';
  }
}
