using UnityEngine;

namespace Ezg.Tracking
{
    /// <summary>Chỗ nhớ nhỏ của bộ event CORE (play_index, lượt chơi dở, tiến trình cao nhất). Mặc định PlayerPrefs.</summary>
    public interface ITrackingStore
    {
        string GetString(string key);
        void SetString(string key, string value);
        int GetInt(string key);
        void SetInt(string key, int value);
        void Delete(string key);

        /// <summary>Ghi xuống đĩa. Chỉ gọi lúc bắt đầu / kết thúc lượt chơi và khi app vào nền.</summary>
        void Flush();
    }

    /// <summary><see cref="ITrackingStore"/> trên PlayerPrefs.</summary>
    public sealed class PlayerPrefsTrackingStore : ITrackingStore
    {
        private const string PREFIX = "ezg.trk.";

        public string GetString(string key) => PlayerPrefs.GetString(PREFIX + key, string.Empty);
        public void SetString(string key, string value) => PlayerPrefs.SetString(PREFIX + key, value);
        public int GetInt(string key) => PlayerPrefs.GetInt(PREFIX + key, 0);
        public void SetInt(string key, int value) => PlayerPrefs.SetInt(PREFIX + key, value);
        public void Delete(string key) => PlayerPrefs.DeleteKey(PREFIX + key);
        public void Flush() => PlayerPrefs.Save();
    }
}
