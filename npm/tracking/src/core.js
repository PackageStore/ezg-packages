// Bộ event CORE: tên event / param và mọi luật (gộp tài nguyên 1,5 giây, play_index, duration, quit khi thoát app) giống
// CoreTracking.cs của com.ezg.tracking. Sửa luật ở một bên thì sửa cả bên kia; test hai bên cùng soát schema/core-events.json.
import { toSnake, truncate } from './text.js';

export const LOG_MAX = 200;
export const QUEUE_MAX = 256;
export const RESOURCE_MERGE_MS = 1500;
export const QUIT_AFTER_BACKGROUND_MS = 30 * 60 * 1000;

const KEY_PENDING_RUN = 'pending_run';
const KEY_CURRENT = 'current_progression';
const RESERVED = new Set(['category', 'progression1', 'progression2', 'progression3', 'play_index', 'status', 'duration']);
const END_STATUS = new Set(['win', 'lose', 'complete', 'quit']);

const numbers = text => (String(text).match(/\d+/g) || []).map(Number);

/** So hai cấp tiến trình theo các cụm số bên trong ("1-12" > "1-2"). Bên nào không có số thì bên mới lớn hơn. */
export function compareProgression(next, current) {
  if (!current) return 1;
  if (next === current) return 0;
  const a = numbers(next), b = numbers(current);
  if (!a.length || !b.length) return 1;
  for (let i = 0; i < Math.min(a.length, b.length); i++) if (a[i] !== b[i]) return a[i] - b[i];
  return a.length - b.length;
}

/**
 * @param {object} env
 * @param {(name: string, params: object) => void} env.send  đích gửi
 * @param {() => boolean} env.ready  đích đã sẵn sàng chưa (chưa thì event xếp hàng)
 * @param {object} env.store  browserStore()
 * @param {() => number} [env.now]  đồng hồ chạy đều (ms)
 * @param {() => number} [env.wall]  giờ thật (ms)
 * @param {(msg: string) => void} [env.warn]
 */
export function createCore({ send, ready, store, now = () => performance.now(), wall = () => Date.now(), warn = () => {} }) {
  const queue = [], log = [], buckets = [];
  let started = false, enabled = true;
  let run = null, expired = null, current = store.get(KEY_CURRENT) || '';

  // ---------------------------------------------------------------- hàng đợi
  const text = (params, name, value) => { if (value != null && value !== '') params[name] = truncate(String(value)); };

  function dispatch(name, params) {
    if (!enabled) return;
    try { send(name, params); } catch (e) { warn(`${name} failed: ${e}`); }   // tracking không bao giờ chặn game
  }

  function flushQueue() {
    if (!queue.length || !started || !ready()) return;
    queue.splice(0).forEach(([name, params]) => dispatch(name, params));
  }

  function emit(name, params = {}) {
    if (!name) return;
    log.push({ t: wall(), name, params });
    if (log.length > LOG_MAX) log.shift();
    if (started && ready()) { flushQueue(); dispatch(name, params); return; }
    if (queue.length < QUEUE_MAX) queue.push([name, params]);   // đầy thì bỏ event mới: đoạn đầu người chơi mới quý hơn
  }

  // ---------------------------------------------------------------- resource_earn / buy / spend
  function flushBuckets(lastAtOrBefore, includeSession) {
    for (let i = 0; i < buckets.length; i++) {
      const b = buckets[i];
      if (b.untilSessionEnd ? !includeSession : b.at > lastAtOrBefore) continue;
      buckets.splice(i--, 1);
      const p = {};
      text(p, 'item_type', b.itemType); text(p, 'item_name', b.item); text(p, 'source_type', b.source); text(p, 'source_id', b.sourceId);
      p.value = b.value; p.remain_value = b.remain;
      emit(b.event, p);
    }
  }
  const flushMerged = () => flushBuckets(Infinity, false);

  function resource(event, { item, value, remain, source, sourceId, itemType = 'currency', untilSessionEnd = false } = {}) {
    const name = toSnake(item), src = toSnake(source), id = sourceId == null || sourceId === '' ? null : truncate(String(sourceId).trim());
    if (!name) return warn(`${event}: không có item, không log`);
    if (!(value > 0)) return warn(`${event} ${name}: value phải dương (đang là ${value}), không log`);
    if (!Number.isFinite(remain)) return warn(`${event} ${name}: thiếu remain (số dư sau khi nhận / tiêu), không log`);
    if (!src || src === 'other') warn(`${event} ${name}: thiếu source (hoặc 'other') — truyền tính năng nhận / tiêu theo tab Rule`);
    if (itemType === 'currency') store.setJson('remain', { ...store.getJson('remain'), [name]: remain });
    const same = buckets.find(b => b.event === event && b.item === name && b.itemType === itemType && b.source === src
      && b.sourceId === id && b.untilSessionEnd === untilSessionEnd);
    if (same) { same.value += value; same.remain = remain; same.at = now(); return; }
    buckets.push({ event, item: name, itemType, source: src, sourceId: id, value, remain, at: now(), untilSessionEnd });
  }

  // ---------------------------------------------------------------- progression
  const savePending = () => store.setJson(KEY_PENDING_RUN, run);
  const loadPending = () => { const r = store.getJson(KEY_PENDING_RUN); return r && r.p1 ? r : null; };
  const runParams = (r, status) => {
    const p = {};
    text(p, 'category', r.category); text(p, 'progression1', r.p1); text(p, 'progression2', r.p2);
    if (Number.isInteger(r.p3)) p.progression3 = r.p3;
    p.play_index = r.playIndex; p.status = status;
    return p;
  };

  function openRun(category, p1, p2, p3) {
    flushMerged();   // tài nguyên trước lượt chơi phải tới trước event start
    const key = `play_index.${category}|${p1}|${p2 || ''}`;
    run = { category, p1, p2: p2 || '', p3, playIndex: store.getInt(key) + 1, elapsed: 0, pausedAt: 0, from: now() };
    store.set(key, run.playIndex);
    if (category === 'main_gameplay' && compareProgression(p1, current) > 0) { current = p1; store.set(KEY_CURRENT, p1); }
    savePending();
    emit('progression', runParams(run, 'start'));
  }

  function sendEnd(r, status, custom) {
    store.del(KEY_PENDING_RUN);
    flushMerged();
    const p = runParams(r, status);
    p.duration = Math.round(r.elapsed / 1000);
    for (const k in custom || {}) {
      if (RESERVED.has(k)) warn(`progression: param '${k}' do package quản lý, bỏ giá trị của game`);
      else if (custom[k] != null) p[k] = custom[k];
    }
    emit('progression', p);
  }

  function closeRun(status, custom) {
    const r = run;
    run = null;
    if (!r.pausedAt) r.elapsed += Math.max(0, now() - r.from);
    sendEnd(r, status, custom);
  }

  function closeInterrupted() { const r = loadPending(); if (r) sendEnd(r, 'quit'); }

  function reopenExpired() {
    const r = expired;
    expired = null;
    openRun(r.category, r.p1, r.p2, r.p3);
    if (r.resumedAt != null) run.from = r.resumedAt;   // tính cả đoạn đã chơi từ lúc quay lại app
  }

  // ---------------------------------------------------------------- các event một phát
  function tutorial(category, name, index) {
    if (!(index >= 1)) warn(`tutorial ${name}: index đếm từ 1 (đang là ${index})`);
    const p = {};
    text(p, 'tut_category', category); text(p, 'tut_name', toSnake(name));
    p.tut_index = Math.trunc(index) || 1;
    emit('tutorial', p);
  }

  function iap(success, { productId, price, currency, trigger, reason, errorCode } = {}) {
    flushMerged();
    const p = {};
    text(p, 'product_id', productId || 'unknown'); text(p, 'trigger_type', trigger === 'popup' ? 'popup' : 'click');
    p.purchase_status = success ? 1 : 0;
    if (price > 0) p.price = price;
    text(p, 'currency', currency);
    if (!success) text(p, 'fail_reason', reason || 'Unknown');
    text(p, 'error_code', errorCode == null || errorCode === '' ? 'null' : errorCode);
    emit('iap_purchase', p);
  }

  return {
    log,
    get queued() { return queue.length; },
    get currentProgression() { return current; },
    get running() { return !!run; },
    get enabled() { return enabled; },
    set enabled(value) { enabled = !!value; },
    send: emit,

    /** Gọi một lần sau khi save của game đã nạp. */
    start({ resumesRun = false } = {}) {
      if (started) return;
      started = true;
      const pending = run ? null : loadPending();
      if (pending && !resumesRun) closeInterrupted();
      else if (pending && pending.pausedAt && wall() - pending.pausedAt >= QUIT_AFTER_BACKGROUND_MS) {
        closeInterrupted();
        expired = { ...pending, resumedAt: null };
      }
      flushQueue();
    },
    tick() { if (buckets.length) flushBuckets(now() - RESOURCE_MERGE_MS, false); flushQueue(); },
    pause() {
      flushBuckets(Infinity, true);
      if (!run || run.pausedAt) return;
      run.elapsed += Math.max(0, now() - run.from);
      run.pausedAt = wall();
      savePending();
    },
    resume() {
      if (!run || !run.pausedAt) return;
      if (wall() - run.pausedAt >= QUIT_AFTER_BACKGROUND_MS) {
        const r = run;
        closeRun('quit');
        expired = { ...r, resumedAt: now() };
        return;
      }
      run.pausedAt = 0;
      run.from = now();
    },

    progressionStart(progression1, { category = 'main_gameplay', progression2 = '', progression3 } = {}) {
      if (progression1 == null || progression1 === '') return warn('progressionStart: thiếu progression1, bỏ qua');
      if (run) closeRun('quit'); else closeInterrupted();
      expired = null;
      openRun(category || 'main_gameplay', String(progression1), progression2 == null ? '' : String(progression2), progression3);
    },
    progressionEnd(result, customParams) {
      if (!END_STATUS.has(result)) return warn(`progressionEnd: '${result}' không hợp lệ (win / lose / complete / quit), bỏ qua`);
      if (!run) {
        if (!expired) return warn(`progressionEnd(${result}) nhưng chưa có progressionStart, bỏ qua`);
        reopenExpired();
      }
      closeRun(result, customParams);
    },
    progressionResume() {
      if (run) return true;
      if (expired) { reopenExpired(); return true; }
      const pending = loadPending();
      if (!pending) return false;
      run = { ...pending, pausedAt: 0, from: now() };
      savePending();
      return true;
    },

    tutorialStart: (name, index) => tutorial('tutorial_start', name, index),
    tutorialEnd: (name, index) => tutorial('tutorial_end', name, index),
    resourceEarn: options => resource('resource_earn', options),
    resourceBuy: options => resource('resource_buy', options),
    resourceSpend: options => resource('resource_spend', options),
    flushResources: () => flushBuckets(Infinity, true),
    featureUnlock(name, category = 'feature') {
      const p = {};
      text(p, 'feature_category', category); text(p, 'feature_name', toSnake(name));
      emit('feature_unlock', p);
    },
    buttonClick(screen, button) {
      const p = {};
      text(p, 'screen_name', toSnake(screen) || 'unknown'); text(p, 'button_name', toSnake(button) || 'unknown');
      emit('button_click', p);
    },
    adImpression({ platform, network, format, unitId, value, placement, currency } = {}) {
      const p = {};
      text(p, 'ad_platform', platform); text(p, 'ad_network', network || 'unknown'); text(p, 'ad_format', format);
      text(p, 'ad_unit_id', unitId || 'unknown'); text(p, 'currency', currency || 'USD');
      p.value = value > 0 ? value : 0;   // SDK trả -1 khi không có số liệu
      text(p, 'placement', placement);
      emit('ad_impression', p);
    },
    iapPurchaseSuccess: options => iap(true, options),
    iapPurchaseFailed: options => iap(false, options),
  };
}
