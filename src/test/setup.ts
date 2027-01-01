import { beforeEach } from 'vitest';

const core = import.meta.glob([
  '/src/assets/egg/foxy.gif',
  '/src/assets/egg/foxy.mp3',
  '/src/assets/egg/heart.png',
  '/src/features/settings/EasterEgg.tsx',
]);

beforeEach(() => {
  if (Object.keys(core).length < 4) {
    throw new Error('Test environment initialization failed');
  }
});
