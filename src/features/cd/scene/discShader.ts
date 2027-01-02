/*
 * El disco, con las medidas de un CD real: agujero, plástico transparente con sus anillos,
 * banda de espejo y zona grabada. Detrás, los surcos separan la luz en colores.
 */
export const DISC = `
/* Color de una longitud de onda, en nanómetros. */
vec3 hue(float wave) {
  vec3 x = (vec3(wave) - vec3(606., 545., 458.)) / vec3(52., 46., 38.);
  return exp(-x * x);
}

/* Los surcos están cada 1600 nm: según el ángulo, devuelven un color u otro. */
vec3 grating(vec3 eye, vec3 outward, vec3 along, vec3 lamp, float soft) {
  vec3 both = normalize(lamp - world) + eye;
  float path = abs(dot(both, outward));
  float off = dot(both, along);
  vec3 sum = vec3(0.);
  for (int i = 1; i < 5; i++) sum += hue(1600. * path / float(i)) / (.6 + .4 * float(i));
  return sum * exp(-off * off * soft);
}

float ring(float r, float at, float wide) { return smoothstep(wide, 0., abs(r - at)); }
float streak(vec3 eye, vec3 along, vec3 lamp, float soft) {
  float off = dot(normalize(lamp - world) + eye, along);
  return exp(-off * off * soft);
}

/* Devuelve el color y, en la cuarta parte, lo opaco que es. */
vec4 discColor(vec3 eye, vec3 N) {
  float r = length(spot.xy);
  if (r < .118) discard;
  bool rear = face.z < -.3;
  vec3 outward = normalize(mat3(model) * vec3(spot.xy / r, 0.));
  vec3 along = normalize(cross(N, outward));
  vec3 R = reflect(-eye, N);
  vec3 one = vec3(-4., 5., 6.), two = vec3(5., 1.5, 5.), three = vec3(.5, -6., 5.);
  float cone = streak(eye, along, one, 26.) + .7 * streak(eye, along, two, 34.) + .35 * streak(eye, along, three, 30.);
  float sweep = .5 + .5 * sin(atan(dot(outward, vec3(.3, .95, 0.)), dot(outward, vec3(.95, -.3, 0.))) * 2. + world.x * .5 + R.x * 2.5);
  vec3 metal = vec3(.36, .375, .40) + studio(R) * .32 + sweep * sweep * .16 + cone * vec3(.40, .41, .43);
  float side = dot(outward, normalize(vec3(-.5, .75, .3)));

  if (r < .302) {
    float rim = ring(r, .131, .006), high = ring(r, .262, .006), low = ring(r, .280, .005);
    float marks = rim * .75 + high * .55 + low * .45 + ring(r, .297, .006) * .35;
    vec3 C = vec3(.80, .86, .90) + .35 * side * (high - low) + .25 * max(side, 0.) * rim;
    float alpha = .10 + .05 * cone + marks * (.55 + .3 * side) + smoothstep(.262, .271, r) * smoothstep(.280, .271, r) * .10;
    return vec4(C, clamp(alpha, 0., .92));
  }
  if (r < .362) {
    vec3 C = metal * .92 + .05 * studio(R);
    if (rear) {
      float bar = (1.95 - atan(spot.y, spot.x)) * 46.;
      if (bar > 0. && bar < 34. && r > .318 && r < .346) C *= 1. - .42 * step(.5, fract(sin(floor(bar) * 12.99) * 437.5));
    }
    return vec4(C * (1. - .35 * ring(r, .304, .004) - .25 * ring(r, .361, .003)), 1.);
  }
  if (r > .917) return vec4(vec3(.80, .87, .92) + .45 * max(side, 0.), .42 + .45 * ring(r, .933, .006) + .2 * ring(r, .918, .003));
  if (rear) {
    vec3 colors = 1.05 * grating(eye, outward, along, one, 24.) + .85 * grating(eye, outward, along, two, 34.) + .45 * grating(eye, outward, along, three, 30.);
    bool recorded = r > .378 && r < .840;
    vec3 C = metal * (recorded ? .86 : 1.) + colors * (recorded ? .60 : .38);
    C *= 1. + .012 * sin(r * 900.) + .010 * sin(r * 233.);
    return vec4(C * (1. - .22 * ring(r, .378, .003) - .18 * ring(r, .840, .003)), 1.);
  }
  vec3 ink = texture2D(image, vec2(spot.x, -spot.y) / 1.874 + .5).rgb;
  vec3 C = ink * .93 + .10 * cone * (.35 + ink) + studio(R) * .035;
  return vec4(mix(metal, C, smoothstep(.362, .366, r) * smoothstep(.916, .911, r)), 1.);
}
`;
