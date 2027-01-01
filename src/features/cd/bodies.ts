import blue from '../../assets/cd/cdlid-3.webp';
import black from '../../assets/cd/cdlid-1.webp';
import lime from '../../assets/cd/cdlid-4.webp';
import pink from '../../assets/cd/cdlid-2.webp';
import silver from '../../assets/cd/cdlid-0.webp';

/** Los colores del walkman; en los oscuros, los rótulos van en claro. */
const BODY = [
  { url: silver, dark: false },
  { url: black, dark: true },
  { url: pink, dark: false },
  { url: blue, dark: false },
  { url: lime, dark: false },
];

export const bodyOf = (index: number) => BODY[index] ?? { url: silver, dark: false };
