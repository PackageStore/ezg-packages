// ad_impression từ các plugin quảng cáo có sẵn. Plugin nào có trong app thì tự gắn.
const ADMOB_EVENTS = {
  interstitialAdImpression: 'interstitial',
  appOpenAdImpression: 'interstitial',              // sheet không tách app open
  onRewardedVideoAdImpression: 'video_rewarded',
  onRewardedInterstitialAdImpression: 'video_rewarded',
  bannerAdPaid: 'banner',
  nativeAdPaid: 'native',
};
// cordova-plugin-applovin-max bắn event ra window, kèm doanh thu. Banner / MREC chỉ có event lúc nạp xong (tự hiện ngay).
const MAX_EVENTS = {
  OnInterstitialDisplayedEvent: 'interstitial',
  OnRewardedAdDisplayedEvent: 'video_rewarded',
  OnBannerAdLoadedEvent: 'banner',
  OnMRecAdLoadedEvent: 'banner',
};

/** @param impression nhận { platform, network, format, unitId, value, currency, placement } */
export function attachAdMob(admob, impression) {
  for (const event in ADMOB_EVENTS) {
    // Plugin bản cũ không biết event này thì bỏ qua, các event khác vẫn gắn.
    try {
      const handle = admob.addListener(event, info => {
        if (!info) return;
        impression({ platform: 'Admob', network: info.networkName || 'AdMob', format: ADMOB_EVENTS[event], unitId: info.adUnitId,
          value: (info.valueMicros || 0) / 1e6, currency: info.currencyCode });
      });
      if (handle && handle.catch) handle.catch(() => {});
    } catch { /* bỏ qua */ }
  }
}

export function attachMax(target, impression) {
  for (const event in MAX_EVENTS) {
    target.addEventListener(event, e => {
      const info = e.networkName != null ? e : e.detail || e;   // cordova gắn field thẳng lên event
      impression({ platform: 'Max', network: info.networkName, format: MAX_EVENTS[event], unitId: info.adUnitId,
        value: info.revenue, currency: 'USD', placement: info.placement });
    });
  }
}
