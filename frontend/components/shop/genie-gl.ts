/** Draws the genie. One picture on a fine grid of points, moved by the graphics card, so he can pour out of the portal,
 *  spin, wave, turn his head, blink and sway without any film or 3D file. Lengths in the shaders are pixels of the 1380 × 1840 original. */
const VERT = `
attribute vec2 a; uniform vec2 C, M, L; uniform vec4 B; uniform float t, p, wave, hand, talk; varying vec2 u; varying float e;
const vec2 S = vec2(1380., 1840.);
vec2 turn(vec2 q, vec2 c, float r) { vec2 d = q - c; float s = sin(r), k = cos(r); return c + vec2(d.x * k - d.y * s, d.x * s + d.y * k); }
void main() {
  u = a; vec2 q = a * S, o = q;
  float edge = 1135. - max(0., o.y - 795.) * .5;
  float arm = smoothstep(edge - 20., edge + 30., o.x) * (1. - smoothstep(900., 1010., o.y));
  q = turn(q, vec2(1115., 950.), wave * arm);
  float head = (1. - smoothstep(500., 615., o.y)) * (1. - smoothstep(965., 1040., o.x));
  q = turn(q, vec2(720., 600.), L.x * .05 * head); q += vec2(L.x * 16., L.y * 9.) * head;
  q.y += talk * 9. * smoothstep(452., 500., o.y) * (1. - smoothstep(540., 600., o.y)) * (1. - smoothstep(250., 330., abs(o.x - 700.)));
  float left = (1. - smoothstep(205., 340., o.x)) * smoothstep(780., 860., o.y) * (1. - smoothstep(1130., 1200., o.y));
  q = turn(q, vec2(300., 1040.), hand * left);
  float tail = pow(smoothstep(1270., 1840., o.y), 1.25);
  q.x += sin(t * 1.9 - o.y * .0062) * 46. * tail; q.y += cos(t * 1.5 + o.x * .006) * 14. * tail;
  e = clamp(p * 1.6 - .6 * a.y, 0., 1.);
  float g = e * e * (3. - 2. * e), b = e - 1., rise = 1. + 2.1 * b * b * b + 1.1 * b * b;
  vec2 at = B.xy + q / S * B.zw; float mid = B.x + B.z * .52;
  float wide = mix(.05, 1., pow(g, 1.5)) * mix(cos((1. - g) * 10. - a.y * 3.), 1., smoothstep(.72, 1., g));
  float axis = mix(M.x, mid, smoothstep(.05, .9, e)) + sin(a.y * 8. - t * 9.) * .15 * B.z * (1. - g) * smoothstep(0., .25, e);
  vec2 v = vec2(axis + (at.x - mid) * wide, mix(M.y, at.y, rise));
  gl_Position = vec4(v.x / C.x * 2. - 1., 1. - v.y / C.y * 2., 0., 1.);
}`;
const FRAG = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D T; uniform float t, blink; varying vec2 u; varying float e;
const vec2 S = vec2(1380., 1840.);
vec3 lid(vec2 q, vec2 c, vec2 r, vec3 was) {
  vec2 d = (q - c) / r; if (blink < .02 || abs(d.x) >= 1.) return was;
  float h = r.y * sqrt(1. - d.x * d.x), top = c.y - h, low = mix(top, c.y + h, blink);
  if (q.y < top - 1. || q.y > low) return was;
  return vec3(u.x, (top - 14. + 11. * (q.y - top) / max(low - top, 1.)) / S.y, max(was.z, smoothstep(low - 5., low - 1., q.y)));
}
void main() {
  vec2 q = u * S; vec3 w = lid(q, vec2(625., 316.), vec2(39., 18.), vec3(u, 0.)); w = lid(q, vec2(770., 302.), vec2(41., 19.), w);
  vec4 c = texture2D(T, w.xy); c.rgb *= 1. - .75 * w.z;
  float tail = smoothstep(1300., 1430., q.y), flow = pow(max(0., sin(q.y * .011 + q.x * .006 - t * 2.4)), 6.);
  c.rgb += tail * c.a * flow * vec3(.16, .34, .36);
  vec3 smoke = mix(vec3(.08, .34, .98), vec3(.36, .92, 1.), .5 + .5 * sin(q.y * .016 + q.x * .01 - t * 8.));
  c.rgb = mix(smoke * c.a, c.rgb, smoothstep(.62, .98, e)); c *= smoothstep(0., .1, e);
  gl_FragColor = c;
}`;

export type Pose = { t: number; p: number; wave: number; hand: number; talk: number; blink: number; lean: [number, number]; box: [number, number, number, number]; mouth: [number, number]; size: [number, number] };
export type Drawer = { canvas: HTMLCanvasElement; draw: (o: Pose) => void; free: () => void };

export function drawer(image: HTMLImageElement, scale: number): Drawer | null {
  const canvas = document.createElement("canvas"), gl = canvas.getContext("webgl", { premultipliedAlpha: true, antialias: true });
  if (!gl) return null;
  const program = gl.createProgram();
  for (const [kind, source] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]] as const) { const s = gl.createShader(kind)!; gl.shaderSource(s, source); gl.compileShader(s); gl.attachShader(program, s); }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
  gl.useProgram(program);
  const X = 46, Y = 72, points: number[] = [], faces: number[] = [];
  for (let y = 0; y <= Y; y++) for (let x = 0; x <= X; x++) points.push(x / X, y / Y);
  for (let y = 0; y < Y; y++) for (let x = 0; x < X; x++) { const i = y * (X + 1) + x; faces.push(i, i + 1, i + X + 1, i + 1, i + X + 2, i + X + 1); }
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(points), gl.STATIC_DRAW);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(faces), gl.STATIC_DRAW);
  const a = gl.getAttribLocation(program, "a"); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
  for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  const at = Object.fromEntries(["C", "M", "L", "B", "t", "p", "wave", "hand", "talk", "blink"].map((k) => [k, gl.getUniformLocation(program, k)]));
  return {
    canvas,
    draw(o) {
      const w = Math.round(o.size[0] * scale), h = Math.round(o.size[1] * scale);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniform2f(at.C, ...o.size); gl.uniform2f(at.M, ...o.mouth); gl.uniform2f(at.L, ...o.lean); gl.uniform4f(at.B, ...o.box);
      for (const k of ["t", "p", "wave", "hand", "talk", "blink"] as const) gl.uniform1f(at[k], o[k]);
      gl.drawElements(gl.TRIANGLES, faces.length, gl.UNSIGNED_SHORT, 0);
    },
    free() { gl.getExtension("WEBGL_lose_context")?.loseContext(); },
  };
}
