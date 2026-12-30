namespace Ezg.Tracking
{
    /// <summary>
    /// Tên event, tên param và giá trị chuẩn của bộ event CORE — đúng từng chữ theo sheet
    /// "EZG | Event tracking template", tab "Event Custom". Sheet đổi thì sửa ở đây + <c>Schema/core-events.json</c>.
    /// </summary>
    public static class CoreEventNames
    {
        // ---- event ----
        public const string TUTORIAL = "tutorial";
        public const string PROGRESSION = "progression";
        public const string RESOURCE_EARN = "resource_earn";
        public const string RESOURCE_BUY = "resource_buy";
        public const string RESOURCE_SPEND = "resource_spend";
        public const string FEATURE_UNLOCK = "feature_unlock";
        public const string BUTTON_CLICK = "button_click";
        public const string AD_IMPRESSION = "ad_impression";
        public const string IAP_PURCHASE = "iap_purchase";
    }

    /// <summary>Giá trị chuẩn (bảng ở tab "Rule" của sheet).</summary>
    public static class CoreEventValues
    {
        public const string TUTORIAL_START = "tutorial_start";
        public const string TUTORIAL_END = "tutorial_end";

        public const string CATEGORY_MAIN = "main_gameplay";
        /// <summary>Lượt chơi trong live event: <c>event_&lt;event_id&gt;</c>.</summary>
        public const string CATEGORY_EVENT_PREFIX = "event_";

        public const string ITEM_CURRENCY = "currency";
        public const string ITEM_ITEM = "item";

        /// <summary>Hậu tố source_type của tài nguyên nhận từ video thật (vd <c>shop_ads</c>) — dashboard nhận diện IAA bằng nó.</summary>
        public const string SOURCE_ADS_SUFFIX = "_ads";

        public const string UNLOCK_FEATURE = "feature";
        public const string UNLOCK_MONETIZATION = "monetization";
        public const string UNLOCK_EVENT = "event";
        public const string UNLOCK_ZONE = "zone";
        public const string UNLOCK_STORE = "store";

        public const string AD_REWARDED = "video_rewarded";
        public const string AD_INTERSTITIAL = "interstitial";
        public const string AD_BANNER = "banner";
        public const string AD_NATIVE = "native";

        public const string IAP_TRIGGER_POPUP = "popup";
        public const string IAP_TRIGGER_CLICK = "click";

        /// <summary>Chuỗi "null" (không phải null): sheet yêu cầu gửi khi store không trả mã lỗi.</summary>
        public const string NULL_TEXT = "null";
    }

    /// <summary>Kết quả một lượt chơi (progression.status của event kết thúc).</summary>
    public enum ProgressionResult
    {
        /// <summary>Thắng — game CÓ thua.</summary>
        Win,

        /// <summary>Thua — game CÓ thua.</summary>
        Lose,

        /// <summary>Bỏ dở. Package tự gửi khi người chơi thoát app; game chỉ gọi khi bấm nút thoát về màn chính.</summary>
        Quit,

        /// <summary>Hoàn thành — game KHÔNG có thua. Không trộn với Win / Lose trong cùng category.</summary>
        Complete
    }
}
