/* The same 1600 x 900 drawing space as the desktop version. The HUD stays
   sharp while the browser changes the resolution of the lit WebGL scene. */
globalThis.crossfireHUD = (() => {
  const assets = new Map();
  const tau = Math.PI * 2;
  let hud, atlas;

  function surface(width, height) {
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    return canvas;
  }

  function init(header, data) {
    const canvas = document.getElementById('hud');
    canvas.width = 1600;
    canvas.height = 900;
    hud = canvas.getContext('2d');
    atlas = surface(1120, 1120).getContext('2d');
    let offset = data.byteOffset;
    for (const [name, [w, h]] of Object.entries(JSON.parse(header))) {
      const img = surface(w, h);
      const pixels = new Uint8ClampedArray(data.buffer, offset, w * h * 4);
      img.getContext('2d').putImageData(new ImageData(pixels, w, h), 0, 0);
      assets.set(name, img);
      offset += pixels.byteLength;
    }
  }

  function css(rgb) {
    return rgb.length === 4
      ? 'rgba(' + rgb[0] + ',' + rgb[1] + ',' + rgb[2] + ',' + rgb[3] / 255 + ')'
      : 'rgb(' + rgb.join(',') + ')';
  }

  function font(size, style) {
    return (
      (style === 'r' ? '400 ' : '700 ') +
      size +
      'px Arial, "Liberation Sans", Helvetica, sans-serif'
    );
  }

  function width(text, size, style) {
    hud.font = font(size, style);
    return Math.round(hud.measureText(text).width);
  }

  function label(ctx, color, text, x, y, size, style, align, shadow) {
    const bitmap = assets.get(text);
    if (bitmap && (style === 'd' || style === 'n')) {
      ctx.drawImage(bitmap, x, Math.floor(y - (bitmap.height - 2) / 2));
      return;
    }
    ctx.font = font(size, style);
    ctx.textAlign = align === 'l' ? 'left' : align === 'r' ? 'right' : 'center';
    // DIN Condensed numerals have a narrower advance and higher baseline.
    const max = style === 'd' ? size * 0.373 * text.length : 1600;
    const baseline = Math.round(y + size * (style === 'd' ? 0.21 : 0.32));
    if (shadow) {
      ctx.fillStyle = '#0a0e0c';
      ctx.fillText(text, x + 1, baseline + 2, max);
    }
    ctx.fillStyle = color;
    ctx.fillText(text, x, baseline, max);
  }

  function island(ctx, sx, sy, sw, sh, x, y, radar) {
    ctx.save();
    if (radar) {
      ctx.beginPath();
      ctx.arc(x + 87, y + 87, 85, 0, tau);
      ctx.clip();
      ctx.globalAlpha = 196 / 255;
      ctx.imageSmoothingEnabled = false;
    }
    ctx.drawImage(atlas.canvas, sx, sy, sw, sh, x, y, radar ? 174 : 644, radar ? 174 : 560);
    ctx.restore();
  }

  function draw(target, commands) {
    const ctx = target === 'hud' ? hud : atlas;
    if (ctx === atlas) ctx.drawImage(assets.get('map'), 0, 0);
    else ctx.clearRect(0, 0, 1600, 900);
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    for (const [op, rgba, x, y, a, b, c, d, e] of JSON.parse(commands)) {
      if (op === 'm') {
        island(ctx, x, y, a, b, c, d, e);
        continue;
      }
      const color = css(rgba);
      if (op === 't') {
        label(ctx, color, x, y, a, b, c, d, e);
        continue;
      }
      let stroke;
      ctx.beginPath();
      if (op === 'p') {
        ctx.moveTo(x[0][0], x[0][1]);
        for (let k = 1; k < x.length; k++) ctx.lineTo(x[k][0], x[k][1]);
        if (a) ctx.closePath();
        stroke = y;
      } else if (op === 'l') {
        const s = (c % 2) * 0.5;
        ctx.moveTo(x + s, y + s);
        ctx.lineTo(a + s, b + s);
        stroke = c;
      } else if (op === 'r') {
        // pygame draws outlines completely inside the requested box.
        if (a <= 0 || b <= 0) continue;
        const inset = c * 0.5;
        if (d && ctx.roundRect) ctx.roundRect(x + inset, y + inset, a - c, b - c, d);
        else ctx.rect(x + inset, y + inset, a - c, b - c);
        stroke = c;
      } else if (op === 'c') {
        ctx.arc(x, y, a - b * 0.5, 0, tau);
        stroke = b;
      }
      if (stroke) {
        ctx.lineWidth = stroke;
        ctx.strokeStyle = color;
        ctx.stroke();
      } else {
        ctx.fillStyle = color;
        ctx.fill();
      }
    }
  }
  return { init, width, draw };
})();
