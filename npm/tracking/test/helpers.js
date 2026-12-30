import { readFileSync } from 'node:fs';
import { createCore } from '../src/core.js';
import { browserStore, memoryStorage } from '../src/store.js';

export const schema = JSON.parse(readFileSync(new URL('../schema/core-events.json', import.meta.url), 'utf8'));

/** Soát một event theo schema chung; trả danh sách lỗi. */
export function schemaErrors(name, params) {
  const def = schema.events.find(e => e.name === name);
  if (!def) return [`event '${name}' không có trong schema`];
  const errors = [];
  for (const p of def.params) {
    const value = params[p.name], label = `${name}.${p.name}`;
    if (value === undefined) { if (p.required) errors.push(`${label}: thiếu`); continue; }
    if (p.type === 'string' ? typeof value !== 'string' : typeof value !== 'number') errors.push(`${label}: sai kiểu ${typeof value}`);
    if (p.type === 'int64' && !Number.isInteger(value)) errors.push(`${label}: phải là số nguyên`);
    if (p.values && !p.values.includes(String(value))) errors.push(`${label}: '${value}' ngoài danh sách`);
    if (p.min != null && value < p.min) errors.push(`${label}: ${value} < ${p.min}`);
  }
  for (const k in params) if (!def.params.some(p => p.name === k) && !(def.allowCustomParams && k.startsWith('custom_'))) errors.push(`${name}: param '${k}' ngoài schema`);
  return errors;
}

/** Game giả: đồng hồ tay, chỗ nhớ giữ qua các lần "mở app". */
export function fixture() {
  const storage = memoryStorage();
  const f = {
    now: 1000, wall: 1.7e12, ready: true, sent: [], errors: [], warnings: [],
    open(options) {
      f.core = createCore({
        store: browserStore(storage), now: () => f.now, wall: () => f.wall, ready: () => f.ready, warn: m => f.warnings.push(m),
        send(name, params) { f.errors.push(...schemaErrors(name, params)); f.sent.push({ name, ...params }); },
      });
      f.core.start(options);
      return f.core;
    },
    pass(ms) { f.now += ms; f.wall += ms; },
    take() { return f.sent.splice(0); },
  };
  f.open();
  return f;
}
