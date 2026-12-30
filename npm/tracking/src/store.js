// Chỗ nhớ giữa các lần mở app. localStorage bị chặn / đầy thì vẫn chạy, chỉ mất phần nhớ.
const PREFIX = 'ezg_trk.';

export function browserStore(storage) {
  const guard = (fn, fallback) => { try { return fn(); } catch { return fallback; } };
  return {
    get: key => guard(() => storage.getItem(PREFIX + key), null),
    set: (key, value) => guard(() => storage.setItem(PREFIX + key, String(value))),
    del: key => guard(() => storage.removeItem(PREFIX + key)),
    getJson(key) { const raw = this.get(key); return raw ? guard(() => JSON.parse(raw), null) : null; },
    setJson(key, value) { this.set(key, JSON.stringify(value)); },
    getInt(key) { return parseInt(this.get(key), 10) || 0; },
  };
}

export function memoryStorage() {
  const map = new Map();
  return {
    getItem: k => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => { map.set(k, String(v)); },
    removeItem: k => { map.delete(k); },
  };
}
