// Firebase Analytics qua plugin @capacitor-firebase/analytics. User property đổi mới gửi, luôn TRƯỚC event đi kèm.
export function createFirebase({ plugin, properties, warn }) {
  const sent = {};
  let on = false;
  const quiet = promise => { Promise.resolve(promise).catch(e => warn(`firebase: ${(e && e.message) || e}`)); };

  function syncProperties() {
    const values = properties.values();
    for (const key in values) {
      if (sent[key] === values[key]) continue;
      sent[key] = values[key];
      quiet(plugin.setUserProperty({ key, value: values[key] }));
    }
  }

  return {
    get ready() { return on; },
    async start() {
      await plugin.setUserId({ userId: properties.playerId });
      on = true;
    },
    // Cầu nối Capacitor giữ đúng thứ tự lệnh gọi, nên không cần chờ từng lệnh.
    send(name, params) { syncProperties(); quiet(plugin.logEvent({ name, params })); },
  };
}
