using System;
using System.Collections.Generic;
using UnityEngine;

namespace Ezg.Tracking
{
    // Event `progression`: start / end của MỌI lượt chơi (level, stage, map, day, dungeon, arena, event mode…).
    public static partial class CoreTracking
    {
        #region Fields

        /// <summary>App nằm nền quá mốc này là hết session: lượt chơi dở tính là quit (tab Rule của sheet).</summary>
        public const long QUIT_AFTER_BACKGROUND_SECONDS = 30 * 60;

        private const string KEY_PLAY_INDEX = "play_index.";
        private const string KEY_PENDING_RUN = "pending_run";
        private const string KEY_CURRENT_PROGRESSION = "current_progression";

        [Serializable]
        private sealed class Run
        {
            public string category;
            public string progression1;
            public string progression2;
            public long progression3 = TrackingService.NULL_NUMBER;
            public long playIndex;

            /// <summary>Số giây đã chơi, KHÔNG tính lúc app nằm nền.</summary>
            public double elapsed;

            /// <summary>Unix giây lúc app vào nền; 0 = đang chơi.</summary>
            public long pausedAt;

            [NonSerialized] public double SegmentStart;

            public string PlayIndexKey => $"{KEY_PLAY_INDEX}{category}|{progression1}|{progression2}";
        }

        private static readonly HashSet<string> _reservedProgressionParams = new HashSet<string>
        {
            "category", "progression1", "progression2", "progression3", "play_index", "status", "duration"
        };

        private static Run _run;

        // Lượt đã gửi quit vì nằm nền quá lâu, nhưng game vẫn có thể cho chơi tiếp.
        private static Run _expiredRun;

        private static string _currentProgression;

        /// <summary>Đang có lượt chơi mở (đã start, chưa end).</summary>
        public static bool IsProgressionRunning => _run != null;

        /// <summary>
        /// Tiến trình cao nhất của chế độ chính — giá trị của user property <c>current_progression</c>. Package tự cập nhật
        /// khi có <see cref="ProgressionStart"/> với category <c>main_gameplay</c>; chơi lại màn cũ không làm tụt. Rỗng khi
        /// người chơi chưa vào màn nào.
        /// </summary>
        public static string CurrentProgression
        {
            get => _currentProgression ??= Store.GetString(KEY_CURRENT_PROGRESSION);
            private set
            {
                _currentProgression = value;
                Store.SetString(KEY_CURRENT_PROGRESSION, value);
            }
        }

        private static void ResetProgression()
        {
            _run = null;
            _expiredRun = null;
            _currentProgression = null;
        }

        #endregion

        #region Public Methods

        /// <summary>
        /// Người chơi vào một lượt chơi. Gọi mỗi lần vào màn, kể cả chơi lại (play_index tự tăng). Lượt trước chưa end thì
        /// được đóng bằng <c>quit</c>.
        /// </summary>
        /// <param name="progression1">Cấp tiến trình ĐÚNG như hiển thị trong game: <c>1-12</c>, <c>7</c>.</param>
        /// <param name="category">Chế độ chơi. Tiến trình chính = <c>main_gameplay</c>; live event = <c>event_&lt;id&gt;</c>.</param>
        /// <param name="progression2">Độ khó / loại level. Game chỉ có 1 chế độ thì bỏ trống.</param>
        /// <param name="progression3">Cấp phụ, nếu có.</param>
        public static void ProgressionStart(string progression1, string category = CoreEventValues.CATEGORY_MAIN,
            string progression2 = null, long progression3 = TrackingService.NULL_NUMBER)
        {
            if (string.IsNullOrEmpty(progression1))
            {
                WarnDev("ProgressionStart: thiếu progression1, bỏ qua.");
                return;
            }

            if (_run != null) CloseRun(ProgressionResult.Quit, null);
            else CloseInterruptedRun();
            _expiredRun = null;

            OpenRun(category, progression1, progression2, progression3);
        }

        /// <summary>
        /// Lượt chơi đang mở kết thúc. <c>duration</c> do package tính, không tính lúc app nằm nền.
        /// </summary>
        /// <param name="result">Win / Lose (game có thua), Complete (game không có thua), Quit (bấm thoát về màn chính).</param>
        /// <param name="customParams">Param riêng của game đã khai trong docs tracking: <c>max_wave</c>, <c>revive_count</c>…</param>
        public static void ProgressionEnd(ProgressionResult result, IDictionary<string, object> customParams = null)
        {
            if (_run == null)
            {
                if (_expiredRun == null)
                {
                    WarnDev($"ProgressionEnd({result}) nhưng chưa có ProgressionStart, bỏ qua.");
                    return;
                }

                // Nằm nền quá 30 phút (đã gửi quit) rồi quay lại chơi nốt: mở lượt mới cho phần chơi nốt, để event kết
                // thúc nào cũng có event start của nó.
                ReopenExpiredRun();
            }

            CloseRun(result, customParams);
        }

        /// <summary>
        /// Game vừa khôi phục màn dở của lần mở app trước (chỉ khi <see cref="Initialize"/> nhận
        /// <c>resumesRunAfterRestart: true</c>). Vắng dưới 30 phút: chơi tiếp lượt cũ, không gửi gì. Quá 30 phút: lượt cũ đã
        /// tính quit, mở lượt mới.
        /// </summary>
        /// <returns>true khi có lượt dở để chơi tiếp.</returns>
        public static bool ProgressionResume()
        {
            if (_run != null) return true;

            if (_expiredRun != null)
            {
                ReopenExpiredRun();
                return true;
            }

            var pending = LoadPendingRun();
            if (pending == null) return false;

            _run = pending;
            _run.pausedAt = 0;
            _run.SegmentStart = Clock();
            SavePendingRun();
            return true;
        }

        #endregion

        #region Lifecycle

        private static void RestoreInterruptedRun(bool resumesRunAfterRestart)
        {
            // Đã có lượt mới mở trước Initialize: ProgressionStart đã xử lý lượt dở cũ.
            if (_run != null) return;

            var pending = LoadPendingRun();
            if (pending == null) return;

            if (!resumesRunAfterRestart)
            {
                CloseInterruptedRun();
                return;
            }

            if (pending.pausedAt <= 0 || UtcNowSeconds() - pending.pausedAt < QUIT_AFTER_BACKGROUND_SECONDS) return;

            CloseInterruptedRun();
            _expiredRun = pending;
        }

        private static void PauseRun()
        {
            if (_run == null || _run.pausedAt > 0) return;

            _run.elapsed += Math.Max(0, Clock() - _run.SegmentStart);
            _run.pausedAt = UtcNowSeconds();
            SavePendingRun();
        }

        private static void ResumeRun()
        {
            if (_run == null || _run.pausedAt <= 0) return;

            var away = UtcNowSeconds() - _run.pausedAt;
            if (away >= QUIT_AFTER_BACKGROUND_SECONDS)
            {
                var expired = _run;
                CloseRun(ProgressionResult.Quit, null);
                _expiredRun = expired;
                _expiredRun.SegmentStart = Clock();
                return;
            }

            _run.pausedAt = 0;
            _run.SegmentStart = Clock();
        }

        #endregion

        #region Private Methods

        private static void OpenRun(string category, string progression1, string progression2, long progression3)
        {
            // Tài nguyên tiêu / nhận trước lượt chơi phải tới trước event start.
            FlushMergedResources();

            _run = new Run
            {
                category = string.IsNullOrEmpty(category) ? CoreEventValues.CATEGORY_MAIN : category,
                progression1 = progression1,
                progression2 = progression2 ?? string.Empty,
                progression3 = progression3,
                SegmentStart = Clock()
            };
            _run.playIndex = Store.GetInt(_run.PlayIndexKey) + 1;
            Store.SetInt(_run.PlayIndexKey, (int)_run.playIndex);

            if (_run.category == CoreEventValues.CATEGORY_MAIN && CompareProgression(progression1, CurrentProgression) > 0)
                CurrentProgression = progression1;

            SavePendingRun();
            Store.Flush();
            Send(CoreEventNames.PROGRESSION, BuildProgressionParams(_run, "start"));
        }

        private static void ReopenExpiredRun()
        {
            var expired = _expiredRun;
            _expiredRun = null;
            var segmentStart = expired.SegmentStart;
            OpenRun(expired.category, expired.progression1, expired.progression2, expired.progression3);
            // Tính cả đoạn đã chơi từ lúc quay lại app tới giờ (0 khi lượt dở nạp từ lần mở app trước).
            if (segmentStart > 0) _run.SegmentStart = segmentStart;
        }

        private static void CloseRun(ProgressionResult result, IDictionary<string, object> customParams)
        {
            var run = _run;
            _run = null;
            if (run.pausedAt <= 0) run.elapsed += Math.Max(0, Clock() - run.SegmentStart);
            SendRunEnd(run, result, customParams);
        }

        /// <summary>Gửi quit cho lượt dở của lần mở app trước, nếu có.</summary>
        private static void CloseInterruptedRun()
        {
            var pending = LoadPendingRun();
            if (pending != null) SendRunEnd(pending, ProgressionResult.Quit, null);
        }

        private static void SendRunEnd(Run run, ProgressionResult result, IDictionary<string, object> customParams)
        {
            Store.Delete(KEY_PENDING_RUN);
            Store.Flush();

            FlushMergedResources();
            var parameters = BuildProgressionParams(run, StatusOf(result));
            parameters["duration"] = (long)Math.Round(run.elapsed);
            if (customParams != null)
                foreach (var pair in customParams)
                {
                    if (_reservedProgressionParams.Contains(pair.Key))
                        WarnDev($"progression: param '{pair.Key}' do package quản lý, bỏ giá trị của game.");
                    else
                        parameters[pair.Key] = pair.Value;
                }

            Send(CoreEventNames.PROGRESSION, parameters);
        }

        private static Dictionary<string, object> BuildProgressionParams(Run run, string status)
        {
            var parameters = new Dictionary<string, object>();
            AddText(parameters, "category", run.category);
            AddText(parameters, "progression1", run.progression1);
            AddText(parameters, "progression2", run.progression2);
            if (run.progression3 != TrackingService.NULL_NUMBER) parameters["progression3"] = run.progression3;
            parameters["play_index"] = run.playIndex;
            parameters["status"] = status;
            return parameters;
        }

        private static string StatusOf(ProgressionResult result)
        {
            switch (result)
            {
                case ProgressionResult.Win: return "win";
                case ProgressionResult.Lose: return "lose";
                case ProgressionResult.Complete: return "complete";
                default: return "quit";
            }
        }

        private static void SavePendingRun() => Store.SetString(KEY_PENDING_RUN, JsonUtility.ToJson(_run));

        private static Run LoadPendingRun()
        {
            var json = Store.GetString(KEY_PENDING_RUN);
            if (string.IsNullOrEmpty(json)) return null;

            try
            {
                var run = JsonUtility.FromJson<Run>(json);
                return string.IsNullOrEmpty(run?.progression1) ? null : run;
            }
            catch (Exception)
            {
                Store.Delete(KEY_PENDING_RUN);
                return null;
            }
        }

        /// <summary>
        /// So hai cấp tiến trình theo các cụm số bên trong ("1-12" &gt; "1-2", "10" &gt; "9"). Bên nào không có số thì coi
        /// bên mới (<paramref name="next"/>) lớn hơn: tên màn dạng chữ không so được, lấy màn vừa vào.
        /// </summary>
        internal static int CompareProgression(string next, string current)
        {
            if (string.IsNullOrEmpty(current)) return 1;
            if (next == current) return 0;

            var a = ExtractNumbers(next);
            var b = ExtractNumbers(current);
            if (a.Count == 0 || b.Count == 0) return 1;

            for (var i = 0; i < Math.Min(a.Count, b.Count); i++)
                if (a[i] != b[i])
                    return a[i].CompareTo(b[i]);
            return a.Count.CompareTo(b.Count);
        }

        private static List<long> ExtractNumbers(string text)
        {
            var numbers = new List<long>();
            var value = -1L;
            foreach (var c in text)
                if (c >= '0' && c <= '9')
                {
                    value = Math.Max(0, value) * 10 + (c - '0');
                }
                else if (value >= 0)
                {
                    numbers.Add(value);
                    value = -1;
                }

            if (value >= 0) numbers.Add(value);
            return numbers;
        }

        #endregion
    }
}
