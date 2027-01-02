import model from '../../../assets/cd/jewel-case.json';
import { multiply, perspective, translate, type Mat } from './matrix';
import { CAMERA, FRAGMENT, KIND, VERTEX } from './shaders';
import { placesOf, type Mouse, type Pose } from './stance';

/** Píxeles por unidad del modelo. */
export const UNIT = 169;
const NEAR = 4;
const FAR = 14;
const UNIFORMS = ['model', 'view', 'kind', 'color', 'solid', 'shown', 'image'] as const;

export type Skin = { cover: WebGLTexture; inside: WebGLTexture; disc: WebGLTexture; back: WebGLTexture };
/** `glow`: el canto se ilumina para indicar que se abre. */
export type Box = Pose & { skin: Skin; glow: boolean };

type Part = { count: number; points: WebGLBuffer; normals: WebGLBuffer };
type Rgb = [number, number, number];
const SHELL: [string, Rgb][] = [
  ['Rough Plastic', [0.085, 0.09, 0.1]],
  ['White', [0.1, 0.105, 0.115]],
  ['FileBase', [0.12, 0.125, 0.14]],
  ['Material.008', [0.2, 0.21, 0.23]],
];
const DARK: Rgb = [0.085, 0.09, 0.1];
const CLEAR: Rgb = [0.8, 0.86, 0.92];
const LIGHT: Rgb = [1.1, 1.15, 1.25];

/** Dos triángulos que cubren un cuadrado, de -1 a 1. */
const SQUARE = [[-1, -1], [1, 1], [1, -1], [-1, -1], [-1, 1], [1, 1]] as const;
/** El papel de la contraportada y el canto por donde se abre: el modelo no los trae. */
const EXTRAS = {
  'Extra/Paper': { normal: [0, 0, -1], spot: (a: number, b: number) => [a * 1.09, b * 0.985, -0.0524] },
  'Extra/Edge': { normal: [1, 0, 0], spot: (a: number, b: number) => [1.1024, b * 0.994, a * 0.054] },
};
/** Como el modelo: enteros que valen el doble al dibujarse. */
const packed = (values: number[], size: number) => new Uint8Array(new Int16Array(values.map((v) => Math.round((v / size) * 32767))).buffer);

const bytes = (text: string) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0));

/** Dibuja la caja y el disco con WebGL. */
export class Scene {
  private readonly parts = new Map<string, Part>();
  private readonly at: Record<(typeof UNIFORMS)[number], WebGLUniformLocation | null>;
  private readonly position: number;
  private readonly normal: number;

  private constructor(private readonly canvas: HTMLCanvasElement, private readonly gl: WebGLRenderingContext, program: WebGLProgram) {
    gl.useProgram(program);
    this.at = Object.fromEntries(UNIFORMS.map((name) => [name, gl.getUniformLocation(program, name)])) as typeof this.at;
    this.position = gl.getAttribLocation(program, 'position');
    this.normal = gl.getAttribLocation(program, 'normal');
    gl.enableVertexAttribArray(this.position);
    gl.enableVertexAttribArray(this.normal);
    for (const part of model.parts) {
      this.parts.set(`${part.o}/${part.m}`, { count: part.n, points: this.buffer(bytes(part.p)), normals: this.buffer(bytes(part.q)) });
    }
    for (const [name, { normal, spot }] of Object.entries(EXTRAS)) {
      const points = packed(SQUARE.flatMap(([a, b]) => spot(a, b)), 2);
      this.parts.set(name, { count: SQUARE.length, points: this.buffer(points), normals: this.buffer(packed(SQUARE.flatMap(() => normal), 1)) });
    }
    gl.enable(gl.DEPTH_TEST);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.clearColor(0, 0, 0, 0);
  }

  /** `null` si el equipo no puede dibujar en 3D. */
  static create(canvas: HTMLCanvasElement): Scene | null {
    const gl = canvas.getContext('webgl', { alpha: true, antialias: true, premultipliedAlpha: true });
    const program = gl?.createProgram();
    if (!gl || !program) return null;
    for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]] as const) {
      const shader = gl.createShader(type);
      if (!shader) return null;
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
    }
    gl.linkProgram(program);
    return gl.getProgramParameter(program, gl.LINK_STATUS) ? new Scene(canvas, gl, program) : null;
  }

  texture(source: HTMLCanvasElement): WebGLTexture {
    const { gl } = this;
    const texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, source);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return texture;
  }

  release(skin: Skin): void {
    Object.values(skin).forEach((texture) => this.gl.deleteTexture(texture));
  }

  /** `center`: dónde queda la caja dentro del lienzo. `mouse`, de -1 a 1, la inclina un poco. */
  render(boxes: Box[], center: { x: number; y: number }, mouse: Mouse): void {
    const { gl, canvas } = this;
    const { clientWidth: width, clientHeight: height } = canvas;
    if (width === 0 || height === 0) return;
    const density = Math.min(1.75, window.devicePixelRatio || 1);
    const pixels = { width: Math.round(width * density), height: Math.round(height * density) };
    if (canvas.width !== pixels.width || canvas.height !== pixels.height) Object.assign(canvas, pixels);
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const zoom = 2 * UNIT * CAMERA;
    const lens = perspective(zoom / width, zoom / height, (center.x / width) * 2 - 1, 1 - (center.y / height) * 2, NEAR, FAR);
    gl.uniformMatrix4fv(this.at.view, false, multiply(lens, translate(0, 0, -CAMERA)));
    [...boxes].sort((a, b) => a.z - b.z).forEach((box) => box.shown >= 0.01 && this.box(box, mouse));
  }

  private box(box: Box, mouse: Mouse): void {
    const { gl } = this;
    const { skin, shown } = box;
    const { box: base, lid, disc } = placesOf(box, mouse);
    for (const [material, color] of SHELL) this.draw(`Back/${material}`, KIND.plastic, base, color, 1, shown, skin.back);
    this.draw('Extra/Paper', KIND.plastic, base, DARK, 1, shown, skin.back);
    this.draw('Front/Cover', KIND.cover, lid, DARK, 1, shown, skin.cover);
    this.draw('Front/Cover', KIND.inside, lid, DARK, 1, shown, skin.inside);
    if (box.discShown > 0.01) {
      // Solo la cara que mira: al desvanecerse no se transparenta la de detrás.
      gl.enable(gl.CULL_FACE);
      this.draw('CD/Material.001', KIND.disc, disc, DARK, box.discShown, shown, skin.disc);
      this.draw('CD/Material.002', KIND.disc, disc, DARK, box.discShown, shown, skin.disc);
      gl.disable(gl.CULL_FACE);
    }
    gl.depthMask(false);
    this.draw('Back/Translucent', KIND.glass, base, CLEAR, 0.05, shown);
    this.draw('Front/Translucent', KIND.glass, lid, CLEAR, 0.05, shown);
    if (box.glow) this.draw('Extra/Edge', KIND.plastic, base, LIGHT, 0.55, shown);
    gl.depthMask(true);
  }

  private draw(name: string, kind: number, place: Mat, color: Rgb, solid: number, shown: number, image?: WebGLTexture): void {
    const { gl, at } = this;
    const part = this.parts.get(name);
    if (!part) return;
    if (image) gl.bindTexture(gl.TEXTURE_2D, image);
    gl.uniformMatrix4fv(at.model, false, place);
    gl.uniform1i(at.kind, kind);
    gl.uniform3fv(at.color, color);
    gl.uniform1f(at.solid, solid);
    gl.uniform1f(at.shown, shown);
    gl.bindBuffer(gl.ARRAY_BUFFER, part.points);
    gl.vertexAttribPointer(this.position, 3, gl.SHORT, true, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, part.normals);
    gl.vertexAttribPointer(this.normal, 3, gl.SHORT, true, 0, 0);
    gl.drawArrays(gl.TRIANGLES, 0, part.count);
  }

  private buffer(data: Uint8Array): WebGLBuffer {
    const { gl } = this;
    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    return buffer;
  }
}
