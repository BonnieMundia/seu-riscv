// scene.js - draws the board, the opened package and the die with plain WebGL 2.
// Units are millimetres, true scale: the board is 100 mm wide, the core on the die about 0.45 mm.
// Die: every cell is where LibreLane placed it; the metal inside a cell comes from the library's
// LEF file. Board, package, pads and bond wires are an illustration (see the "What is real" page).

const V = {
  sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
  mul: (a, s) => [a[0] * s, a[1] * s, a[2] * s],
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: (a) => Math.hypot(a[0], a[1], a[2]),
  norm: (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
};
const M = {
  mul(a, b) {
    const o = new Float32Array(16);
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++)
      o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
    return o;
  },
  persp(fov, asp, n, f) { const t = 1 / Math.tan(fov / 2); return new Float32Array([t / asp, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0]); },
  ortho(s, n, f) { return new Float32Array([1 / s, 0, 0, 0, 0, 1 / s, 0, 0, 0, 0, 2 / (n - f), 0, 0, 0, (f + n) / (n - f), 1]); },
  look(eye, at, up) {
    const z = V.norm(V.sub(eye, at)), x = V.norm(V.cross(up, z)), y = V.cross(z, x);
    return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -V.dot(x, eye), -V.dot(y, eye), -V.dot(z, eye), 1]);
  },
};

const LIGHTING = `
vec3 studio(vec3 d){                       // the room that shiny parts reflect
  vec3 c = mix(vec3(.05,.055,.07), vec3(.30,.33,.40), smoothstep(-.2,1.,d.y));
  float a = smoothstep(.72,.80,d.y)*smoothstep(.55,.45,abs(d.x+.15))*smoothstep(.62,.52,abs(d.z));
  float b = smoothstep(.10,.16,d.y)*smoothstep(.55,.45,d.y)*smoothstep(.80,.88,-d.x);
  return c + vec3(2.3,2.25,2.15)*a + vec3(.7,.85,1.2)*b;
}
vec3 shade(vec3 base, float metal, float rough, vec3 n, vec3 v, float sun){
  vec3 L = normalize(vec3(-.45,.85,.35)), h = normalize(L+v), r = reflect(-v,n);
  float nl = max(dot(n,L),0.), nh = max(dot(n,h),0.), nv = max(dot(n,v),.02);
  vec3 f0 = mix(vec3(.04), base, metal), f = f0+(1.-f0)*pow(1.-nv,5.)*(1.-rough*.7);
  float a = rough*rough+.002, dd = nh*nh*(a*a-1.)+1.;
  float spec = min(a*a/(3.14*dd*dd)*.25, 14.);
  vec3 env = mix(studio(r), vec3(.26,.28,.33), rough*.85);
  vec3 amb = mix(vec3(.17,.18,.21), vec3(.44,.47,.54), n.y*.5+.5);
  return base*(1.-metal)*(amb + nl*sun*1.5) + f*env + f0*spec*nl*sun*3.;
}
vec3 finish(vec3 c){ c = c*(2.51*c+.03)/(c*(2.43*c+.59)+.14); return pow(clamp(c,0.,1.), vec3(1./2.2)); }`;

const SHADERS = {
  part: [`#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec3 n;
layout(location=2) in mat4 m; layout(location=6) in vec4 color; layout(location=7) in vec3 mat;
uniform mat4 vp, sm; out vec3 wp, wn; out vec4 c; out vec3 mt; out vec4 sp;
void main(){ vec4 w = m*vec4(p,1.); wp = w.xyz;
  mat3 q = mat3(m); wn = normalize(mat3(q[0]/dot(q[0],q[0]), q[1]/dot(q[1],q[1]), q[2]/dot(q[2],q[2]))*n);
  c = color; mt = mat; sp = sm*w; gl_Position = vp*w; }`, `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec3 wp, wn; in vec4 c; in vec3 mt; in vec4 sp; uniform vec3 eye; uniform sampler2DShadow shadow; out vec4 o;
${LIGHTING}
float lit(){ vec3 s = sp.xyz*.5+.5; float t=0.; for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++) t += texture(shadow, vec3(s.xy+vec2(x,y)/2048., s.z-.0012)); return t/9.; }
void main(){ vec3 n = normalize(wn), v = normalize(eye-wp);
  o = vec4(finish(shade(c.rgb, mt.x, mt.y, n, v, lit()) + c.rgb*mt.z), c.a); }`],
  depth: [`#version 300 es
layout(location=0) in vec3 p; layout(location=2) in mat4 m; uniform mat4 vp; void main(){ gl_Position = vp*(m*vec4(p,1.)); }`,
    `#version 300 es
precision mediump float; void main(){}`],
  image: [`#version 300 es
layout(location=0) in vec3 p; uniform mat4 vp, sm; uniform vec4 rect; uniform float y; out vec2 uv; out vec3 wp; out vec4 sp;
void main(){ vec3 w = vec3(rect.x+(p.x+.5)*rect.z, y, rect.y+(p.z+.5)*rect.w); uv = vec2(p.x+.5, p.z+.5); wp = w; sp = sm*vec4(w,1.); gl_Position = vp*vec4(w,1.); }`, `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec2 uv; in vec3 wp; in vec4 sp; uniform sampler2D tex; uniform sampler2DShadow shadow; uniform vec3 eye; uniform float rough; out vec4 o;
${LIGHTING}
void main(){ vec4 t = texture(tex, uv); if(t.a<.02) discard; vec3 s = sp.xyz*.5+.5; float l=0.;
  for(int x=-1;x<=1;x++) for(int y=-1;y<=1;y++) l += texture(shadow, vec3(s.xy+vec2(x,y)*1.3/2048., s.z-.0012));
  vec3 b = pow(t.rgb, vec3(2.2)); float gold = smoothstep(.25,.5,b.r-b.b);
  o = vec4(finish(shade(b, gold*.9, mix(rough,.3,gold), vec3(0,1,0), normalize(eye-wp), l/9.)), t.a); }`],
  cell: [`#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec3 n;
layout(location=2) in vec4 place; layout(location=3) in vec4 live;       // x, z, width, kind | value, glow, wrong, dim
uniform mat4 vp; uniform vec3 half_; uniform float h, d;
out vec3 wp, wn; out vec2 uv; flat out float kind, width; flat out vec4 lv;
void main(){ vec3 w = vec3(place.x+(p.x+.5)*place.z, half_.y+(p.y+.5)*h, place.y+(p.z-.5)*d);
  wp = w; wn = n; uv = vec2((p.x+.5)*place.z, (p.z+.5)*d)*1e3; width = place.z*1e3; kind = place.w; lv = live; gl_Position = vp*vec4(w,1.); }`, `#version 300 es
precision highp float; in vec3 wp, wn; in vec2 uv; flat in float kind, width; flat in vec4 lv;
uniform vec3 eye; uniform vec3 colors[12]; uniform float dist; out vec4 o;
${LIGHTING}
float band(float x,float a,float b,float w){ return smoothstep(a-w,a+w,x)*(1.-smoothstep(b-w,b+w,x)); }
void main(){ vec3 base = colors[int(kind+.5)]; vec3 v = normalize(eye-wp), n = normalize(wn);
  vec3 c = base*(.30+.40*lv.x);
  float near = 1.-smoothstep(.03,.16,dist);                 // close up: show the transistors under the metal
  if(near>0. && n.y>.5){ float w = fwidth(uv.x)+.004;
    float diff = max(band(uv.y,.30,1.10,.02), band(uv.y,1.62,2.35,.02))*band(uv.x,.12,width-.12,.02);
    float gx = abs(fract(uv.x/.46)-.5)*.46, poly = (1.-smoothstep(.075-w,.075+w,gx))*band(uv.y,.12,2.6,.02)*band(uv.x,.2,width-.2,.02);
    vec3 s = mix(base*.16+vec3(.02,.022,.03), base*.42+vec3(.05), diff); s = mix(s, vec3(.42,.10,.09)+base*.08, poly*.75);
    float edge = min(min(uv.x,width-uv.x),min(uv.y,2.72-uv.y)); s = mix(base*.8, s, smoothstep(.0,.05,edge));
    c = mix(c, s*(.75+.7*lv.x), near); }
  vec3 col = shade(c, .06, .75, n, v, 1.)*.9 + base*lv.y*1.5;
  col = mix(col, vec3(1.1,.012,.03)*(near>0. ? .35+.65*dot(col,vec3(.6)) : 1.), lv.z*.94);
  col *= mix(1., .10, lv.w);
  o = vec4(finish(col),1.); }`],
  glow: [`#version 300 es
layout(location=0) in vec3 p; layout(location=2) in vec4 a; layout(location=3) in vec4 b; layout(location=4) in vec4 color;
uniform mat4 vp; uniform vec3 eye; out vec2 q; out vec4 c;               // a camera-facing streak from a to b
void main(){ vec3 A=a.xyz, B=b.xyz, mid = mix(A,B,p.x+.5), dir = B-A; float l = length(dir);
  vec3 f = normalize(eye-mid); vec3 u = l>1e-9 ? dir/l : normalize(cross(f, vec3(0,0,1)));
  vec3 s = normalize(cross(u,f)); vec3 w = mid + u*p.x*2.*a.w + s*p.z*2.*a.w;
  q = vec2(p.x,p.z)*2.; c = vec4(color.rgb, b.w); gl_Position = vp*vec4(w,1.); }`, `#version 300 es
precision highp float; in vec2 q; in vec4 c; out vec4 o;
void main(){ float r = c.a>1.5 ? abs(q.y) : length(q); float g = exp(-r*r*5.)*(1.-smoothstep(.8,1.,max(abs(q.x),abs(q.y)))*.9); float k = c.a>1.5 ? c.a-2. : c.a; o = vec4(c.rgb*g*k, 0.); }`],
};

class Scene {
  constructor(canvas) {
    const gl = this.gl = canvas.getContext("webgl2", { antialias: true, alpha: false, powerPreference: "high-performance" });
    if (!gl) throw new Error("no WebGL 2");
    this.canvas = canvas;
    this.p = {};
    for (const [k, [vs, fs]] of Object.entries(SHADERS)) this.p[k] = this.program(vs, fs, k);
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE);
    this.box = this.mesh(...Scene.boxMesh()); this.tube = this.mesh(...Scene.tubeMesh(18));
    this.cam = { at: [0, 1, 0], dist: 130, yaw: .5, pitch: .9 };
    this.goal = null;
    this.parts = { box: [], tube: [] };
    this.images = [];
    this.shadowMap();
    this.empty = { count: 0 };
  }

  program(vs, fs, name) {
    const gl = this.gl, p = gl.createProgram();
    for (const [t, s] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const sh = gl.createShader(t); gl.shaderSource(sh, s); gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw new Error(name + ": " + gl.getShaderInfoLog(sh));
      gl.attachShader(p, sh);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(name + ": " + gl.getProgramInfoLog(p));
    const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i).name.replace("[0]", ""); u[a] = gl.getUniformLocation(p, a); }
    return { p, u };
  }

  static boxMesh() {
    const v = [], f = [[0, 1, 2], [1, 2, 0], [2, 0, 1]];
    for (const [a, b, c] of f) for (const s of [-1, 1]) {
      const corner = (x, y) => { const p = [0, 0, 0], n = [0, 0, 0]; p[a] = s / 2; p[b] = x / 2; p[c] = y / 2; n[a] = s; return [...p, ...n]; };
      const q = s > 0 ? [[-1, -1], [1, -1], [1, 1], [-1, 1]] : [[-1, -1], [-1, 1], [1, 1], [1, -1]];
      for (const i of [0, 1, 2, 0, 2, 3]) v.push(...corner(...q[i]));
    }
    return [new Float32Array(v), 36];
  }
  static tubeMesh(n) {                                                     // unit cylinder along y
    const v = [], at = (i) => [Math.cos(2 * Math.PI * i / n), Math.sin(2 * Math.PI * i / n)];
    for (let i = 0; i < n; i++) {
      const [x0, z0] = at(i), [x1, z1] = at(i + 1);
      const s = (x, y, z) => v.push(x / 2, y, z / 2, x, 0, z);
      s(x0, -.5, z0); s(x0, .5, z0); s(x1, .5, z1); s(x0, -.5, z0); s(x1, .5, z1); s(x1, -.5, z1);
      for (const y of [-.5, .5]) {
        const t = [[0, 0], [x1, z1], [x0, z0]]; if (y < 0) t.reverse();
        for (const [x, z] of t) v.push(x / 2, y, z / 2, 0, y * 2, 0);
      }
    }
    return [new Float32Array(v), n * 12];
  }
  mesh(data, count) {
    const gl = this.gl, b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    return { b, count };
  }
  // attribs: [[location, size, offset in floats], ...] read from one interleaved instance buffer
  batch(mesh, data, stride, attribs, usage) {
    const gl = this.gl, vao = gl.createVertexArray(), b = gl.createBuffer();
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, mesh.b);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12);
    gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, usage || gl.STATIC_DRAW);
    for (const [loc, size, off] of attribs) {
      gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, stride * 4, off * 4); gl.vertexAttribDivisor(loc, 1);
    }
    gl.bindVertexArray(null);
    return { vao, b, verts: mesh.count, count: data.length / stride, stride };
  }
  refill(batch, data, usage) { const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, batch.b); gl.bufferData(gl.ARRAY_BUFFER, data, usage || gl.DYNAMIC_DRAW); batch.count = data.length / batch.stride; }
  drop(batch) { if (batch && batch.vao) { this.gl.deleteVertexArray(batch.vao); this.gl.deleteBuffer(batch.b); } }
  drawBatch(b) { if (!b || !b.count) return; const gl = this.gl; gl.bindVertexArray(b.vao); gl.drawArraysInstanced(gl.TRIANGLES, 0, b.verts, b.count); }

  static PART = [[2, 4, 0], [3, 4, 4], [4, 4, 8], [5, 4, 12], [6, 4, 16], [7, 3, 20]];
  // An axis-aligned box or upright cylinder: centre, size, colour, [metal, roughness, own light]
  static part(at, size, color, mat) {
    return [size[0], 0, 0, 0, 0, size[1], 0, 0, 0, 0, size[2], 0, at[0], at[1], at[2], 1, ...color.map((c) => c ** 2.2), 1, ...mat];
  }
  // A round bar from a to b
  static bar(a, b, d, color, mat) {
    const y = V.sub(b, a), l = V.len(y), u = V.norm(y), x = V.norm(V.cross(Math.abs(u[1]) > .9 ? [1, 0, 0] : [0, 1, 0], u)), z = V.cross(x, u);
    return [...V.mul(x, d), 0, ...y, 0, ...V.mul(z, d), 0, ...V.mul(V.add(a, b), .5), 1, ...color.map((c) => c ** 2.2), 1, ...mat];
  }

  shadowMap() {
    const gl = this.gl, t = this.shadowTex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, 2048, 2048);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    this.fbo = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, this.fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, t, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    const L = V.norm([-.45, .85, .35]);
    this.sm = M.mul(M.ortho(72, 10, 260), M.look(V.add(V.mul(L, 130), [6, 0, 4]), [6, 0, 4], [0, 1, 0]));
  }
  renderShadow() {
    const gl = this.gl; gl.bindFramebuffer(gl.FRAMEBUFFER, this.fbo); gl.viewport(0, 0, 2048, 2048); gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.useProgram(this.p.depth.p); gl.uniformMatrix4fv(this.p.depth.u.vp, false, this.sm);
    this.drawBatch(this.boxes); this.drawBatch(this.tubes);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }
  addImage(canvas, rect, y, rough) {
    const gl = this.gl, t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, canvas); gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE);
    const x = gl.getExtension("EXT_texture_filter_anisotropic"); if (x) gl.texParameterf(gl.TEXTURE_2D, x.TEXTURE_MAX_ANISOTROPY_EXT, 8);
    const im = { t, rect, y, rough }; this.images.push(im); return im;
  }

  // Parts that never move. Called again when another chip is put in the socket.
  setParts(boxes, tubes) {
    this.drop(this.boxes); this.drop(this.tubes);
    this.boxes = this.batch(this.box, new Float32Array(boxes.flat()), 23, Scene.PART);
    this.tubes = this.batch(this.tube, new Float32Array(tubes.flat()), 23, Scene.PART);
    this.renderShadow();
  }
  setLive(list) { const d = new Float32Array(list.flat()); if (!this.live) this.live = this.batch(this.box, d, 23, Scene.PART, this.gl.DYNAMIC_DRAW); else this.refill(this.live, d); }
  setCells(place, live) {
    this.drop(this.cells);
    const gl = this.gl;
    this.cells = this.batch(this.box, place, 4, [[2, 4, 0]]);
    this.cellLive = gl.createBuffer();
    gl.bindVertexArray(this.cells.vao); gl.bindBuffer(gl.ARRAY_BUFFER, this.cellLive); gl.bufferData(gl.ARRAY_BUFFER, live, gl.DYNAMIC_DRAW);
    gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3, 4, gl.UNSIGNED_BYTE, true, 0, 0); gl.vertexAttribDivisor(3, 1);
    gl.bindVertexArray(null);
  }
  updateCells(live) { const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, this.cellLive); gl.bufferSubData(gl.ARRAY_BUFFER, 0, live); }
  setMetal(list) { const d = new Float32Array(list); if (!this.metal) this.metal = this.batch(this.box, d, 23, Scene.PART, this.gl.DYNAMIC_DRAW); else this.refill(this.metal, d); }
  setGlow(list) { const d = new Float32Array(list); if (!this.glow) this.glow = this.batch(this.box, d, 12, [[2, 4, 0], [3, 4, 4], [4, 4, 8]], this.gl.DYNAMIC_DRAW); else this.refill(this.glow, d); }

  // ---- camera ----
  fly(to, seconds) { this.goal = { from: { ...this.cam, at: [...this.cam.at] }, to: { ...this.cam, ...to }, t: 0, s: seconds || 1.6 }; }
  moveCamera(dt) {
    const g = this.goal; if (!g) return;
    g.t = Math.min(1, g.t + dt / g.s);
    const e = g.t < .5 ? 4 * g.t ** 3 : 1 - (-2 * g.t + 2) ** 3 / 2, c = this.cam;
    c.dist = Math.exp(Math.log(g.from.dist) * (1 - e) + Math.log(g.to.dist) * e);
    // Move the aim point in step with the distance, so that a deep zoom stays on its target.
    const same = Math.abs(g.from.dist - g.to.dist) < 1e-9, k = same ? e : (g.from.dist - c.dist) / (g.from.dist - g.to.dist);
    c.at = V.add(V.mul(g.from.at, 1 - k), V.mul(g.to.at, k));
    c.yaw = g.from.yaw + (g.to.yaw - g.from.yaw) * e; c.pitch = g.from.pitch + (g.to.pitch - g.from.pitch) * e;
    if (g.t >= 1) this.goal = null;
  }
  eye() { const c = this.cam; return V.add(c.at, V.mul([Math.sin(c.yaw) * Math.cos(c.pitch), Math.sin(c.pitch), Math.cos(c.yaw) * Math.cos(c.pitch)], c.dist)); }
  matrices() {
    const c = this.cam, a = this.canvas.width / this.canvas.height; this.E = this.eye();
    this.P = M.persp(.62, a, c.dist * .04, c.dist * 8 + 300); this.view = M.look(this.E, c.at, [0, 1, 0]); this.vp = M.mul(this.P, this.view);
  }
  project(p) {                                                             // world -> CSS pixels, or null if behind
    const m = this.vp, w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15]; if (w <= 0) return null;
    const x = (m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12]) / w, y = (m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13]) / w;
    return [(x * .5 + .5) * this.canvas.clientWidth, (.5 - y * .5) * this.canvas.clientHeight];
  }
  ground(px, py, y) {                                                      // CSS pixel -> point at height y
    const c = this.cam, z = V.norm(V.sub(this.E, c.at)), x = V.norm(V.cross([0, 1, 0], z)), u = V.cross(z, x), t = Math.tan(.31);
    const a = (px / this.canvas.clientWidth * 2 - 1) * t * this.canvas.width / this.canvas.height, b = (1 - py / this.canvas.clientHeight * 2) * t;
    const d = V.add(V.add(V.mul(x, a), V.mul(u, b)), V.mul(z, -1)); if (d[1] >= -1e-6) return null;
    return V.add(this.E, V.mul(d, (y - this.E[1]) / d[1]));
  }

  draw() {
    const gl = this.gl, dpr = Math.min(window.devicePixelRatio || 1, 2), w = Math.round(this.canvas.clientWidth * dpr), h = Math.round(this.canvas.clientHeight * dpr);
    if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; }
    this.matrices();
    gl.viewport(0, 0, w, h); gl.clearColor(.035, .04, .055, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.shadowTex); gl.activeTexture(gl.TEXTURE0);
    const use = (k) => { const s = this.p[k]; gl.useProgram(s.p); gl.uniformMatrix4fv(s.u.vp, false, this.vp); if (s.u.eye) gl.uniform3fv(s.u.eye, this.E); if (s.u.sm) gl.uniformMatrix4fv(s.u.sm, false, this.sm); if (s.u.shadow) gl.uniform1i(s.u.shadow, 1); return s.u; };
    use("part"); this.drawBatch(this.boxes); this.drawBatch(this.tubes); this.drawBatch(this.live);
    let u = use("image"); gl.uniform1i(u.tex, 0); gl.bindVertexArray(this.boxes.vao); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    for (const im of this.images) { gl.bindTexture(gl.TEXTURE_2D, im.t); gl.uniform4fv(u.rect, im.rect); gl.uniform1f(u.y, im.y); gl.uniform1f(u.rough, im.rough); gl.drawArrays(gl.TRIANGLES, 18, 6); }
    gl.disable(gl.BLEND);
    if (this.cells && this.cam.dist < 60) {
      u = use("cell"); gl.uniform3f(u.half_, 0, this.die.y, 0); gl.uniform1f(u.h, this.die.cellHeight); gl.uniform1f(u.d, this.die.row); gl.uniform1f(u.dist, this.cam.dist); gl.uniform3fv(u.colors, this.die.colors);
      this.drawBatch(this.cells);
      if (this.cam.dist < .16) { use("part"); this.drawBatch(this.metal); }
    }
    if (this.glow && this.glow.count) {
      use("glow"); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.depthMask(false); gl.disable(gl.CULL_FACE);
      gl.bindVertexArray(this.glow.vao); gl.drawArraysInstanced(gl.TRIANGLES, 18, 6, this.glow.count);
      gl.depthMask(true); gl.disable(gl.BLEND); gl.enable(gl.CULL_FACE);
    }
    gl.bindVertexArray(null);
  }
}
