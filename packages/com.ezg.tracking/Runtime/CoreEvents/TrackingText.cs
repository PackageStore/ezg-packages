using System.Text;

namespace Ezg.Tracking
{
    /// <summary>Chuẩn hoá chuỗi gửi lên analytics.</summary>
    public static class TrackingText
    {
        /// <summary>Firebase cắt / bỏ giá trị param dài hơn 100 ký tự.</summary>
        public const int PARAM_MAX_LENGTH = 100;

        private const string CLONE_SUFFIX = "(Clone)";

        /// <summary>
        /// Đổi về snake_case: <c>RemoveAdsPack</c> → <c>remove_ads_pack</c>, <c>Button (1)</c> → <c>button_1</c>,
        /// <c>gem_pack_1</c> giữ nguyên. Bỏ hậu tố "(Clone)"; ký tự ngoài a-z 0-9 thành dấu gạch dưới.
        /// </summary>
        /// <param name="text">Chuỗi gốc.</param>
        /// <returns>Chuỗi snake_case, rỗng khi không còn ký tự hợp lệ nào.</returns>
        public static string ToSnake(string text)
        {
            if (string.IsNullOrEmpty(text)) return string.Empty;

            text = text.Replace(CLONE_SUFFIX, string.Empty).Trim();
            var sb = new StringBuilder(text.Length + 8);
            for (var i = 0; i < text.Length; i++)
            {
                var c = text[i];
                if (IsUpper(c))
                {
                    // Ranh giới từ: "RemoveAds" và "IAPShop" (chữ hoa cuối của cụm viết tắt mở từ mới).
                    var afterLower = i > 0 && (IsLower(text[i - 1]) || IsDigit(text[i - 1]));
                    var endsAcronym = i > 0 && IsUpper(text[i - 1]) && i + 1 < text.Length && IsLower(text[i + 1]);
                    if (afterLower || endsAcronym) AppendSeparator(sb);
                    sb.Append((char)(c + ('a' - 'A')));
                }
                else if (IsLower(c) || IsDigit(c))
                {
                    sb.Append(c);
                }
                else
                {
                    AppendSeparator(sb);
                }
            }

            while (sb.Length > 0 && sb[sb.Length - 1] == '_') sb.Length--;
            return Truncate(sb.ToString());
        }

        /// <summary>Cắt về độ dài Firebase cho phép.</summary>
        public static string Truncate(string text) =>
            text != null && text.Length > PARAM_MAX_LENGTH ? text.Substring(0, PARAM_MAX_LENGTH) : text;

        private static void AppendSeparator(StringBuilder sb)
        {
            if (sb.Length > 0 && sb[sb.Length - 1] != '_') sb.Append('_');
        }

        private static bool IsUpper(char c) => c >= 'A' && c <= 'Z';
        private static bool IsLower(char c) => c >= 'a' && c <= 'z';
        private static bool IsDigit(char c) => c >= '0' && c <= '9';
    }
}
