// iap_purchase: cordova-plugin-purchase (CdvPurchase) tự gắn; plugin khác bọc lệnh mua bằng trackPurchase().
const PENDING = 'iap_pending';
const SEEN = 'iap_seen';
const SEEN_MAX = 50;
const CANCELLED = 'UserCancelled';   // cùng chữ với Unity IAP

const isCancel = e => !!e && (e.userCancelled === true || /cancel/i.test(`${e.code || ''} ${e.message || e}`));
const codeOf = e => (e && e.code != null ? String(e.code) : null);

/** Bọc một lệnh mua bất kỳ: xong → thành công, ném lỗi → thất bại. Trả lại đúng kết quả / lỗi của lệnh mua. */
export async function trackPurchase(run, info, { success, failed }) {
  let result;
  try {
    result = await run();
  } catch (e) {
    failed({ ...info, reason: isCancel(e) ? CANCELLED : (e && e.message) || 'Unknown', errorCode: codeOf(e) });
    throw e;
  }
  success(info);
  return result;
}

export function attachCdvPurchase(CdvPurchase, { store, success, failed, triggerOf }) {
  const shop = CdvPurchase.store, codes = CdvPurchase.ErrorCode || {};
  let last = null;
  const pending = () => store.getJson(PENDING) || [];
  const remember = id => { last = id; store.setJson(PENDING, [...pending().filter(x => x !== id), id]); };
  const forget = id => store.setJson(PENDING, pending().filter(x => x !== id));

  function priceOf(productId) {
    const product = shop.get && shop.get(productId), offer = product && product.getOffer && product.getOffer();
    const phase = offer && offer.pricingPhases && offer.pricingPhases[offer.pricingPhases.length - 1];
    return phase ? { price: phase.priceMicros / 1e6, currency: phase.currency } : {};
  }

  // offer.order() đi qua store.order, được chốt lúc store.initialize(): phải bọc trước đó (package gắn trước deviceready của game).
  const order = shop.order;
  shop.order = function (offer, ...rest) {
    if (offer && offer.productId) remember(offer.productId);
    return order.call(this, offer, ...rest);
  };

  shop.when().finished(transaction => {
    // Chỉ tính đơn đặt trên máy này: khôi phục gói đã mua không phải lượt mua mới.
    for (const { id } of transaction.products || []) {
      if (!pending().includes(id)) continue;
      forget(id);
      const seen = store.getJson(SEEN) || [], key = transaction.transactionId || `${id}@${Date.now()}`;
      if (seen.includes(key)) continue;
      store.setJson(SEEN, [...seen, key].slice(-SEEN_MAX));
      success({ productId: id, ...priceOf(id), trigger: triggerOf(id) });
    }
  });

  shop.error(error => {
    const id = (error && error.productId) || last;
    if (!id || !pending().includes(id)) return;   // lỗi tải danh sách gói, không phải lỗi mua
    forget(id);
    const cancelled = error.code === codes.PAYMENT_CANCELLED;
    const reason = cancelled ? CANCELLED : codes[error.code] || error.message;
    failed({ productId: id, ...priceOf(id), trigger: triggerOf(id), reason, errorCode: codeOf(error) });
  });
}
