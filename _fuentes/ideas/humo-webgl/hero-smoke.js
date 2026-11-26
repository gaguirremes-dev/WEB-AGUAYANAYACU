/*
Yana Yacu hero smoke: blue/white mist driven by a WebGL fluid simulation.

Derived from WebGL-Fluid-Simulation by Pavel Dobryakov
https://github.com/PavelDoGreat/WebGL-Fluid-Simulation (script.js)
Trimmed: no GUI, no pointer/keyboard input, no bloom/sunrays/shading. Splats are
injected by code (emitters). Original licence below.

MIT License

Copyright (c) 2017 Pavel Dobryakov

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
(function () {
'use strict';

/* ---------- TUNING (all emitter coordinates are % of the hero art board, y from the top) ---------- */
var CFG = {
  SIM: 96,              // simulation grid height (width = SIM * board aspect)
  DYE: 512,             // dye grid height
  MAX_W: 960,           // max drawing-buffer width
  FPS: 30,              // frame cap (simulation uses a fixed step)
  DENSITY_DISSIPATION: 0.9,    // 1/s: higher = smoke fades sooner
  VELOCITY_DISSIPATION: 1.0, 
  PRESSURE: 0.8,
  PRESSURE_ITERATIONS: 18,
  CURL: 10,             // vorticity: swirl strength
  INTENSITY: 1,         // global multiplier for all emitters (also see CSS --smoke-int)
  MIST:   { k: 1,   x: [53, 77], y: [76, 85], every: [0.10, 0.24], up: [8, 14], radius: [0.0022, 0.0045], amount: 0.45 },
  FALL:   { k: 1,   x: [80, 91], y: [68, 80], every: [0.08, 0.16], vx: [3, 7], vy: [-6, -2], radius: [0.0018, 0.0036], amount: 0.3 },
  RIVER:  { k: 1,   y: [88, 95], every: [2.0, 4.2], speed: [0.20, 0.32], life: [2.2, 3.4], radius: [0.00035, 0.00065], amount: 0.6, max: 3 }
};
var ASPECT = 1672 / 941;

function boot() {
  var hero = document.getElementById('inicio');
  var board = hero && hero.querySelector('.hero-board');
  if (!board) return;
  var canvas = document.createElement('canvas');
  canvas.className = 'hero-smoke';
  canvas.setAttribute('aria-hidden', 'true');
  var after = board.querySelector('.hero-fx');
  board.insertBefore(canvas, after ? after.nextSibling : board.firstChild);
  function kill() { stop(); if (canvas.parentNode) canvas.parentNode.removeChild(canvas); hero.classList.remove('smoke-on'); }

  var gl, ext, isGL2, running = false, raf = 0, visible = true, ready = false, quality = 1, frames = 0, lastRaw = 0, rawSum = 0, lastStep = 0, stage = 0, clock = 0;
  var forced = /[?&]smoke=force/.test(location.search);
  var dye, velocity, divergence, curl, pressure, P = {};

  try { if (!init()) return kill(); } catch (e) { if (window.console) console.warn('hero-smoke off:', e); return kill(); }

  /* ---------- WebGL setup ---------- */
  function init() {
    var params = { alpha: true, premultipliedAlpha: true, depth: false, stencil: false, antialias: false, preserveDrawingBuffer: false, powerPreference: 'low-power' };
    var w = Math.max(360, Math.min(Math.round(canvas.clientWidth * Math.min(window.devicePixelRatio || 1, 1.25) * 0.5), CFG.MAX_W)) * quality;
    canvas.width = Math.round(w); canvas.height = Math.round(w / ASPECT);
    gl = canvas.getContext('webgl2', params);
    isGL2 = !!gl;
    if (!gl) gl = canvas.getContext('webgl', params);
    if (!gl) return false;
    var half, lin;
    if (isGL2) { gl.getExtension('EXT_color_buffer_float'); lin = gl.getExtension('OES_texture_float_linear'); }
    else { half = gl.getExtension('OES_texture_half_float'); lin = gl.getExtension('OES_texture_half_float_linear'); }
    if (!isGL2 && !half) return false;
    var type = isGL2 ? gl.HALF_FLOAT : half.HALF_FLOAT_OES;
    var fRGBA = isGL2 ? fmt(gl.RGBA16F, gl.RGBA, type) : fmt(gl.RGBA, gl.RGBA, type);
    var fRG = isGL2 ? fmt(gl.RG16F, gl.RG, type) : fRGBA;
    var fR = isGL2 ? fmt(gl.R16F, gl.RED, type) : fRGBA;
    if (!fRGBA || !fRG || !fR) return false;
    ext = { type: type, lin: !!lin, fRGBA: fRGBA, fRG: fRG, fR: fR };
    gl.clearColor(0, 0, 0, 0);

    var vs = sh(gl.VERTEX_SHADER, 'precision highp float;attribute vec2 aPosition;varying vec2 vUv,vL,vR,vT,vB;uniform vec2 texelSize;' +
      'void main(){vUv=aPosition*.5+.5;vL=vUv-vec2(texelSize.x,0.);vR=vUv+vec2(texelSize.x,0.);vT=vUv+vec2(0.,texelSize.y);vB=vUv-vec2(0.,texelSize.y);gl_Position=vec4(aPosition,0.,1.);}');
    var N = 'precision mediump float;precision mediump sampler2D;varying highp vec2 vUv,vL,vR,vT,vB;';
    var H = 'precision highp float;precision highp sampler2D;varying vec2 vUv,vL,vR,vT,vB;';
    P.clear = prog(vs, N + 'uniform sampler2D uTexture;uniform float value;void main(){gl_FragColor=value*texture2D(uTexture,vUv);}');
    P.splat = prog(vs, H + 'uniform sampler2D uTarget;uniform float aspectRatio,radius;uniform vec3 color;uniform vec2 point;' +
      'void main(){vec2 p=vUv-point;p.x*=aspectRatio;vec3 s=exp(-dot(p,p)/radius)*color;gl_FragColor=vec4(texture2D(uTarget,vUv).xyz+s,1.);}');
    P.advect = prog(vs, H + 'uniform sampler2D uVelocity,uSource;uniform vec2 texelSize,dyeTexelSize;uniform float dt,dissipation,sink;' +
      'vec4 bilerp(sampler2D s,vec2 uv,vec2 t){vec2 st=uv/t-.5;vec2 i=floor(st);vec2 f=fract(st);' +
      'vec4 a=texture2D(s,(i+vec2(.5,.5))*t);vec4 b=texture2D(s,(i+vec2(1.5,.5))*t);vec4 c=texture2D(s,(i+vec2(.5,1.5))*t);vec4 d=texture2D(s,(i+vec2(1.5,1.5))*t);return mix(mix(a,b,f.x),mix(c,d,f.x),f.y);}' +
      'void main(){\n#ifdef MANUAL_FILTERING\nvec2 c=vUv-dt*bilerp(uVelocity,vUv,texelSize).xy*texelSize;vec4 r=bilerp(uSource,c,dyeTexelSize);\n#else\nvec2 c=vUv-dt*texture2D(uVelocity,vUv).xy*texelSize;vec4 r=texture2D(uSource,c);\n#endif\n' +
      'float d=1.+(dissipation+sink*smoothstep(.8,1.,vUv.x))*dt;gl_FragColor=r/d;}', ext.lin ? null : ['MANUAL_FILTERING']);
    P.div = prog(vs, N + 'uniform sampler2D uVelocity;void main(){float L=texture2D(uVelocity,vL).x,R=texture2D(uVelocity,vR).x,T=texture2D(uVelocity,vT).y,B=texture2D(uVelocity,vB).y;vec2 C=texture2D(uVelocity,vUv).xy;' +
      'if(vL.x<0.)L=-C.x;if(vR.x>1.)R=-C.x;if(vT.y>1.)T=-C.y;if(vB.y<0.)B=-C.y;gl_FragColor=vec4(.5*(R-L+T-B),0.,0.,1.);}');
    P.curl = prog(vs, N + 'uniform sampler2D uVelocity;void main(){float L=texture2D(uVelocity,vL).y,R=texture2D(uVelocity,vR).y,T=texture2D(uVelocity,vT).x,B=texture2D(uVelocity,vB).x;gl_FragColor=vec4(.5*(R-L-T+B),0.,0.,1.);}');
    P.vort = prog(vs, H + 'uniform sampler2D uVelocity,uCurl;uniform float curl,dt;void main(){float L=texture2D(uCurl,vL).x,R=texture2D(uCurl,vR).x,T=texture2D(uCurl,vT).x,B=texture2D(uCurl,vB).x,C=texture2D(uCurl,vUv).x;' +
      'vec2 f=.5*vec2(abs(T)-abs(B),abs(R)-abs(L));f/=length(f)+.0001;f*=curl*C;f.y*=-1.;vec2 v=texture2D(uVelocity,vUv).xy+f*dt;v=min(max(v,-1000.),1000.);gl_FragColor=vec4(v,0.,1.);}');
    P.press = prog(vs, N + 'uniform sampler2D uPressure,uDivergence;void main(){float L=texture2D(uPressure,vL).x,R=texture2D(uPressure,vR).x,T=texture2D(uPressure,vT).x,B=texture2D(uPressure,vB).x;' +
      'gl_FragColor=vec4((L+R+B+T-texture2D(uDivergence,vUv).x)*.25,0.,0.,1.);}');
    P.grad = prog(vs, N + 'uniform sampler2D uPressure,uVelocity;void main(){float L=texture2D(uPressure,vL).x,R=texture2D(uPressure,vR).x,T=texture2D(uPressure,vT).x,B=texture2D(uPressure,vB).x;' +
      'vec2 v=texture2D(uVelocity,vUv).xy-vec2(R-L,T-B);gl_FragColor=vec4(v,0.,1.);}');
    // display: dye is premultiplied light; alpha = density, soft-edged near the borders so the canvas never shows a seam
    P.show = prog(vs, 'precision highp float;precision highp sampler2D;varying vec2 vUv;uniform sampler2D uTexture;uniform float uInt;' +
      'void main(){vec3 c=clamp(texture2D(uTexture,vUv).rgb,0.,1.);float d=max(c.r,max(c.g,c.b));d=1.-exp(-d*2.4);' +
      'float e=smoothstep(0.,.03,vUv.x)*smoothstep(0.,.03,vUv.y)*smoothstep(0.,.03,1.-vUv.y)*smoothstep(0.,.012,1.-vUv.x);' +
      'vec3 col=c/max(max(c.r,max(c.g,c.b)),.001);float a=d*uInt*e;gl_FragColor=vec4(col*a,a);}');

    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, -1, 1, 1, 1, 1, -1]), gl.STATIC_DRAW);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array([0, 1, 2, 0, 2, 3]), gl.STATIC_DRAW);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.enableVertexAttribArray(0);

    var sh_ = Math.max(48, Math.round(CFG.SIM * quality)), dh = Math.max(256, Math.round(CFG.DYE * quality));
    var f = ext.lin ? gl.LINEAR : gl.NEAREST;
    dye = dbl(Math.round(dh * ASPECT), dh, fRGBA, f);
    velocity = dbl(Math.round(sh_ * ASPECT), sh_, fRG, f);
    divergence = fbo(velocity.width, velocity.height, fR, gl.NEAREST);
    curl = fbo(velocity.width, velocity.height, fR, gl.NEAREST);
    pressure = dbl(velocity.width, velocity.height, fR, gl.NEAREST);
    ready = true;
    return true;
  }
  function fmt(ifmt, format, type) {
    if (!renderable(ifmt, format, type)) {
      if (isGL2 && ifmt === gl.R16F) return fmt(gl.RG16F, gl.RG, type);
      if (isGL2 && ifmt === gl.RG16F) return fmt(gl.RGBA16F, gl.RGBA, type);
      return null;
    }
    return { i: ifmt, f: format };
  }
  function renderable(ifmt, format, type) {
    var t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    gl.texImage2D(gl.TEXTURE_2D, 0, ifmt, 4, 4, 0, format, type, null);
    var b = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, b);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    var ok = gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.deleteFramebuffer(b); gl.deleteTexture(t);
    return ok;
  }
  function sh(type, src, kw) {
    var s = gl.createShader(type);
    gl.shaderSource(s, (kw ? kw.map(function (k) { return '#define ' + k + '\n'; }).join('') : '') + src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }
  function prog(vs, fsSrc, kw) {
    var p = gl.createProgram();
    gl.attachShader(p, vs); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fsSrc, kw));
    gl.bindAttribLocation(p, 0, 'aPosition');
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    var u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (var i = 0; i < n; i++) { var name = gl.getActiveUniform(p, i).name; u[name] = gl.getUniformLocation(p, name); }
    return { p: p, u: u, use: function () { gl.useProgram(p); } };
  }
  function fbo(w, h, f, filter) {
    gl.activeTexture(gl.TEXTURE0);
    var tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texImage2D(gl.TEXTURE_2D, 0, f.i, w, h, 0, f.f, ext.type, null);
    var b = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, b);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.viewport(0, 0, w, h); gl.clear(gl.COLOR_BUFFER_BIT);
    return { tex: tex, fbo: b, width: w, height: h, tx: 1 / w, ty: 1 / h,
      at: function (id) { gl.activeTexture(gl.TEXTURE0 + id); gl.bindTexture(gl.TEXTURE_2D, tex); return id; } };
  }
  function dbl(w, h, f, filter) {
    var a = fbo(w, h, f, filter), b = fbo(w, h, f, filter);
    return { width: w, height: h, tx: 1 / w, ty: 1 / h, get read() { return a; }, get write() { return b; }, swap: function () { var t = a; a = b; b = t; } };
  }
  function blit(t) {
    if (!t) { gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight); gl.bindFramebuffer(gl.FRAMEBUFFER, null); }
    else { gl.viewport(0, 0, t.width, t.height); gl.bindFramebuffer(gl.FRAMEBUFFER, t.fbo); }
    gl.drawElements(gl.TRIANGLES, 6, gl.UNSIGNED_SHORT, 0);
  }

  /* ---------- simulation ---------- */
  function step(dt) {
    var u;
    gl.disable(gl.BLEND);
    P.curl.use(); gl.uniform2f(P.curl.u.texelSize, velocity.tx, velocity.ty); gl.uniform1i(P.curl.u.uVelocity, velocity.read.at(0)); blit(curl);
    u = P.vort.u; P.vort.use(); gl.uniform2f(u.texelSize, velocity.tx, velocity.ty); gl.uniform1i(u.uVelocity, velocity.read.at(0)); gl.uniform1i(u.uCurl, curl.at(1));
    gl.uniform1f(u.curl, CFG.CURL); gl.uniform1f(u.dt, dt); blit(velocity.write); velocity.swap();
    P.div.use(); gl.uniform2f(P.div.u.texelSize, velocity.tx, velocity.ty); gl.uniform1i(P.div.u.uVelocity, velocity.read.at(0)); blit(divergence);
    P.clear.use(); gl.uniform1i(P.clear.u.uTexture, pressure.read.at(0)); gl.uniform1f(P.clear.u.value, CFG.PRESSURE); blit(pressure.write); pressure.swap();
    P.press.use(); gl.uniform2f(P.press.u.texelSize, velocity.tx, velocity.ty); gl.uniform1i(P.press.u.uDivergence, divergence.at(0));
    for (var i = 0; i < CFG.PRESSURE_ITERATIONS; i++) { gl.uniform1i(P.press.u.uPressure, pressure.read.at(1)); blit(pressure.write); pressure.swap(); }
    P.grad.use(); gl.uniform2f(P.grad.u.texelSize, velocity.tx, velocity.ty); gl.uniform1i(P.grad.u.uPressure, pressure.read.at(0)); gl.uniform1i(P.grad.u.uVelocity, velocity.read.at(1)); blit(velocity.write); velocity.swap();
    u = P.advect.u; P.advect.use(); gl.uniform2f(u.texelSize, velocity.tx, velocity.ty);
    if (!ext.lin) gl.uniform2f(u.dyeTexelSize, velocity.tx, velocity.ty);
    var vid = velocity.read.at(0);
    gl.uniform1i(u.uVelocity, vid); gl.uniform1i(u.uSource, vid); gl.uniform1f(u.dt, dt); gl.uniform1f(u.dissipation, CFG.VELOCITY_DISSIPATION); gl.uniform1f(u.sink, 0);
    blit(velocity.write); velocity.swap();
    if (!ext.lin) gl.uniform2f(u.dyeTexelSize, dye.tx, dye.ty);
    gl.uniform1i(u.uVelocity, velocity.read.at(0)); gl.uniform1i(u.uSource, dye.read.at(1)); gl.uniform1f(u.dissipation, CFG.DENSITY_DISSIPATION); gl.uniform1f(u.sink, 4);
    blit(dye.write); dye.swap();
  }
  // x,y in board fractions (y from top); dx,dy velocity in sim texels/s; color premultiplied light
  function splat(x, y, dx, dy, r, g, b, radius) {
    var u = P.splat.u; P.splat.use();
    gl.uniform1f(u.aspectRatio, ASPECT); gl.uniform2f(u.point, x, 1 - y); gl.uniform1f(u.radius, radius * ASPECT);
    gl.uniform1i(u.uTarget, velocity.read.at(0)); gl.uniform3f(u.color, dx, -dy, 0); blit(velocity.write); velocity.swap();
    gl.uniform1i(u.uTarget, dye.read.at(0)); gl.uniform3f(u.color, r, g, b); blit(dye.write); dye.swap();
  }
  function render() {
    gl.disable(gl.BLEND);
    P.show.use(); gl.uniform1i(P.show.u.uTexture, dye.read.at(0)); gl.uniform1f(P.show.u.uInt, 0.85);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.clear(gl.COLOR_BUFFER_BIT);
    blit(null);
  }

  /* ---------- emitters ---------- */
  function rnd(a) { return a[0] + Math.random() * (a[1] - a[0]); }
  function tint(a, k) {                  // white -> sky blue -> pale cyan, premultiplied
    var m = Math.random(), r, g, b;
    if (m < 0.45) { r = 0.92; g = 0.97; b = 1.0; }          // white
    else if (m < 0.8) { r = 0.55; g = 0.80; b = 1.0; }      // sky blue
    else { r = 0.60; g = 0.95; b = 0.98; }                  // pale cyan
    a *= k * CFG.INTENSITY;
    return [r * a, g * a, b * a];
  }
  var tMist = 0, tFall = 0, tRiver = 1.2, ribbons = [];
  function emit(dt) {
    var c, col, sw = velocity.width, i, rb;
    clock += dt;
    // 1) mist behind the bottles: rises, swirls, dissipates
    tMist -= dt;
    if (tMist <= 0) {
      c = CFG.MIST; tMist = rnd(c.every);
      col = tint(c.amount, c.k * (0.6 + Math.random() * 0.8));
      splat(rnd(c.x) / 100, rnd(c.y) / 100, (Math.random() - 0.5) * 10, -rnd(c.up), col[0], col[1], col[2], rnd(c.radius));
    }
    // 2) waterfall base: denser, pushed down/right
    tFall -= dt;
    if (tFall <= 0) {
      c = CFG.FALL; tFall = rnd(c.every);
      col = tint(c.amount, c.k * (0.7 + Math.random() * 0.7));
      splat(rnd(c.x) / 100, rnd(c.y) / 100, rnd(c.vx), -rnd(c.vy), col[0], col[1], col[2], rnd(c.radius));
    }
    // 3) river ribbons: a head travels left->right leaving a thin glowing trail that curls and fades
    tRiver -= dt;
    c = CFG.RIVER;
    if (tRiver <= 0 && ribbons.length < c.max) {
      tRiver = rnd(c.every);
      ribbons.push({ x: -0.02 + Math.random() * 0.45, y: rnd(c.y) / 100, v: rnd(c.speed), life: rnd(c.life), t: 0, ph: Math.random() * 6.28, w: 0.8 + Math.random() * 1.6, rad: rnd(c.radius), swirled: false });
    }
    for (i = ribbons.length - 1; i >= 0; i--) {
      rb = ribbons[i]; rb.t += dt;
      var k = rb.t / rb.life;
      if (k >= 1 || rb.x > 1.04) { ribbons.splice(i, 1); continue; }
      rb.x += rb.v * dt;
      var wob = Math.sin(rb.t * rb.w * 2 + rb.ph);
      rb.y += wob * 0.045 * dt;
      var fade = Math.sin(Math.PI * Math.min(1, k * 1.15));
      col = tint(c.amount * fade, c.k);
      splat(rb.x, rb.y, rb.v * sw * 0.07, wob * sw * 0.03, col[0], col[1], col[2], rb.rad);
      if (!rb.swirled && k > 0.78) {      // tail: a small rotational kick so the end dissolves into a curl
        rb.swirled = true;
        splat(rb.x, rb.y, 0, -22, 0, 0, 0, 0.0008);
        splat(rb.x + 0.012, rb.y, 0, 22, 0, 0, 0, 0.0008);
      }
    }
  }

  /* ---------- loop ---------- */
  function frame(now) {
    raf = 0;
    if (!running) return;
    raf = requestAnimationFrame(frame);
    var raw = now - lastRaw; lastRaw = now;
    if (now - lastStep < 1000 / CFG.FPS - 4) return;       // cap
    lastStep = now;
    var dt = 1 / CFG.FPS;
    emit(dt); step(dt); render();
    if (frames === 0) canvas.classList.add('on');
    frames++;
    if (!forced && frames > 8 && frames <= 68) {            // adaptive quality: judge the first 60 frames
      rawSum += raw;
      if (frames === 68) {
        var avg = rawSum / 60; rawSum = 0;
        if (stage === 0 && avg > 24) { stage = 1; rebuild(0.5); }
        else if (stage === 1 && avg > 33) kill();
        else if (stage === 0) frames = 1e6;
        if (stage === 1) frames = 8;
      }
    }
  }
  function rebuild(q) {
    quality = q; ready = false; ribbons = [];
    var gone = canvas.cloneNode(false); // fresh canvas: context of the old one cannot be resized
    canvas.parentNode.replaceChild(gone, canvas); canvas = gone; canvas.classList.add('on');
    if (!init()) kill();
  }
  function start() { if (running || !ready || !visible || document.hidden) return; running = true; lastRaw = lastStep = performance.now(); raf = requestAnimationFrame(frame); }
  function stop() { running = false; if (raf) cancelAnimationFrame(raf); raf = 0; }

  if ('IntersectionObserver' in window) new IntersectionObserver(function (e) { visible = e[0].isIntersecting; visible ? start() : stop(); }).observe(hero);
  document.addEventListener('visibilitychange', function () { document.hidden ? stop() : start(); });
  canvas.addEventListener('webglcontextlost', function (e) { e.preventDefault(); kill(); });
  var mq = window.matchMedia('(min-width:1024px)');
  (mq.addEventListener ? mq.addEventListener.bind(mq, 'change') : mq.addListener.bind(mq))(function () { mq.matches ? start() : stop(); });
  hero.classList.add('smoke-on');
  // warm-up so the first visible frame already has some volume
  for (var w = 0; w < 40; w++) { emit(1 / CFG.FPS); step(1 / CFG.FPS); }
  start();
}

try { boot(); } catch (e) { if (window.console) console.warn('hero-smoke off:', e); }
})();
