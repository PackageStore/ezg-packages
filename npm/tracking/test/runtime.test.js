// Chạy cả gói với cầu nối Capacitor giả: thứ tự khởi động, user property, nút, quảng cáo, IAP.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { create } from '../src/index.js';
import { memoryStorage } from '../src/store.js';
import { schemaErrors } from './helpers.js';

const settle = (ms = 0) => new Promise(r => setTimeout(r, ms));

class Target extends EventTarget {
  fire(type, fields) { this.dispatchEvent(Object.assign(new Event(type), fields)); }
}

function app({ platform = 'android', config = {}, storage = memoryStorage(), extra = {}, CdvPurchase } = {}) {
  const calls = [], events = [], props = {}, listeners = {};
  const native = name => (method, params) => { calls.push(`${name}.${method}`); return params; };
  const af = native('af');
  const Plugins = {
    FirebaseAnalytics: {
      setUserId: async p => native('fb')('setUserId', p),
      setUserProperty: async ({ key, value }) => { assert.equal(typeof value, 'string'); assert.ok(value.length <= 36); props[key] = value; },
      logEvent: async ({ name, params }) => { events.push({ name, params, props: { ...props } }); },
    },
    AppsFlyerPlugin: {
      addListener: (event, cb) => { listeners[event] = cb; },
      executeRpc: async ({ requestJson }) => {
        const { method, params } = JSON.parse(requestJson);
        af(method === 'logEvent' ? `logEvent:${params.eventName}` : method, params);
        if (method === 'registerSessionReadyListener') queueMicrotask(() => listeners.rpcEvent({ envelopeJson: '{"event":"onSessionReady","data":{}}' }));
        return { responseJson: JSON.stringify({ success: true, data: method === 'getAppsFlyerUID' ? '123-456' : null }) };
      },
    },
    ...extra,
  };
  const document = Object.assign(new Target(), { readyState: 'loading', visibilityState: 'visible' });
  const win = Object.assign(new Target(), {
    EZG_TRACKING: { appsFlyer: { devKey: 'KEY', iosAppId: '42' }, ...config }, localStorage: storage, document, location: { search: '' }, CdvPurchase,
    Capacitor: { getPlatform: () => platform, isPluginAvailable: n => n in Plugins, Plugins },
  });
  const trk = create(win);
  return { trk, win, document, calls, events, props, listeners, storage, ready: () => document.fire('DOMContentLoaded'),
    ok: () => assert.deepEqual(events.flatMap(e => schemaErrors(e.name, e.params)), []) };
}

test('AppsFlyer: init → listener → customer id → start, chỉ start sau onSessionReady; event sớm được giữ', async () => {
  const a = app();
  a.trk.appsFlyerEvent('af_x', { v: 1 });
  await settle(5);
  assert.deepEqual(a.calls.filter(c => c.startsWith('af.')),
    ['af.init', 'af.registerConversionListener', 'af.registerSessionReadyListener', 'af.setCustomerUserId', 'af.start', 'af.logEvent:af_x', 'af.getAppsFlyerUID']);
  a.listeners.rpcEvent({ envelopeJson: JSON.stringify({ event: 'onConversionDataSuccess', data: { media_source: 'net_int', campaign: 'c1' } }) });
  assert.equal(a.trk.userProperties.ua_network, 'net_int');
  assert.equal(a.trk.userProperties.appsflyer_id, '123-456');
});

test('iOS: hỏi ATT trước start', async () => {
  const order = [];
  const a = app({ platform: 'ios', extra: { AppTrackingTransparency: { requestPermission: async () => { order.push(a.calls.includes('af.start') ? 'sau' : 'trước'); } } } });
  await settle(5);
  assert.deepEqual(order, ['trước']);
  assert.ok(a.calls.includes('af.initialize') && a.calls.includes('af.start'));
});

test('AppsFlyer hỏng không chặn Firebase', async () => {
  const a = app({ extra: { AppsFlyerPlugin: { addListener() {}, executeRpc: async () => { throw new Error('x'); } } } });
  await settle(5); a.ready();
  a.trk.featureUnlock('shop');
  assert.equal(a.events.length, 1);
  a.ok();
});

test('event trước khi Firebase sẵn sàng không mất, kèm đủ user property', async () => {
  const a = app();
  a.trk.userInfo = () => ({ currencies: { gem: 12 } });
  a.trk.progressionStart('1-1');
  await settle(5); a.ready();
  assert.equal(a.events[0].name, 'progression');
  const p = a.events[0].props;
  assert.deepEqual([p.current_progression, p.is_iap_user, p.active_day, p.remain_gem, p.ua_network], ['1-1', '0', '0', '12', 'Unattributed']);
  assert.equal(p.player_id.length, 36);
  a.ok();
});

test('nút HTML: tên cố định, bỏ nút bị khoá', async () => {
  const a = app(); await settle(5); a.ready();
  const el = (fields, screen) => ({ dataset: {}, tagName: 'BUTTON', getAttribute: () => null, ...fields,
    closest(sel) { return sel === '[data-screen]' ? (screen ? { dataset: { screen } } : null) : this; } });
  const press = target => { const e = new Event('click'); Object.defineProperty(e, 'target', { value: target }); a.document.dispatchEvent(e); };
  press(el({ dataset: { track: 'BuyGem' } }, 'shop')); press(el({ id: 'play' })); press(el({ id: 'x', disabled: true })); press(el({ dataset: { track: 'off' } }));
  assert.deepEqual(a.events.map(e => [e.params.screen_name, e.params.button_name]), [['shop', 'buy_gem'], ['main_screen', 'play']]);
  a.ok();
});

test('quảng cáo MAX và AdMob: doanh thu, format, is_iaa_user có ngay ở lần đầu', async () => {
  const hooks = {};
  const a = app({ extra: { AdMob: { addListener: async (e, cb) => { hooks[e] = cb; } } } });
  await settle(5); a.ready();
  a.trk.setAdPlacement('revive');
  a.win.fire('OnRewardedAdDisplayedEvent', { adUnitId: 'u1', networkName: 'Net', revenue: 0.02, placement: '' });
  a.win.fire('OnBannerAdLoadedEvent', { adUnitId: 'u2', networkName: 'Net', revenue: -1, placement: 'home' });
  hooks.interstitialAdImpression({ adUnitId: 'u3', valueMicros: 1500, currencyCode: 'VND', networkName: '' });
  assert.deepEqual(a.events.map(e => [e.params.ad_platform, e.params.ad_format, e.params.value, e.params.currency, e.params.placement, e.props.iaa_count]),
    [['Max', 'video_rewarded', 0.02, 'USD', 'revive', '1'], ['Max', 'banner', 0, 'USD', 'home', '1'], ['Admob', 'interstitial', 0.0015, 'VND', 'revive', '2']]);
  a.ok();
});

function fakeShop() {
  const cb = {};
  const store = {
    order: async () => {}, error: f => { cb.error = f; }, when: () => ({ finished: f => { cb.finished = f; } }),
    get: () => ({ getOffer: () => ({ pricingPhases: [{ priceMicros: 1990000, currency: 'USD' }] }) }),
  };
  return { cb, CdvPurchase: { store, ErrorCode: { PAYMENT_CANCELLED: 6777006, 6777006: 'PAYMENT_CANCELLED', NETWORK: 6777009, 6777009: 'NETWORK' } } };
}

test('CdvPurchase: mua xong, huỷ, khôi phục, giao lại', async () => {
  const shop = fakeShop(), a = app({ CdvPurchase: shop.CdvPurchase }); await settle(5); a.ready();
  const { store } = shop.CdvPurchase, done = (id, tx) => shop.cb.finished({ transactionId: tx, products: [{ id }] });
  done('old', 't0');                                             // khôi phục gói cũ: không tính
  shop.cb.error({ code: 1, message: 'load failed' });            // lỗi tải danh sách gói: không tính
  await store.order({ productId: 'gem1' }); done('gem1', 't1'); done('gem1', 't1');
  a.trk.setIapTrigger('gem2', 'popup');
  await store.order({ productId: 'gem2' }); shop.cb.error({ code: 6777006, message: 'x', productId: null });
  await store.order({ productId: 'gem1' }); shop.cb.error({ code: 6777009, message: 'x', productId: 'gem1' });
  assert.deepEqual(a.events.map(e => [e.params.product_id, e.params.purchase_status, e.params.trigger_type, e.params.fail_reason, e.params.price, e.props.iap_count]),
    [['gem1', 1, 'click', undefined, 1.99, '1'], ['gem2', 0, 'popup', 'UserCancelled', 1.99, '1'], ['gem1', 0, 'click', 'NETWORK', 1.99, '1']]);
  a.ok();
});

test('CdvPurchase: app bị tắt giữa lúc mua, đơn giao ở lần mở sau vẫn tính một lần', async () => {
  const s1 = fakeShop(), a = app({ CdvPurchase: s1.CdvPurchase }); await settle(5); a.ready();
  await s1.CdvPurchase.store.order({ productId: 'gem1' });
  const s2 = fakeShop(), b = app({ CdvPurchase: s2.CdvPurchase, storage: a.storage }); await settle(5); b.ready();
  s2.cb.finished({ transactionId: 't9', products: [{ id: 'gem1' }] });
  assert.equal(b.events.length, 1);
  assert.equal(b.events[0].params.purchase_status, 1);
});

test('trackPurchase: trả lại kết quả / lỗi gốc của lệnh mua', async () => {
  const a = app(); await settle(5); a.ready();
  assert.equal(await a.trk.trackPurchase(async () => 'receipt', { productId: 'p', price: 1, currency: 'USD' }), 'receipt');
  const error = Object.assign(new Error('Purchase was cancelled'), { code: '1', userCancelled: true });
  await assert.rejects(a.trk.trackPurchase(async () => { throw error; }, { productId: 'p' }), error);
  assert.deepEqual(a.events.map(e => [e.params.purchase_status, e.params.fail_reason, e.params.error_code]), [[1, undefined, 'null'], [0, 'UserCancelled', '1']]);
  a.ok();
});

test('trên web thường: không plugin, không lỗi, vẫn ghi log', async () => {
  const a = app({ platform: 'web' }); await settle(5); a.ready();
  a.trk.featureUnlock('shop');
  assert.equal(a.events.length, 0);
  assert.equal(a.trk.log.length, 1);
});
