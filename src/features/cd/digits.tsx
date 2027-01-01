import styles from './walkman.module.css';

/** Segmentos encendidos de cada número, como en una pantalla de cristal líquido. */
const LIT: Record<string, string> = { 0: 'abcdef', 1: 'bc', 2: 'abged', 3: 'abgcd', 4: 'fgbc', 5: 'afgcd', 6: 'afgedc', 7: 'abc', 8: 'abcdefg', 9: 'abcdfg' };
const LINE: Record<string, string> = { a: 'M2 1h6', b: 'M9 2v5', c: 'M9 9v5', d: 'M2 15h6', e: 'M1 9v5', f: 'M1 2v5', g: 'M2 8h6' };

export function Digits({ text }: { text: string }) {
  let x = 0;
  const shapes = [...text].map((char) => {
    const at = x;
    x += char === ':' ? 4 : char === '-' ? 11 : 13;
    const path = char === ':' ? 'M1 5v1.5M1 10.5v1.5' : char === '-' ? 'M2 8h5' : [...(LIT[char] ?? '')].map((name) => LINE[name]).join('');
    return <path key={at} transform={`translate(${at})`} d={path} />;
  });
  return (
    <svg className={styles.digits} viewBox={`-1 0 ${x} 16`} role="img" aria-label={text}>
      {shapes}
    </svg>
  );
}
