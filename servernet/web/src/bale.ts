// SPDX-License-Identifier: AGPL-3.0-only
// Embedded mode has a revocable session in memory. Third-party cookies may be unavailable.
export function startBale(): boolean {
  const node = document.querySelector<HTMLMetaElement>('meta[name="studio-bale"]');
  if (!node || location.pathname !== '/auth/bale/embedded') return false;
  const session = node.content;
  node.remove();
  if (!/^[A-Za-z0-9_-]{43}$/.test(session)) throw new Error('Reopen Studio from Bale.');
  if (node.dataset.draft === '1') history.replaceState(null, '', location.pathname + '#bale');
  const request = window.fetch.bind(window);
  window.fetch = (input, options) => {
    const url = new URL(input instanceof Request ? input.url : String(input), location.href);
    if (url.origin !== location.origin || !url.pathname.startsWith('/api/')) {
      return request(input, options);
    }
    const headers = new Headers(options?.headers ?? (input instanceof Request ? input.headers : undefined));
    headers.set('X-Studio-Bale', session);
    return request(input, {...options, headers, credentials: 'omit', redirect: 'error'});
  };

  // Downloads and sandboxed previews cannot attach a custom request header by themselves.
  const preview = /^\/api\/publications\/[a-f0-9]{32}\/preview$/;
  const watch = new MutationObserver(() => {
    if (typeof document === 'undefined' || !document.body) {
      watch.disconnect();
      return;
    }
    for (const frame of document.querySelectorAll<HTMLIFrameElement>('iframe[sandbox=""][src]')) {
      const url = new URL(frame.src, location.href);
      if (url.origin !== location.origin || !preview.test(url.pathname)) continue;
      frame.removeAttribute('src');
      frame.dataset.preview = url.pathname;
      void fetch(url.pathname).then(async response => {
        if (response.ok && frame.dataset.preview === url.pathname) frame.srcdoc = await response.text();
      }).catch(() => {});
    }
  });
  watch.observe(document.body, {subtree: true, childList: true, attributes: true, attributeFilter: ['src']});
  window.addEventListener('pagehide', event => { if (!event.persisted) watch.disconnect(); });
  document.addEventListener('click', event => {
    const link = event.target instanceof Element ? event.target.closest('a') : null;
    if (!link) return;
    const url = new URL(link.href, location.href);
    if (url.origin !== location.origin || !url.pathname.startsWith('/api/')) return;
    event.preventDefault();
    if (preview.test(url.pathname)) {
      const frame = document.querySelector<HTMLIFrameElement>('iframe[data-preview="' + url.pathname + '"]');
      if (frame) {
        frame.scrollIntoView({block: 'center'});
        if (frame.requestFullscreen) void frame.requestFullscreen().catch(() => {});
      }
      return;
    }
    if (!/^\/api\/(conversations\/[\w-]+\/export|publications\/[a-f0-9]{32}\/source)$/.test(url.pathname)) return;
    void fetch(url.pathname).then(async response => {
      if (!response.ok) return;
      const anchor = document.createElement('a');
      anchor.href = URL.createObjectURL(await response.blob());
      anchor.download = url.pathname.endsWith('/source') ? 'site.zip' : 'chat.txt';
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(anchor.href), 60000);
    }).catch(() => {});
  });
  return true;
}
