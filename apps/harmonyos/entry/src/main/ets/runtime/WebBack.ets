// Use upstream dismissal handlers. Never navigate ArkWeb history or click an
// arbitrary dialog button (it could approve an action or discard a draft).
export const WEB_BACK = `(() => {
  if (location.origin !== 'http://127.0.0.1:19592') return 'ignore';
  const visible = (el) => !el.closest('[inert],[hidden],[aria-hidden="true"]') &&
    el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
  const layers = document.querySelectorAll('[role="dialog"],[role="alertdialog"],[role="menu"],[role="listbox"],[data-shortcut-modal]');
  const top = Array.from(layers).reverse().find(el =>
    el.getAttribute('data-shortcut-modal') !== 'sidebar' && visible(el));
  if (top) {
    const target = top.contains(document.activeElement) ? document.activeElement : top;
    target.dispatchEvent(new KeyboardEvent('keydown', {key:'Escape', code:'Escape', bubbles:true, cancelable:true}));
    return 'layer';
  }
  const mask = document.querySelector('[data-sidebar-drawer]:not([data-sidebar-collapsed]) > [data-sidebar-mask]');
  if (mask) {
    mask.click();
    return 'sidebar';
  }
  const panel = document.querySelector('[data-sidebar-right-panel][data-sidebar-right-open] [data-sidebar-right-toggle]');
  if (panel && visible(panel)) {
    panel.click();
    return 'rightbar';
  }
  return 'root';
})()`;
