// button_click cho nút HTML. Nút vẽ trong canvas thì game gọi EzgTracking.buttonClick(screen, button).
const BUTTONS = '[data-track],button,a[href],[role="button"],input[type="button"],input[type="submit"],[data-act],[onclick]';

/** Tên nút cố định: data-track → data-act → id → name → class đầu tiên. Không lấy chữ trên nút vì nó đổi theo ngôn ngữ. */
export function buttonName(el) {
  const data = el.dataset || {};
  return data.track || (data.act || '').split(':').slice(0, 2).join('_') || el.id || el.name
    || String((el.getAttribute && el.getAttribute('class')) || '').trim().split(/\s+/)[0] || (el.tagName || 'button').toLowerCase();
}

export function attachButtons(doc, click, screenOf) {
  doc.addEventListener('click', event => {
    try {
      const el = event.target && event.target.closest && event.target.closest(BUTTONS);
      if (!el || el.disabled || (el.dataset && el.dataset.track === 'off')) return;
      if (el.getAttribute && el.getAttribute('aria-disabled') === 'true') return;
      const holder = el.closest('[data-screen]');
      click((holder && holder.dataset.screen) || (screenOf && screenOf(el)) || 'main_screen', buttonName(el));
    } catch (e) { console.warn('[trk] button', e); }
  }, true);
}
