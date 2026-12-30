// @ezg/tracking — nạp file này là chạy: đọc window.EZG_TRACKING (ezg-tracking.config.js), khởi động AppsFlyer rồi Firebase,
// tự bắt nút HTML / quảng cáo / IAP. Game gọi thêm progression, tutorial, resource, feature_unlock (window.EzgTracking).
import { createCore } from './core.js';
import { createProperties } from './properties.js';
import { createFirebase } from './firebase.js';
import { createAppsFlyer } from './appsflyer.js';
import { attachAdMob, attachMax } from './ads.js';
import { attachCdvPurchase, trackPurchase } from './iap.js';
import { attachButtons } from './buttons.js';
import { browserStore, memoryStorage } from './store.js';

const STEP_MS = 90000;   // gồm cả lúc chờ người chơi trả lời hộp thoại ATT
const TICK_MS = 500;

export function create(win = window) {
  const config = win.EZG_TRACKING || {};
  const cap = win.Capacitor;
  const platform = cap && cap.getPlatform ? cap.getPlatform() : 'web';
  const native = platform === 'android' || platform === 'ios';
  let storage;
  try { storage = win.localStorage; } catch { /* bị chặn */ }
  const store = browserStore(storage || memoryStorage());
  const debug = !!config.debug || /[?&]trk=1\b/.test((win.location && win.location.search) || '');
  const warn = message => console.warn(`[trk] ${message}`);

  const plugins = name => {
    try { return native && cap.isPluginAvailable(name) ? cap.Plugins[name] : null; } catch { return null; }
  };

  let firebase = null, appsFlyer = null, placement = '';
  const sinks = [], triggers = {}, boot = [], attached = new Set();
  const properties = createProperties({ store, core: () => core, userInfo: () => (api.userInfo ? api.userInfo() : {}) });
  const core = createCore({
    store, warn,
    ready: () => !!(firebase && firebase.ready) || sinks.length > 0,
    send(name, params) {
      if (firebase && firebase.ready) firebase.send(name, params);
      sinks.forEach(sink => sink(name, params, properties));
    },
  });

  async function step(label, body) {
    const row = { label, state: 'ok' };
    boot.push(row);
    let timer;
    try {
      const timeout = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('quá giờ')), STEP_MS); });
      row.state = (await Promise.race([body(), timeout])) || 'ok';
    } catch (e) {
      row.state = `lỗi: ${(e && e.message) || e}`;
      warn(`${label}: ${row.state}`);
    } finally { clearTimeout(timer); }
  }

  const impression = info => {
    if (info.format === 'interstitial' || info.format === 'video_rewarded') properties.addIaa();   // trước event: lần đầu đã là is_iaa_user = 1
    core.adImpression({ ...info, placement: info.placement || placement });
  };
  const success = info => { properties.addIap(); core.iapPurchaseSuccess(info); };
  const failed = info => core.iapPurchaseFailed(info);
  const once = (key, body) => { if (!attached.has(key)) { attached.add(key); body(); } };

  /** Gắn plugin nào đã có mặt; gọi lại nhiều lần vô hại (plugin Cordova có thể nạp muộn). */
  function attach() {
    const admob = plugins('AdMob');
    if (admob) once('admob', () => attachAdMob(admob, impression));
    if (win.CdvPurchase && win.CdvPurchase.store)
      once('cdv', () => attachCdvPurchase(win.CdvPurchase, { store, success, failed, triggerOf: id => triggers[id] || 'click' }));
  }

  const api = {
    config, platform, plugins, boot, debug,
    log: core.log,
    /** Game gán: () => ({ playerId, progression, currencies: { gem: 10 } }). Không gán vẫn chạy. */
    userInfo: null,
    get userProperties() { return properties.values(); },
    get playerId() { return properties.playerId; },
    get currentProgression() { return core.currentProgression; },
    get enabled() { return core.enabled; },
    set enabled(value) { core.enabled = value; },

    send: core.send,
    progressionStart: core.progressionStart, progressionEnd: core.progressionEnd, progressionResume: core.progressionResume,
    tutorialStart: core.tutorialStart, tutorialEnd: core.tutorialEnd,
    resourceEarn: core.resourceEarn, resourceBuy: core.resourceBuy, resourceSpend: core.resourceSpend,
    featureUnlock: core.featureUnlock, buttonClick: core.buttonClick,

    /** Đặt trước khi hiện quảng cáo: tên chỗ hiện (shop, revive…), đi vào param placement. */
    setAdPlacement(name) { placement = name || ''; },
    /** Cho plugin quảng cáo khác: { platform, network, format, unitId, value, currency, placement }. */
    adImpression: impression,
    /** Gói này đang được bán từ popup tự bật lên → trigger_type = popup. */
    setIapTrigger(productId, trigger) { triggers[productId] = trigger; },
    /** Cho plugin IAP khác: trackPurchase(() => plugin.buy(...), { productId, price, currency, trigger }). */
    trackPurchase: (run, info) => trackPurchase(run, info || {}, { success, failed }),
    iapPurchaseSuccess: success, iapPurchaseFailed: failed,

    /** Event riêng cho AppsFlyer; gọi trước khi SDK sẵn sàng thì được giữ lại. */
    appsFlyerEvent(name, values) { if (appsFlyer) appsFlyer.logEvent(name, values); },
    /** Thêm đích nhận event (test, công cụ nội bộ): (name, params) => void. */
    addSink(sink) { sinks.push(sink); core.tick(); },
    /** Chỉ gọi khi config.autoStart = false: gọi sau khi save của game nạp xong. */
    start: options => core.start({ resumesRun: !!config.resumesRun, ...options }),
  };

  // ---------------------------------------------------------------- khởi động
  if (debug) sinks.push((name, params) => console.log('[trk]', name, params));
  const doc = win.document;

  // AppsFlyer TRƯỚC MỌI THỨ, ngay lúc nạp file: lượt cài chỉ được tính khi start() đã chạy.
  const af = { ...config.appsFlyer, debug };
  const afPlugin = plugins('AppsFlyerPlugin');
  if (afPlugin && af.devKey) {
    appsFlyer = createAppsFlyer({ plugin: afPlugin, platform, config: af, properties, plugins, warn });
    step('appsflyer', appsFlyer.start);
  } else boot.push({ label: 'appsflyer', state: native ? 'tắt: thiếu plugin hoặc devKey' : 'tắt: web' });

  const fbPlugin = config.firebase === false ? null : plugins('FirebaseAnalytics');
  if (fbPlugin) {
    firebase = createFirebase({ plugin: fbPlugin, properties, warn });
    step('firebase', () => firebase.start().then(() => core.tick()));
  } else boot.push({ label: 'firebase', state: native ? 'tắt: thiếu plugin' : 'tắt: web' });

  once('max', () => attachMax(win, impression));
  if (config.buttons !== false) attachButtons(doc, core.buttonClick, config.screenName);
  attach();
  // Đăng ký trước code game nên chạy trước handler deviceready của game (nơi game gọi store.initialize()).
  doc.addEventListener('deviceready', attach);
  win.addEventListener('load', attach);

  const autoStart = () => { attach(); if (config.autoStart !== false) api.start(); };
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', autoStart); else autoStart();

  doc.addEventListener('visibilitychange', () => { if (doc.visibilityState === 'hidden') core.pause(); else core.resume(); });
  win.addEventListener('pagehide', () => core.pause());
  const timer = setInterval(core.tick, TICK_MS);
  if (timer.unref) timer.unref();   // chỉ có ở node (test)

  return api;
}

// Nạp hai lần (script tag + import) vẫn chỉ một bản chạy.
const EzgTracking = typeof window === 'undefined' ? null : (window.EzgTracking = window.EzgTracking || create(window));
export default EzgTracking;
