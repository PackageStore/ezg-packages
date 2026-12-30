using UnityEngine;

namespace Ezg.Tracking
{
    /// <summary>Nhịp của <see cref="CoreTracking"/>: gửi tài nguyên đã gộp, và báo app vào nền / quay lại.</summary>
    [AddComponentMenu("")]
    internal sealed class CoreTrackingRunner : MonoBehaviour
    {
        private const string HOST_NAME = "[EZG CoreTracking]";

        private static CoreTrackingRunner _instance;
        private bool _paused;

        internal static void Ensure()
        {
            // Ngoài Play Mode (EditMode test) không có vòng lặp: test tự gọi Tick / OnAppPaused.
            if (_instance != null || !Application.isPlaying) return;

            var host = new GameObject(HOST_NAME) { hideFlags = HideFlags.HideInHierarchy };
            DontDestroyOnLoad(host);
            _instance = host.AddComponent<CoreTrackingRunner>();
        }

        private void Update() => CoreTracking.Tick();

        private void OnApplicationPause(bool paused)
        {
            // Unity gọi OnApplicationPause(false) một lần lúc object vừa tạo — không phải quay lại từ nền.
            if (paused == _paused) return;

            _paused = paused;
            if (paused) CoreTracking.OnAppPaused();
            else CoreTracking.OnAppResumed();
        }

        private void OnApplicationQuit() => CoreTracking.OnAppPaused();
    }
}
