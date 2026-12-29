/*
 * WebGL 2 backend for the subset of ModernGL used by Crossfire.
 * All assets, GLSL programs, camera matrices and draw order come from renderer.py.
 * Pointers to Pyodide's Wasm heap are borrowed for the duration of a GL call.
 */
(() => {
  'use strict';

  function source(text, vertex, boneBlock) {
    let result = text
      .replace(
        /^\s*#version\s+330(\s+core)?/,
        `#version 300 es
precision highp float;
precision highp int;
precision highp sampler2D;
precision highp sampler2DArray;
precision highp sampler2DShadow;
#line 1`,
      )
      .replace(/\b(patch|noise1|sample|filter|common|active|packed)\b/g, 'cf_$1');
    if (vertex && boneBlock) {
      // Some implementations expose only 256 vec4 vertex uniform slots. Put
      // the full 72-matrix pose (4608 bytes) in its own standard layout block.
      result = result.replace(
        /uniform mat4 vp,\s*bones\[72\];/,
        'uniform mat4 vp; layout(std140) uniform cf_Rig {mat4 bones[72];};',
      );
    }
    // WebGL requires an enabled, non-instanced attribute for procedural quads.
    if (vertex && result.includes('gl_VertexID')) {
      result =
        result.replace(/void\s+main\s*\(/, 'void cf_vertex(') +
        '\nin float cf_zero;\nvoid main(){cf_vertex(); gl_Position.x+=cf_zero;}\n';
    }
    return result;
  }

  function bytes(obj, fn) {
    if (ArrayBuffer.isView(obj)) return fn(obj);
    const view = obj.getBuffer('u8');
    try {
      return fn(view.data);
    } finally {
      view.release();
    }
  }

  function floats(data) {
    // Python bytes/ndarray objects are aligned, memoryview slices need not be.
    if (data.byteOffset % 4) data = data.slice();
    return new Float32Array(data.buffer, data.byteOffset, data.byteLength / 4);
  }

  function start(canvas) {
    const gl = canvas.getContext('webgl2', {
      alpha: false,
      antialias: false,
      depth: true,
      stencil: false,
      preserveDrawingBuffer: false,
      powerPreference: 'high-performance',
    });
    if (!gl) throw Error('Crossfire needs WebGL 2. Enable hardware acceleration and reload.');
    const hdr =
      gl.getExtension('EXT_color_buffer_float') || gl.getExtension('EXT_color_buffer_half_float');
    const linearFloat = !!gl.getExtension('OES_texture_float_linear');
    const af = gl.getExtension('EXT_texture_filter_anisotropic');
    const maxAF = af ? gl.getParameter(af.MAX_TEXTURE_MAX_ANISOTROPY_EXT) : 1;
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    const zero = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, zero);
    gl.bufferData(gl.ARRAY_BUFFER, 16, gl.STATIC_DRAW);

    const programs = [],
      uniforms = [],
      buffers = [],
      arrays = [],
      textures = [],
      fbos = [null];
    const useBlocks = gl.getParameter(gl.MAX_VERTEX_UNIFORM_VECTORS) < 336;
    const rigs = new WeakMap();
    let active = null,
      state = 0,
      currentFBO = 0;
    function use(program) {
      if (active !== program) {
        gl.useProgram(program);
        if (useBlocks && rigs.has(program)) {
          gl.bindBufferBase(gl.UNIFORM_BUFFER, 0, rigs.get(program));
        }
        active = program;
      }
    }

    function program(vs, fs) {
      const p = gl.createProgram();
      for (const [text, type] of [
        [vs, gl.VERTEX_SHADER],
        [fs, gl.FRAGMENT_SHADER],
      ]) {
        const shader = gl.createShader(type);
        const src = source(text, type === gl.VERTEX_SHADER, useBlocks);
        gl.shaderSource(shader, src);
        gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
          throw Error('Shader compilation failed: ' + gl.getShaderInfoLog(shader) + '\n' + src);
        }
        gl.attachShader(p, shader);
        gl.deleteShader(shader);
      }
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
        throw Error('Program link failed: ' + gl.getProgramInfoLog(p) + '\n' + vs);
      }
      const record = { id: programs.length, uniforms: [] };
      if (useBlocks && gl.getProgramParameter(p, gl.ACTIVE_UNIFORM_BLOCKS)) {
        const index = gl.getUniformBlockIndex(p, 'cf_Rig');
        if (index === gl.INVALID_INDEX) throw Error('Missing skeleton block');
        const buf = gl.createBuffer();
        gl.bindBuffer(gl.UNIFORM_BUFFER, buf);
        gl.bufferData(gl.UNIFORM_BUFFER, 72 * 16 * 4, gl.DYNAMIC_DRAW);
        gl.uniformBlockBinding(p, index, 0);
        rigs.set(p, buf);
        record.uniforms.push(['bones', uniforms.length]);
        uniforms.push({ p, type: gl.UNIFORM_BUFFER });
      }
      const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
      for (let i = 0; i < n; ++i) {
        const { type, name } = gl.getActiveUniform(p, i);
        const location = gl.getUniformLocation(p, name);
        if (location === null) continue; // cf_Rig is addressed as a unit.
        record.uniforms.push([name.replace(/\[0\]$/, '').replace(/^cf_/, ''), uniforms.length]);
        uniforms.push({ p, type, location });
      }
      programs.push(p);
      return JSON.stringify(record);
    }

    function uniform(id, a, b, c, d) {
      const { p, type, location: l } = uniforms[id];
      use(p);
      switch (type) {
        case gl.FLOAT:
          return gl.uniform1f(l, a);
        case gl.FLOAT_VEC2:
          return gl.uniform2f(l, a, b);
        case gl.FLOAT_VEC3:
          return gl.uniform3f(l, a, b, c);
        case gl.FLOAT_VEC4:
          return gl.uniform4f(l, a, b, c, d);
        default:
          return gl.uniform1i(l, a);
      }
    }
    function uniformArray(id, data) {
      const { p, type, location: l } = uniforms[id];
      use(p);
      bytes(data, (raw) => {
        if (type === gl.UNIFORM_BUFFER) {
          gl.bindBuffer(gl.UNIFORM_BUFFER, rigs.get(p));
          gl.bufferSubData(gl.UNIFORM_BUFFER, 0, raw);
          return;
        }
        const f = floats(raw);
        if (type === gl.FLOAT_MAT4) gl.uniformMatrix4fv(l, false, f);
        else if (type === gl.FLOAT_VEC4) gl.uniform4fv(l, f);
        else throw Error('Unexpected uniform array type ' + type);
      });
    }

    // WebGL permanently distinguishes vertex and index storage on first bind.
    function buffer(data, size, dynamic, index) {
      const target = index ? gl.ELEMENT_ARRAY_BUFFER : gl.ARRAY_BUFFER;
      const b = gl.createBuffer();
      const hint = dynamic ? gl.DYNAMIC_DRAW : gl.STATIC_DRAW;
      if (index) gl.bindVertexArray(null);
      gl.bindBuffer(target, b);
      if (data == null) gl.bufferData(target, size, hint);
      else bytes(data, (src) => gl.bufferData(target, src, hint));
      return buffers.push(b) - 1;
    }
    function writeBuffer(id, data, offset) {
      gl.bindBuffer(gl.ARRAY_BUFFER, buffers[id]);
      bytes(data, (src) => gl.bufferSubData(gl.ARRAY_BUFFER, offset, src));
    }

    function vertexArray(programId, layout, index) {
      const p = programs[programId],
        vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      const proc = gl.getAttribLocation(p, 'cf_zero');
      if (proc >= 0) {
        gl.bindBuffer(gl.ARRAY_BUFFER, zero);
        gl.enableVertexAttribArray(proc);
        gl.vertexAttribPointer(proc, 1, gl.FLOAT, false, 4, 0);
      }
      for (const [buf, stride, instanced, attrs] of JSON.parse(layout)) {
        gl.bindBuffer(gl.ARRAY_BUFFER, buffers[buf]);
        for (const [name, n, offset] of attrs) {
          const loc = gl.getAttribLocation(p, name);
          if (loc < 0) continue;
          gl.enableVertexAttribArray(loc);
          gl.vertexAttribPointer(loc, n, gl.FLOAT, false, stride, offset);
          if (instanced) gl.vertexAttribDivisor(loc, 1);
        }
      }
      if (index >= 0) gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buffers[index]);
      gl.bindVertexArray(null);
      return arrays.push({ p, vao, index }) - 1;
    }
    function draw(id, mode, count, instances) {
      const { p, vao, index } = arrays[id];
      use(p);
      gl.bindVertexArray(vao);
      if (index >= 0) gl.drawElementsInstanced(mode, count, gl.UNSIGNED_INT, 0, instances);
      else gl.drawArraysInstanced(mode, 0, count, instances);
    }

    // CPU kernels use a small private memory. Addresses for plant bounds
    // stay valid when Pyodide grows its own heap or a level is restarted.
    let mem, kernels;
    let nextAddress = 65536;
    const forests = [];
    function ensureBytes(end) {
      const missing = end - mem.buffer.byteLength;
      if (missing > 0) mem.grow(Math.ceil(missing / 65536));
    }
    function initKernels(data) {
      try {
        mem = new WebAssembly.Memory({ initial: 4 });
        const module = bytes(data, (b) => new WebAssembly.Module(b));
        kernels = new WebAssembly.Instance(module, {
          env: {
            __linear_memory: mem,
            __indirect_function_table: new WebAssembly.Table({ initial: 1, element: 'anyfunc' }),
          },
        }).exports;
        return true;
      } catch (error) {
        console.warn('Using standard numerical path', String(error));
        return false;
      }
    }
    function chains(bones, joints, ops) {
      // First 64 KiB is dedicated to small dynamic working sets.
      bytes(bones, (m) => {
        if (m.byteLength !== 4096) throw Error('Unexpected joint palette');
        new Uint8Array(mem.buffer, 1024, 4096).set(m);
        bytes(joints, (j) => new Uint8Array(mem.buffer, 5120, 384).set(j));
        bytes(ops, (o) => {
          if (o.byteLength > 56 * 32 || o.byteLength % 56 !== 0) throw Error('Invalid chain');
          new Uint8Array(mem.buffer, 5504, o.byteLength).set(o);
          kernels.chains(1024, 5120, 5504, o.byteLength / 56);
        });
        m.set(new Uint8Array(mem.buffer, 1024, 4096));
      });
    }
    function keep(obj) {
      return bytes(obj, (b) => {
        const addr = nextAddress;
        nextAddress += b.length;
        ensureBytes(nextAddress);
        new Uint8Array(mem.buffer, addr, b.length).set(b);
        return { addr, count: b.length / 24 };
      });
    }
    function registerPlants(
      points,
      blocks,
      data,
      tags,
      stream,
      nearID,
      nearCount,
      farID,
      farCount,
    ) {
      const near = [nearID, nearCount],
        far = [farID, farCount];
      const p = keep(points),
        pages = blocks == null ? { addr: 0, count: 0 } : keep(blocks);
      const rows = bytes(data, (b) => floats(b).slice());
      const ids = tags == null ? null : bytes(tags, (b) => new Int32Array(b.slice().buffer));
      const size = p.count;
      if (rows.length !== size * 10 || !Number.isInteger(size))
        throw Error('Plant stream size mismatch');
      return (
        forests.push({
          p,
          pages,
          rows,
          ids,
          stream,
          near,
          far,
          order: new Uint32Array(size),
          scratch: new Float32Array(size * 10),
        }) - 1
      );
    }
    function renderPlants(index, eye, planes, reach, farScale, nearScale, gone) {
      const { p, pages, rows, ids, stream, near, far, order, scratch } = forests[index];
      const end = nextAddress;
      ensureBytes(end + 8 * p.count);
      bytes(eye, (b) => new Uint8Array(mem.buffer, 128, 12).set(b));
      bytes(planes, (b) => new Uint8Array(mem.buffer, 144, 64).set(b));
      const n = kernels.visible(
        p.addr,
        p.count,
        pages.addr,
        pages.count,
        128,
        144,
        reach,
        farScale,
        nearScale,
        end,
      );
      if (!n) return;
      const distances = new Float32Array(mem.buffer, end, n * 2);
      const hits = new Int32Array(mem.buffer, end, n * 2);
      const removed =
        ids && gone
          ? bytes(gone, (b) => new Set(new Int32Array(b.buffer, b.byteOffset, b.length / 4)))
          : null;
      let len = 0,
        split = 0;
      for (let j = 1; j < n * 2; j += 2) {
        const key = hits[j];
        if (removed && removed.has(ids[key < 0 ? ~key : key])) continue;
        if (key >= 0) split++;
        order[len++] = j - 1;
      }
      const sorted = order.subarray(0, len);
      sorted.sort((a, b) => distances[a] - distances[b]);
      let a = 0,
        b = split * 10;
      for (let i = 0; i < len; i++) {
        const key = hits[sorted[i] + 1],
          off = (key < 0 ? ~key : key) * 10;
        let dst = key < 0 ? b : a;
        for (let j = 0; j < 10; j++) scratch[dst + j] = rows[off + j];
        if (key < 0) b += 10;
        else a += 10;
      }
      if (split) {
        writeBuffer(stream, scratch.subarray(0, a), 0);
        draw(near[0], gl.TRIANGLES, near[1], split);
      }
      if (len > split) {
        writeBuffer(stream, scratch.subarray(a, b), 0);
        draw(far[0], gl.TRIANGLES, far[1], len - split);
      }
    }
    const lands = [];
    function indexLand(id, table, basin) {
      return lands.push({ id, basin, bounds: bytes(table, (b) => floats(b).slice()) }) - 1;
    }
    function drawLand(index, planes, x, z, threshold) {
      const { id, basin, bounds: b } = lands[index];
      const { vao, p } = arrays[id];
      use(p);
      gl.bindVertexArray(vao);
      bytes(planes, (src) => {
        const a = floats(src);
        let first = 0,
          count = 0;
        // Test the supporting corner of each bounding box against each
        // clip plane. Only merge adjacent ranges in the same index buffer.
        for (let i = 0; i < b.length; i += 9) {
          let keep = basin || (b[i + 6] - x) ** 2 + (b[i + 7] - z) ** 2 < threshold;
          for (let j = 0; keep && j < 24; j += 4) {
            const px = b[i + (a[j] < 0 ? 0 : 3)],
              py = b[i + (a[j + 1] < 0 ? 1 : 4)],
              pz = b[i + (a[j + 2] < 0 ? 2 : 5)];
            keep = a[j] * px + a[j + 1] * py + a[j + 2] * pz + a[j + 3] >= -0.02;
          }
          if (keep) {
            count += b[i + 8];
            continue;
          }
          if (count) gl.drawElementsInstanced(gl.TRIANGLES, count, gl.UNSIGNED_INT, first * 4, 1);
          first += count + b[i + 8];
          count = 0;
        }
        if (count) gl.drawElementsInstanced(gl.TRIANGLES, count, gl.UNSIGNED_INT, first * 4, 1);
      });
    }
    function resizeTarget(color, depth, w, h) {
      const bound = gl.getParameter(gl.TEXTURE_BINDING_2D);
      const rb = gl.getParameter(gl.RENDERBUFFER_BINDING);
      for (const id of [color, depth]) {
        const rec = textures[id];
        if (rec.target === gl.RENDERBUFFER) {
          gl.bindRenderbuffer(rec.target, rec.t);
          gl.renderbufferStorage(rec.target, gl.DEPTH_COMPONENT24, w, h);
        } else {
          gl.bindTexture(rec.target, rec.t);
          gl.texImage2D(rec.target, 0, rec.internal, w, h, 0, rec.format, rec.type, null);
        }
        rec.width = w;
        rec.height = h;
      }
      gl.bindTexture(gl.TEXTURE_2D, bound);
      gl.bindRenderbuffer(gl.RENDERBUFFER, rb);
    }
    function texture(width, height, layers, components, data, dtype) {
      if (dtype === 'renderbuffer') {
        const t = gl.createRenderbuffer();
        gl.bindRenderbuffer(gl.RENDERBUFFER, t);
        gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, width, height);
        return textures.push({ t, target: gl.RENDERBUFFER }) - 1;
      }
      const target = layers ? gl.TEXTURE_2D_ARRAY : gl.TEXTURE_2D;
      const t = gl.createTexture();
      const depth = dtype === 'depth';
      const fp = dtype === 'f4';
      let internal = [0, gl.R8, gl.RG8, gl.RGB8, gl.RGBA8][components];
      let format = [0, gl.RED, gl.RG, gl.RGB, gl.RGBA][components];
      let type = gl.UNSIGNED_BYTE;
      if (fp) {
        internal = gl.R32F;
        type = gl.FLOAT;
      } else if (dtype === 'f2' && hdr) {
        internal = gl.RGBA16F;
        type = gl.HALF_FLOAT;
      } else if (depth) {
        internal = gl.DEPTH_COMPONENT24;
        format = gl.DEPTH_COMPONENT;
        type = gl.UNSIGNED_INT;
      }
      const nearest = fp && !linearFloat;
      gl.bindTexture(target, t);
      const allocate = (src) => {
        if (layers) gl.texImage3D(target, 0, internal, width, height, layers, 0, format, type, src);
        else gl.texImage2D(target, 0, internal, width, height, 0, format, type, src);
      };
      if (data == null) allocate(null);
      else bytes(data, (raw) => allocate(fp ? floats(raw) : raw));
      gl.texParameteri(target, gl.TEXTURE_MIN_FILTER, nearest ? gl.NEAREST : gl.LINEAR);
      gl.texParameteri(target, gl.TEXTURE_MAG_FILTER, nearest ? gl.NEAREST : gl.LINEAR);
      if (depth) {
        gl.texParameteri(target, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE);
        gl.texParameteri(target, gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL);
      }
      return textures.push({ target, t, width, height, format, type, nearest, internal }) - 1;
    }
    function parameter(id, key, x, y) {
      const { target, t, nearest } = textures[id];
      gl.bindTexture(target, t);
      switch (key) {
        case 'mip':
          gl.generateMipmap(target);
          break;
        case 'filter':
          gl.texParameteri(target, gl.TEXTURE_MIN_FILTER, nearest ? gl.NEAREST : x);
          gl.texParameteri(target, gl.TEXTURE_MAG_FILTER, nearest ? gl.NEAREST : y);
          break;
        case 'x':
        case 'y':
          gl.texParameteri(
            target,
            key === 'x' ? gl.TEXTURE_WRAP_S : gl.TEXTURE_WRAP_T,
            x ? gl.REPEAT : gl.CLAMP_TO_EDGE,
          );
          break;
        case 'compare':
          gl.texParameteri(
            target,
            gl.TEXTURE_COMPARE_MODE,
            x ? gl.COMPARE_REF_TO_TEXTURE : gl.NONE,
          );
          break;
        case 'anisotropy':
          if (af) gl.texParameterf(target, af.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(x, maxAF));
          break;
      }
    }
    function bindTexture(id, unit) {
      const { target, t } = textures[id];
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(target, t);
    }
    function writeTexture(id, data) {
      const { target, t, width, height, format, type } = textures[id];
      gl.bindTexture(target, t);
      bytes(data, (src) => gl.texSubImage2D(target, 0, 0, 0, width, height, format, type, src));
    }

    function framebuffer(color, depth) {
      const fb = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
      if (color >= 0) {
        gl.framebufferTexture2D(
          gl.FRAMEBUFFER,
          gl.COLOR_ATTACHMENT0,
          gl.TEXTURE_2D,
          textures[color].t,
          0,
        );
      } else {
        gl.drawBuffers([gl.NONE]);
        gl.readBuffer(gl.NONE);
      }
      if (depth >= 0) {
        const { target, t } = textures[depth];
        if (target === gl.RENDERBUFFER)
          gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, target, t);
        else gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, target, t, 0);
      }
      const status = gl.checkFramebufferStatus(gl.FRAMEBUFFER);
      if (status !== gl.FRAMEBUFFER_COMPLETE) throw Error('Incomplete framebuffer ' + status);
      gl.bindFramebuffer(gl.FRAMEBUFFER, fbos[currentFBO]);
      return fbos.push(fb) - 1;
    }

    function bindFramebuffer(id, w, h, writeDepth) {
      currentFBO = id;
      gl.bindFramebuffer(gl.FRAMEBUFFER, fbos[id]);
      gl.viewport(0, 0, w, h);
      gl.depthMask(writeDepth);
    }
    function enable(flags) {
      if ((flags ^ state) & 1) flags & 1 ? gl.enable(gl.DEPTH_TEST) : gl.disable(gl.DEPTH_TEST);
      if ((flags ^ state) & 2) flags & 2 ? gl.enable(gl.BLEND) : gl.disable(gl.BLEND);
      state = flags;
    }
    function clear(r, g, b, a) {
      gl.clearColor(r, g, b, a);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    }
    return {
      gl,
      program,
      uniform,
      uniformArray,
      buffer,
      writeBuffer,
      vertexArray,
      draw,
      texture,
      resizeTarget,
      chains,
      indexLand,
      drawLand,
      initKernels,
      registerPlants,
      renderPlants,
      parameter,
      bindTexture,
      writeTexture,
      framebuffer,
      bindFramebuffer,
      clear,
      enable,
      viewport: gl.viewport.bind(gl),
      depthMask: gl.depthMask.bind(gl),
      blend: gl.blendFunc.bind(gl),
      error: gl.getError.bind(gl),
    };
  }
  globalThis.PrimalGL = { start, source };
})();
