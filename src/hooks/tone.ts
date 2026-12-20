/** Color de relleno estable para portadas que aún no existen. */
export function toneOf(id: string): number {
  let sum = 0;
  for (let i = 0; i < id.length; i++) sum = (sum + id.charCodeAt(i)) % 4;
  return sum + 1;
}
