using System.Collections.Generic;

namespace Ezg.Tracking
{
    // Event `resource_earn` / `resource_buy` / `resource_spend` + luật gộp của tab Rule.
    public static partial class CoreTracking
    {
        #region Fields

        /// <summary>Nhận / tiêu liền tay cùng item_name và cùng source, cách nhau dưới mốc này thì gộp thành 1 event.</summary>
        public const double RESOURCE_MERGE_SECONDS = 1.5;

        private sealed class ResourceBucket
        {
            public string EventName;
            public string ItemType;
            public string ItemName;
            public string SourceType;
            public string SourceId;
            public double Value;
            public double RemainValue;
            public double LastAt;
            public bool UntilSessionEnd;
        }

        private static readonly List<ResourceBucket> _buckets = new List<ResourceBucket>();

        private static void ResetResources() => _buckets.Clear();

        #endregion

        #region Public Methods

        /// <summary>Nhận tài nguyên từ nguồn miễn phí, quảng cáo hoặc quy đổi.</summary>
        /// <param name="itemName">Tên tài nguyên cố định, không localize: <c>gold</c>, <c>gem</c>, <c>pet_3</c>.</param>
        /// <param name="value">Số lượng nhận, luôn dương.</param>
        /// <param name="remainValue">Số dư SAU khi nhận.</param>
        /// <param name="sourceType">
        /// Tính năng nhận, theo từ điển ở tab Rule. Nhận nhờ video thật: <c>&lt;placement&gt;_ads</c>. Không dùng "other".
        /// </param>
        /// <param name="sourceId">Chi tiết con (gói, mã, event_id). Không có thì bỏ trống.</param>
        /// <param name="itemType"><c>currency</c> hoặc <c>item</c>.</param>
        /// <param name="untilSessionEnd">
        /// true cho tài nguyên TỰ TĂNG liên tục khi đang chơi (idle, hồi năng lượng): cộng dồn, gửi 1 lần khi app vào nền.
        /// </param>
        public static void ResourceEarn(string itemName, double value, double remainValue, string sourceType,
            string sourceId = null, string itemType = CoreEventValues.ITEM_CURRENCY, bool untilSessionEnd = false) =>
            AddResource(CoreEventNames.RESOURCE_EARN, itemName, value, remainValue, sourceType, sourceId, itemType,
                untilSessionEnd);

        /// <summary>Nhận tài nguyên qua IAP, kể cả quyền lợi của gói đã mua (Remove Ads: source_type = remove_ads).</summary>
        /// <inheritdoc cref="ResourceEarn"/>
        public static void ResourceBuy(string itemName, double value, double remainValue, string sourceType,
            string sourceId = null, string itemType = CoreEventValues.ITEM_CURRENCY) =>
            AddResource(CoreEventNames.RESOURCE_BUY, itemName, value, remainValue, sourceType, sourceId, itemType, false);

        /// <summary>Tiêu tài nguyên. <paramref name="value"/> vẫn là số dương; chiều tiêu do tên event quyết định.</summary>
        /// <inheritdoc cref="ResourceEarn"/>
        public static void ResourceSpend(string itemName, double value, double remainValue, string sourceType,
            string sourceId = null, string itemType = CoreEventValues.ITEM_CURRENCY) =>
            AddResource(CoreEventNames.RESOURCE_SPEND, itemName, value, remainValue, sourceType, sourceId, itemType, false);

        /// <summary>Gửi ngay mọi tài nguyên đang gộp. Package tự gọi khi app vào nền.</summary>
        public static void FlushResources() => FlushBuckets(double.PositiveInfinity, true);

        #endregion

        #region Private Methods

        private static void AddResource(string eventName, string itemName, double value, double remainValue,
            string sourceType, string sourceId, string itemType, bool untilSessionEnd)
        {
            itemName = TrackingText.ToSnake(itemName);
            sourceType = TrackingText.ToSnake(sourceType);
            sourceId = string.IsNullOrEmpty(sourceId) ? null : TrackingText.Truncate(sourceId.Trim());

            if (itemName.Length == 0)
            {
                WarnDev($"{eventName}: không có item_name, không log.");
                return;
            }

            if (value <= 0)
            {
                WarnDev($"{eventName} {itemName}: value phải dương (đang là {value}), không log.");
                return;
            }

            if (sourceType.Length == 0 || sourceType == "other")
                WarnDev($"{eventName} {itemName}: thiếu source_type (hoặc 'other') — truyền tính năng nhận / tiêu theo tab Rule.");

            foreach (var bucket in _buckets)
            {
                if (bucket.EventName != eventName || bucket.ItemName != itemName || bucket.ItemType != itemType ||
                    bucket.SourceType != sourceType || bucket.SourceId != sourceId ||
                    bucket.UntilSessionEnd != untilSessionEnd) continue;

                bucket.Value += value;
                bucket.RemainValue = remainValue;
                bucket.LastAt = Clock();
                return;
            }

            _buckets.Add(new ResourceBucket
            {
                EventName = eventName,
                ItemType = itemType,
                ItemName = itemName,
                SourceType = sourceType,
                SourceId = sourceId,
                Value = value,
                RemainValue = remainValue,
                LastAt = Clock(),
                UntilSessionEnd = untilSessionEnd
            });
            CoreTrackingRunner.Ensure();
        }

        private static void TickResources()
        {
            if (_buckets.Count > 0) FlushBuckets(Clock() - RESOURCE_MERGE_SECONDS, false);
        }

        /// <summary>Gửi các gói đang gộp theo cửa sổ 1,5 giây; tài nguyên cộng dồn theo session giữ nguyên.</summary>
        private static void FlushMergedResources() => FlushBuckets(double.PositiveInfinity, false);

        private static void FlushBuckets(double lastAtOrBefore, bool includeSession)
        {
            for (var i = 0; i < _buckets.Count; i++)
            {
                var bucket = _buckets[i];
                if (bucket.UntilSessionEnd ? !includeSession : bucket.LastAt > lastAtOrBefore) continue;

                _buckets.RemoveAt(i--);
                var parameters = new Dictionary<string, object>();
                AddText(parameters, "item_type", bucket.ItemType);
                AddText(parameters, "item_name", bucket.ItemName);
                AddText(parameters, "source_type", bucket.SourceType);
                AddText(parameters, "source_id", bucket.SourceId);
                parameters["value"] = bucket.Value;
                parameters["remain_value"] = bucket.RemainValue;
                Send(bucket.EventName, parameters);
            }
        }

        #endregion
    }
}
