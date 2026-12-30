// AppsFlyer qua appsflyer-capacitor-plugin 7.x. Từ 7.0.2 plugin native chỉ còn một hàm executeRpc, gọi thẳng nên không cần
// bundler. Thứ tự theo tài liệu 7.x: init → listener → onSessionReady → (iOS: hỏi ATT) → start().
const SESSION_READY_WAIT_MS = 10000;
const ATT_WAIT_MS = 60000;

const parse = v => { if (typeof v !== 'string') return v; try { return JSON.parse(v); } catch { return null; } };
const cap = (promise, ms) => new Promise(resolve => {
  const timer = setTimeout(resolve, ms);
  Promise.resolve(promise).catch(() => {}).then(() => { clearTimeout(timer); resolve(); });
});

export function createAppsFlyer({ plugin, platform, config, properties, plugins, warn }) {
  const queue = [];
  let started = false;

  async function rpc(method, params = {}) {
    const { responseJson } = await plugin.executeRpc({ requestJson: JSON.stringify({ method, params }) });
    const response = parse(responseJson);
    if (!response || !response.success) throw new Error(`${method}: ${(response && response.error && response.error.message) || responseJson}`);
    return response.data;
  }
  // Chỉ init + start là bắt buộc; bước phụ hỏng thì bỏ qua, không được kéo AppsFlyer (mất lượt cài) theo.
  const optional = async (label, body) => { try { await body(); } catch (e) { warn(`appsflyer ${label}: ${(e && e.message) || e}`); } };

  async function askAtt() {
    if (platform !== 'ios' || config.att === false) return;
    const att = plugins('AppTrackingTransparency'), admob = plugins('AdMob');
    if (att) await cap(att.requestPermission(), ATT_WAIT_MS);
    else if (admob && admob.requestTrackingAuthorization) await cap(admob.requestTrackingAuthorization(), ATT_WAIT_MS);
  }

  function logEvent(eventName, values = {}) {
    if (!started) { queue.push([eventName, values]); return; }   // gửi trước start() là SDK bỏ mất
    const eventValues = {};
    for (const k in values) if (values[k] != null && values[k] !== '') eventValues[k] = String(values[k]);
    rpc('logEvent', { eventName, eventValues }).catch(e => warn(`appsflyer ${e.message}`));
  }

  async function start() {
    if (!plugin.executeRpc) throw new Error('cần appsflyer-capacitor-plugin ≥ 7.0.2');

    let sessionReady;
    const ready = new Promise(resolve => { sessionReady = resolve; });
    plugin.addListener('rpcEvent', ({ envelopeJson }) => {
      const event = parse(envelopeJson);
      if (!event) return;
      if (event.event === 'onSessionReady') sessionReady();
      if (event.event === 'onConversionDataSuccess') {
        const data = parse(event.data);
        properties.setAttribution(data && parse(data.data) && typeof parse(data.data) === 'object' ? parse(data.data) : data);
      }
    });

    try {
      await rpc(platform === 'ios' ? 'initialize' : 'init',
        platform === 'ios' ? { devKey: config.devKey, appId: String(config.iosAppId || '') } : { devKey: config.devKey });
      if (config.debug) await optional('debug', () => rpc('isDebug', { isDebug: true }));
      await optional('conversion', () => rpc('registerConversionListener'));
      await optional('session', () => rpc('registerSessionReadyListener'));
      await optional('customer id', () => rpc('setCustomerUserId', { customerId: properties.playerId }));
      // Quá 10 giây không thấy onSessionReady vẫn start: thà sớm còn hơn mất lượt cài.
      await cap(ready, SESSION_READY_WAIT_MS);
      await optional('att', askAtt);
    } finally {
      await rpc('start');
      started = true;
    }
    queue.splice(0).forEach(([name, values]) => logEvent(name, values));
    await optional('uid', async () => properties.setAppsFlyerId(await rpc('getAppsFlyerUID')));
  }

  return { start, logEvent, get started() { return started; } };
}
