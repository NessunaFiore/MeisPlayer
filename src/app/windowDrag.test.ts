import { afterAll, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import { dragWindow } from '../services/ipc/window';
import { dragByZones } from './windowDrag';

vi.mock('../services/ipc/window', () => ({ dragWindow: vi.fn() }));

/** Lo mínimo de una pantalla: los tests corren sin navegador. */
class Piece {
  constructor(private readonly drags: boolean) {}
  hasAttribute = () => this.drags;
}
const zone = new Piece(true);
const button = new Piece(false);
const screen = new EventTarget();

function send(target: Piece, type: string, x: number, buttons: number) {
  const event = Object.assign(new Event(type), { button: 0, buttons, clientX: x, clientY: 0 });
  Object.defineProperty(event, 'target', { value: target });
  screen.dispatchEvent(event);
}

beforeAll(() => {
  vi.stubGlobal('Element', Piece);
  vi.stubGlobal('window', screen);
  dragByZones();
});
afterAll(() => vi.unstubAllGlobals());
beforeEach(() => vi.mocked(dragWindow).mockClear());

it('moves the window once per drag, however many times it is pressed', () => {
  for (let time = 1; time <= 4; time++) {
    send(zone, 'mousedown', 10, 1);
    send(zone, 'mousemove', 20, 1);
    send(zone, 'mousemove', 30, 1);
    expect(dragWindow).toHaveBeenCalledTimes(time);
  }
});

it('ignores clicks, releases and the buttons inside', () => {
  send(zone, 'mousedown', 10, 1);
  send(zone, 'mousemove', 11, 1);
  send(zone, 'mousemove', 40, 0);
  send(zone, 'mousemove', 60, 1);
  send(button, 'mousedown', 10, 1);
  send(zone, 'mousemove', 60, 1);
  expect(dragWindow).not.toHaveBeenCalled();
});
