// Browser-local virtual files for the standalone edition. All resources are
// in this document, including both the engine and its Python libraries.
(() => {
  window.embeddedGame = true;
  const files = new Map();
  for (const el of document.querySelectorAll('[data-asset]')) {
    const name = el.dataset.asset;
    if (!files.has(name)) files.set(name, []);
    files.get(name).push(el);
  }
  window.fetch = async (input) => {
    const url = new URL(input?.url || input, location.href);
    const name = url.pathname.split('/').pop();
    const parts = files.get(name);
    if (!parts) throw Error('No embedded resource named ' + name);
    const data = parts.map((el) => {
      const text = el.textContent;
      el.remove();
      if (Uint8Array.fromBase64) return Uint8Array.fromBase64(text);
      const raw = atob(text),
        bytes = new Uint8Array(raw.length);
      for (let j = 0; j < raw.length; j++) bytes[j] = raw.charCodeAt(j);
      return bytes;
    });
    files.delete(name);
    const type = name.endsWith('.wasm')
      ? 'application/wasm'
      : name.endsWith('.json')
        ? 'application/json'
        : 'application/octet-stream';
    return new Response(new Blob(data, { type }), {
      status: 200,
      headers: { 'Content-Type': type },
    });
  };
})();
