namespace Ezg.Feature.IAP
{
    /// <summary>
    /// Tuỳ chọn — class implement <see cref="IIapReporter"/> implement THÊM interface này để biết lượt mua NÀO thất bại và vì
    /// sao (tracking). <see cref="IPurchasing.OnPurchaseFailed"/> vẫn được gọi như cũ nhưng chỉ có chuỗi lý do, không có
    /// product id. Không implement → không đổi gì.
    /// </summary>
    public interface IIapFailureReporter
    {
        /// <summary>
        /// Một lượt mua thất bại, kể cả người chơi tự huỷ. Gọi ngay TRƯỚC <see cref="IPurchasing.OnPurchaseFailed"/>. Exception
        /// ném ra được module nuốt + log, không ảnh hưởng luồng mua.
        /// </summary>
        /// <param name="info">
        /// ProductId, Source, SourceId của lượt mua; LocalizedPrice + IsoCurrencyCode khi store đã trả giá. Không có receipt.
        /// </param>
        /// <param name="reason">Tên giá trị <c>PurchaseFailureReason</c> của Unity IAP: <c>UserCancelled</c>, <c>ProductUnavailable</c>…</param>
        /// <param name="details">Chi tiết thô store trả về, null khi lượt mua bị từ chối trước khi tới store.</param>
        void OnPurchaseFailed(IapPurchaseInfo info, string reason, string details);
    }
}
