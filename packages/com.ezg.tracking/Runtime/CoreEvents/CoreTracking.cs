using Cysharp.Threading.Tasks;
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using UnityEngine;

namespace Ezg.Tracking
{
    /// <summary>
    /// Bộ event CORE bắt buộc của mọi game EZG (sheet "EZG | Event tracking template", tab "Event Custom"): tên event,
    /// tên param và kiểu dữ liệu cố định, kèm các luật dùng chung (gộp tài nguyên 1,5 giây, play_index, duration, quit khi
    /// thoát app). Game chỉ gọi hàm, không tự ghép tên event / param.
    /// <list type="bullet">
    /// <item>Gọi được từ rất sớm: event tới trước khi Firebase sẵn sàng (hoặc trước <see cref="Initialize"/>) được xếp hàng.</item>
    /// <item>Không gọi thì không có gì chạy: project cũ nâng package không bị thêm event nào.</item>
    /// <item><see cref="TrackingService.IsTracking"/> = false → bộ event này ngừng gửi (vẫn ghi vào <see cref="Log"/>).</item>
    /// </list>
    /// </summary>
    public static partial class CoreTracking
    {
        #region Fields

        /// <summary>Số dòng tối đa giữ trong <see cref="Log"/>.</summary>
        public const int LOG_MAX = 200;

        /// <summary>Số event tối đa chờ Firebase. Đầy thì bỏ event mới: đoạn đầu của người chơi mới quý hơn.</summary>
        public const int QUEUE_MAX = 256;

        private struct QueuedEvent
        {
            public string Name;
            public Dictionary<string, object> Parameters;
        }

        /// <summary>"&lt;event&gt; k=v …" của các event gần nhất, để xem trong Editor, bảng cheat hoặc test.</summary>
        public static readonly List<string> Log = new List<string>();

        /// <summary>In mỗi event ra Console / logcat ("[trk] …"). Mặc định bật ở Editor và development build.</summary>
        public static bool Verbose;

        /// <summary><see cref="Initialize"/> đã chạy: game nạp xong save, user property đọc ra giá trị thật.</summary>
        public static bool IsInitialized { get; private set; }

        private static readonly List<QueuedEvent> _queue = new List<QueuedEvent>();

        // Điểm thay thế cho test: đích gửi, đồng hồ, chỗ nhớ.
        internal static Action<string, Dictionary<string, object>> Sender;
        internal static Func<bool> SinkReady;
        internal static Func<double> Clock;
        internal static Func<long> UtcNowSeconds;
        internal static ITrackingStore Store;

        internal static int QueuedCount => _queue.Count;

        #endregion

        #region Initialize

        static CoreTracking()
        {
            ResetState();
        }

        // Editor tắt domain reload: static của lượt Play trước không được sót lại.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        internal static void ResetState()
        {
            IsInitialized = false;
            Verbose = Debug.isDebugBuild;
            Log.Clear();
            _queue.Clear();
            Sender = (name, parameters) => TrackingService.SendFirebase(name, parameters).Forget();
            SinkReady = () => TrackingService.IsInitFirebase;
            Clock = () => Time.realtimeSinceStartupAsDouble;
            UtcNowSeconds = () => DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            Store = new PlayerPrefsTrackingStore();
            ResetProgression();
            ResetResources();
        }

        /// <summary>
        /// Bật bộ event CORE. Gọi MỘT lần mỗi lần mở app, sau khi save đã nạp và số ngày hoạt động đã cập nhật, để user
        /// property đi kèm event đúng ngay từ event đầu. Event gọi trước đó đang nằm trong hàng đợi, không mất.
        /// Gọi lại (về Splash trong cùng phiên) không làm gì.
        /// </summary>
        /// <param name="resumesRunAfterRestart">
        /// <c>false</c> (mặc định): game không cho chơi tiếp màn dở sau khi mở lại app → lượt chơi dở được gửi <c>quit</c> ngay.
        /// <c>true</c>: game tự khôi phục màn dở → package chờ game gọi <see cref="ProgressionResume"/>.
        /// </param>
        public static void Initialize(bool resumesRunAfterRestart = false)
        {
            if (IsInitialized) return;

            IsInitialized = true;
            CoreTrackingRunner.Ensure();
            RestoreInterruptedRun(resumesRunAfterRestart);
            FlushQueue();
        }

        #endregion

        #region Public Methods

        /// <summary>
        /// Gửi một event ngoài bộ CORE (M1, M2, custom đã được Data duyệt) qua cùng hàng đợi, log và công tắc
        /// <see cref="TrackingService.IsTracking"/>. Event CORE thì dùng hàm riêng của nó.
        /// </summary>
        /// <param name="eventName">Tên event đúng theo sheet.</param>
        /// <param name="parameters">Param theo sheet; số nguyên dùng long / int, tiền và số lượng dùng double.</param>
        public static void Send(string eventName, Dictionary<string, object> parameters)
        {
            if (string.IsNullOrEmpty(eventName)) return;

            parameters ??= new Dictionary<string, object>();
            Note(eventName, parameters);

            if (IsInitialized && SinkReady())
            {
                FlushQueue();
                Dispatch(eventName, parameters);
                return;
            }

            if (_queue.Count >= QUEUE_MAX) return;
            _queue.Add(new QueuedEvent { Name = eventName, Parameters = parameters });
        }

        #endregion

        #region Lifecycle (CoreTrackingRunner)

        internal static void Tick()
        {
            TickResources();
            if (_queue.Count > 0 && IsInitialized && SinkReady()) FlushQueue();
        }

        internal static void OnAppPaused()
        {
            FlushResources();
            PauseRun();
            Store.Flush();
        }

        internal static void OnAppResumed()
        {
            ResumeRun();
        }

        #endregion

        #region Private Methods

        private static void FlushQueue()
        {
            if (_queue.Count == 0 || !IsInitialized || !SinkReady()) return;

            // Sao ra trước khi gửi: đích gửi ném lỗi giữa chừng cũng không gửi lại các event đã đi.
            var pending = _queue.ToArray();
            _queue.Clear();
            foreach (var entry in pending) Dispatch(entry.Name, entry.Parameters);
        }

        private static void Dispatch(string eventName, Dictionary<string, object> parameters)
        {
            if (!TrackingService.IsTracking) return;

            try
            {
                Sender(eventName, parameters);
            }
            catch (Exception e)
            {
                // Tracking không bao giờ được chặn game.
                Debug.LogWarning($"[trk] {eventName} failed: {e}");
            }
        }

        private static void AddText(Dictionary<string, object> parameters, string name, string value)
        {
            if (!string.IsNullOrEmpty(value)) parameters[name] = TrackingText.Truncate(value);
        }

        private static void WarnDev(string message)
        {
            if (Debug.isDebugBuild) Debug.LogWarning("[trk] " + message);
        }

        private static void Note(string eventName, Dictionary<string, object> parameters)
        {
            var sb = new StringBuilder(eventName);
            foreach (var pair in parameters)
                sb.Append(' ').Append(pair.Key).Append('=')
                    .Append(Convert.ToString(pair.Value, CultureInfo.InvariantCulture));

            var line = sb.ToString();
            if (Log.Count >= LOG_MAX) Log.RemoveAt(0);
            Log.Add(line);
            if (Verbose) Debug.Log("[trk] " + line);
        }

        #endregion
    }
}
