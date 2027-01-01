/** Matrices de 4x4 por columnas, como las espera WebGL. */
export type Mat = Float32Array;

export function multiply(a: Mat, b: Mat): Mat {
  const out = new Float32Array(16);
  for (let column = 0; column < 4; column++) {
    for (let row = 0; row < 4; row++) {
      let sum = 0;
      for (let k = 0; k < 4; k++) sum += (a[k * 4 + row] ?? 0) * (b[column * 4 + k] ?? 0);
      out[column * 4 + row] = sum;
    }
  }
  return out;
}

export const chain = (first: Mat, ...rest: Mat[]): Mat => rest.reduce(multiply, first);

export const translate = (x: number, y: number, z: number): Mat =>
  new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]);

export const scale = (s: number): Mat => new Float32Array([s, 0, 0, 0, 0, s, 0, 0, 0, 0, s, 0, 0, 0, 0, 1]);

export function rotateX(angle: number): Mat {
  const c = Math.cos(angle);
  const s = Math.sin(angle);
  return new Float32Array([1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]);
}

export function rotateY(angle: number): Mat {
  const c = Math.cos(angle);
  const s = Math.sin(angle);
  return new Float32Array([c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]);
}

/** Perspectiva con el centro de giro desplazado a `ox`, `oy` (de -1 a 1). */
export function perspective(zx: number, zy: number, ox: number, oy: number, near: number, far: number): Mat {
  const depth = far - near;
  return new Float32Array([zx, 0, 0, 0, 0, zy, 0, 0, -ox, -oy, -(far + near) / depth, -1, 0, 0, (-2 * far * near) / depth, 0]);
}
