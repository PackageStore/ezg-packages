using System.Collections.Generic;

namespace Ezg.Tracking
{
    // Các event CORE một phát: tutorial, feature_unlock, button_click, ad_impression, iap_purchase.
    public static partial class CoreTracking
    {
        #region Tutorial

        /// <summary>Một step tutorial vừa hiện ra.</summary>
        /// <param name="name">Nhóm action: <c>first_battle</c>, <c>open_shop</c>.</param>
        /// <param name="index">Thứ tự của step trong chuỗi tutorial, đếm từ 1.</param>
        public static void TutorialStart(string name, int index) => Tutorial(CoreEventValues.TUTORIAL_START, name, index);

        /// <summary>Người chơi vừa hoàn thành step đó.</summary>
        /// <inheritdoc cref="TutorialStart"/>
        public static void TutorialEnd(string name, int index) => Tutorial(CoreEventValues.TUTORIAL_END, name, index);

        private static void Tutorial(string category, string name, int index)
        {
            if (index < 1) WarnDev($"tutorial {name}: tut_index đếm từ 1 (đang là {index}).");

            var parameters = new Dictionary<string, object>();
            AddText(parameters, "tut_category", category);
            AddText(parameters, "tut_name", TrackingText.ToSnake(name));
            parameters["tut_index"] = (long)index;
            Send(CoreEventNames.TUTORIAL, parameters);
        }

        #endregion

        #region Feature unlock

        /// <summary>Người chơi mở khoá một tính năng / gói bán / event LẦN ĐẦU (game tự bảo đảm chỉ gọi một lần).</summary>
        /// <param name="featureName">Tên cố định: <c>shop</c>, <c>daily_login</c>, <c>battle_pass</c>.</param>
        /// <param name="featureCategory"><c>feature</c>, <c>monetization</c>, <c>event</c>, <c>zone</c>, <c>store</c>.</param>
        public static void FeatureUnlock(string featureName, string featureCategory = CoreEventValues.UNLOCK_FEATURE)
        {
            var parameters = new Dictionary<string, object>();
            AddText(parameters, "feature_category", featureCategory);
            AddText(parameters, "feature_name", TrackingText.ToSnake(featureName));
            Send(CoreEventNames.FEATURE_UNLOCK, parameters);
        }

        #endregion

        #region Button

        /// <summary>Bấm một nút. Nút uGUI đã có <c>ButtonClickTracker</c> tự gọi; chỉ gọi tay cho thứ bấm được ngoài uGUI.</summary>
        /// <param name="screenName">Màn / popup chứa nút.</param>
        /// <param name="buttonName">Tên nút.</param>
        public static void ButtonClick(string screenName, string buttonName)
        {
            var parameters = new Dictionary<string, object>();
            AddText(parameters, "screen_name", TrackingText.ToSnake(screenName));
            AddText(parameters, "button_name", TrackingText.ToSnake(buttonName));
            Send(CoreEventNames.BUTTON_CLICK, parameters);
        }

        #endregion

        #region Ads

        /// <summary>Một quảng cáo được hiển thị (mọi format), gọi khi mediation báo revenue paid.</summary>
        /// <param name="adPlatform">Mediation, viết như sheet: <c>Max</c>, <c>Admob</c>, <c>IronSource</c>.</param>
        /// <param name="adNetwork">Mạng thật đã lấp chỗ, đúng như SDK trả về.</param>
        /// <param name="adFormat"><c>video_rewarded</c>, <c>interstitial</c>, <c>banner</c>, <c>native</c>.</param>
        /// <param name="adUnitId">Ad unit id.</param>
        /// <param name="value">Doanh thu USD; SDK trả số âm (không có số liệu) thì gửi 0.</param>
        /// <param name="placement">Chỗ hiện quảng cáo trong game.</param>
        /// <param name="currency">Đơn vị tiền.</param>
        public static void AdImpression(string adPlatform, string adNetwork, string adFormat, string adUnitId,
            double value, string placement, string currency = "USD")
        {
            var parameters = new Dictionary<string, object>();
            AddText(parameters, "ad_platform", adPlatform);
            AddText(parameters, "ad_network", adNetwork);
            AddText(parameters, "ad_format", adFormat);
            AddText(parameters, "ad_unit_id", adUnitId);
            AddText(parameters, "currency", string.IsNullOrEmpty(currency) ? "USD" : currency);
            parameters["value"] = value > 0 ? value : 0d;
            AddText(parameters, "placement", placement);
            Send(CoreEventNames.AD_IMPRESSION, parameters);
        }

        #endregion

        #region IAP

        private const string UNKNOWN_REASON = "Unknown";

        /// <summary>Mua IAP thành công. Gọi SAU khi đã cộng số lần mua, để <c>is_iap_user</c> / <c>iap_count</c> đi kèm đúng.</summary>
        /// <param name="productId">ID gói trên store.</param>
        /// <param name="price">Giá theo <paramref name="currency"/>.</param>
        /// <param name="currency">Mã tiền ISO 4217 ứng với giá.</param>
        /// <param name="triggerType"><c>popup</c> (mua từ popup) hoặc <c>click</c> (mua từ nút trong shop).</param>
        public static void IapPurchaseSuccess(string productId, double price, string currency,
            string triggerType = CoreEventValues.IAP_TRIGGER_CLICK) =>
            IapPurchase(productId, true, price, currency, triggerType, null, null);

        /// <summary>Mua IAP thất bại, kể cả người chơi tự huỷ.</summary>
        /// <param name="productId">ID gói trên store.</param>
        /// <param name="failReason">Lý do theo Unity IAP: <c>UserCancelled</c>, <c>ProductUnavailable</c>…</param>
        /// <param name="errorCode">Mã / chi tiết store trả về; không có thì để null (gửi chuỗi "null").</param>
        /// <param name="price">Giá, 0 khi chưa lấy được.</param>
        /// <param name="currency">Mã tiền ISO 4217 ứng với giá.</param>
        /// <param name="triggerType"><c>popup</c> hoặc <c>click</c>.</param>
        public static void IapPurchaseFailed(string productId, string failReason, string errorCode = null,
            double price = 0, string currency = null, string triggerType = CoreEventValues.IAP_TRIGGER_CLICK) =>
            IapPurchase(productId, false, price, currency, triggerType, failReason, errorCode);

        private static void IapPurchase(string productId, bool success, double price, string currency,
            string triggerType, string failReason, string errorCode)
        {
            FlushMergedResources();

            var parameters = new Dictionary<string, object>();
            AddText(parameters, "product_id", productId);
            AddText(parameters, "trigger_type",
                string.IsNullOrEmpty(triggerType) ? CoreEventValues.IAP_TRIGGER_CLICK : triggerType);
            parameters["purchase_status"] = success ? 1L : 0L;
            if (price > 0) parameters["price"] = price;
            AddText(parameters, "currency", currency);
            if (!success) AddText(parameters, "fail_reason", string.IsNullOrEmpty(failReason) ? UNKNOWN_REASON : failReason);
            AddText(parameters, "error_code", string.IsNullOrEmpty(errorCode) ? CoreEventValues.NULL_TEXT : errorCode);
            Send(CoreEventNames.IAP_PURCHASE, parameters);
        }

        #endregion
    }
}
