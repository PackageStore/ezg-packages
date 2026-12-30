// User property theo tab "User Properties" của sheet: mọi giá trị là chuỗi, tối đa 36 ký tự (giới hạn Firebase).
import { toSnake } from './text.js';

const VALUE_MAX = 36;
const usable = v => v != null && String(v).trim() !== '';
const uuid = () => (globalThis.crypto && crypto.randomUUID ? crypto.randomUUID()
  : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
    const r = Math.random() * 16 | 0;
    return (c === 'x' ? r : (r & 3) | 8).toString(16);
  }));

/** Dữ liệu cài đặt của AppsFlyer → ua_*; cùng luật với TrackingService.SetUAProperties (Unity). */
export function uaProperties(data) {
  const out = (network, campaign, adgroup, creative) =>
    ({ ua_network: network, ua_campaign: campaign, ua_adgroup: adgroup, ua_creative: creative });
  if (!data) return out('Unattributed', 'Unattributed', 'Unattributed', 'Unattributed');
  const source = usable(data.media_source) ? data.media_source : '';
  const adset = 'adset' in data ? data.adset : data.adset_id, ad = 'ad' in data ? data.ad : data.ad_id;
  const fallback = /organic/i.test(source) ? source : 'Unavailable';
  const or = v => (usable(v) ? String(v) : fallback);
  return out(or(source), or(data.campaign), or(adset), or(ad));
}

export function createProperties({ store, core, userInfo, today = () => new Date() }) {
  let playerId = store.get('player_id');
  if (!playerId) { playerId = uuid(); store.set('player_id', playerId); }

  let appsFlyerId = '';
  let ua = store.getJson('ua');

  function countActiveDay() {
    const d = today(), day = `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`;
    if (store.get('last_day') === day) return;
    store.set('last_day', day);
    store.set('active_days', store.getInt('active_days') + 1);
  }

  function values() {
    countActiveDay();
    let info = {};
    try { info = userInfo() || {}; } catch (e) { console.warn('[trk] userInfo', e); }
    const iap = store.getInt('iap_count'), iaa = store.getInt('iaa_count');
    const raw = {
      player_id: info.playerId || playerId, appsflyer_id: appsFlyerId,
      current_progression: info.progression != null ? info.progression : core().currentProgression,
      is_iap_user: iap ? 1 : 0, iap_count: iap, is_iaa_user: iaa ? 1 : 0, iaa_count: iaa,
      active_day: Math.max(0, store.getInt('active_days') - 1),   // 0 = ngày cài
      ...uaProperties(ua),
    };
    const remain = { ...store.getJson('remain'), ...info.currencies };
    for (const name in remain) raw[`remain_${toSnake(name)}`] = remain[name];
    const out = {};
    for (const k in raw) if (usable(raw[k])) out[k] = String(raw[k]).slice(0, VALUE_MAX);
    return out;
  }

  return {
    get playerId() { return playerId; },
    values,
    addIap: () => store.set('iap_count', store.getInt('iap_count') + 1),
    addIaa: () => store.set('iaa_count', store.getInt('iaa_count') + 1),
    setAppsFlyerId: id => { appsFlyerId = id || ''; },
    // null không bao giờ xoá dữ liệu đã về
    setAttribution: data => { if (data && typeof data === 'object') { ua = data; store.setJson('ua', data); } },
  };
}
