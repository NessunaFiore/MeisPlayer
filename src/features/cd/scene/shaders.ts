/** Distancia de la cámara a la caja. */
export const CAMERA = 9;

/** Qué se pinta con cada pieza del modelo. */
export const KIND = { cover: 1, disc: 2, plastic: 3, glass: 4, inside: 6 } as const;

export const VERTEX = `
attribute vec3 position, normal;
uniform mat4 model, view;
varying vec3 spot, turned, world, face;
void main() {
  spot = position * 2.0;
  face = normal;
  vec4 placed = model * vec4(spot, 1.0);
  world = placed.xyz;
  turned = mat3(model) * normal;
  gl_Position = view * placed;
}`;

/* Un estudio con dos luces: da los reflejos del plástico y el arcoíris del disco. */
export const FRAGMENT = `
precision highp float;
varying vec3 spot, turned, world, face;
uniform int kind;
uniform vec3 color;
uniform float solid, shown;
uniform sampler2D image;

vec3 studio(vec3 r) {
  float window = smoothstep(-.75, -.55, r.x) * smoothstep(.05, -.15, r.x) * smoothstep(.15, .35, r.y) * smoothstep(.95, .75, r.y);
  float side = smoothstep(.55, .7, r.x) * smoothstep(.95, .8, r.x) * smoothstep(-.5, -.2, r.y) * smoothstep(.8, .5, r.y);
  return mix(vec3(.10, .12, .16), vec3(.52, .58, .66), r.y * .5 + .5) + window * 1.5 + side * .7;
}

void main() {
  vec3 N = normalize(turned);
  vec3 eye = normalize(vec3(0., 0., ${CAMERA}.) - world);
  bool inner = dot(N, eye) > 0.;
  if (!inner) N = -N;
  vec3 R = reflect(-eye, N);
  float edge = .04 + .96 * pow(1. - max(dot(N, eye), 0.), 5.);
  vec3 L = normalize(vec3(-.45, .75, .8));
  float lit = .42 + .68 * max(dot(N, L), 0.);
  vec3 C = color;
  float alpha = solid;
  vec3 shine = studio(R) * edge;

  if (kind == ${KIND.cover} || kind == ${KIND.inside}) {
    if (inner != (kind == ${KIND.inside})) discard;
    C = texture2D(image, vec2((spot.x + .907) / 1.994, (.992 - spot.y) / 1.985)).rgb;
    shine = vec3(0.);
  } else if (kind == ${KIND.disc}) {
    float r = length(spot.xy);
    if (r < .118) discard;
    vec3 along = normalize(vec3(-spot.y, spot.x, 0.));
    float glow = pow(max(0., 1. - abs(dot(along, normalize(L + eye)))), 26.)
      + .6 * pow(max(0., 1. - abs(dot(along, normalize(vec3(.7, -.35, .7) + eye)))), 30.);
    vec3 rainbow = .5 + .5 * cos(6.283 * (r * 1.6 + vec3(0., .33, .67)) + spot.x * 2.);
    if (face.z < -.3) C = vec3(.62, .65, .7) + rainbow * glow * .9;
    else if (r < .19) { C = vec3(.86, .89, .93); alpha *= .55; }
    else if (r < .33) { C = vec3(.80, .83, .87) + .12 * sin(r * 240.) + glow * .5; alpha *= .82; }
    else C = texture2D(image, vec2(spot.x, -spot.y) / 1.874 + .5).rgb * .9 + (rainbow * .5 + .5) * glow * .2;
    if (r > .915) C = vec3(.86, .9, .95) + glow;
  } else if (kind == ${KIND.plastic}) {
    if (face.z < -.9 && spot.z < -.045) {
      C = texture2D(image, vec2((1.1 - spot.x) / 2.2, (.991 - spot.y) / 1.982)).rgb;
      lit = 1.;
    } else if (spot.x < -.88) C *= .75 + .5 * smoothstep(.35, .5, abs(fract(spot.y * 13.) - .5));
  }

  bool printed = kind == ${KIND.cover} || kind == ${KIND.disc} || kind == ${KIND.inside};
  C *= printed ? mix(1., lit, .22) : lit;

  if (kind == ${KIND.glass}) {
    if (abs(face.z) > .9) {
      float e = world.x * .8 + world.y * .55 - R.x * 1.6;
      shine += .11 * (smoothstep(.1, .16, e) * smoothstep(.62, .56, e) + .6 * smoothstep(.72, .76, e) * smoothstep(.9, .86, e));
    }
    float cover = clamp(edge * 1.7 + dot(shine, vec3(.33)) * 2.2 + alpha, 0., .9);
    gl_FragColor = vec4((C * alpha + shine * 1.9) * shown, cover * shown);
    return;
  }
  gl_FragColor = vec4((C + shine) * alpha * shown, alpha * shown);
}`;
