using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
#if !ENABLE_LEGACY_INPUT_MANAGER && EZG_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace Ezg.Tracking.UI
{
    /// <summary>
    /// Bắn event CORE <c>button_click</c> cho MỌI thứ bấm được trên uGUI (object có <see cref="IPointerClickHandler"/>),
    /// không cần gắn component lên từng nút. Bật một lần bằng <see cref="Enable"/>.
    /// <para>Chỉ raycast lúc nhấn và lúc nhả, không tốn gì ở các khung hình khác.</para>
    /// </summary>
    // Chạy trước EventSystem: onClick của nút có thể đóng popup hoặc khoá touch ngay trong khung hình đó, raycast sau
    // sẽ không còn thấy nút.
    [DefaultExecutionOrder(-10000)]
    [AddComponentMenu("")]
    public sealed class ButtonClickTracker : MonoBehaviour
    {
        #region Fields

        private const string HOST_NAME = "[EZG ButtonClickTracker]";
        private const string UNKNOWN_SCREEN = "unknown";

        private static ButtonClickTracker _instance;
        private static Func<GameObject, string> _screenNameOf;

        private readonly List<RaycastResult> _hits = new List<RaycastResult>();
        private PointerEventData _pointer;
        private EventSystem _pointerOwner;
        private GameObject _pressed;
        private Vector2 _pressedAt;

        /// <summary>
        /// Tracker toàn cục đang chạy. <see cref="TrackingButtonController"/> dùng cờ này để không gửi trùng
        /// <c>button_click</c>.
        /// </summary>
        public static bool IsActive => _instance != null;

        #endregion

        #region Initialize

        /// <summary>Bật tracker. Gọi lại chỉ thay <paramref name="screenNameOf"/>.</summary>
        /// <param name="screenNameOf">
        /// Trả tên màn / popup chứa nút. Null hoặc trả rỗng → tên scene đang mở.
        /// </param>
        public static void Enable(Func<GameObject, string> screenNameOf = null)
        {
            _screenNameOf = screenNameOf;
            if (_instance != null || !Application.isPlaying) return;

            var host = new GameObject(HOST_NAME) { hideFlags = HideFlags.HideInHierarchy };
            DontDestroyOnLoad(host);
            _instance = host.AddComponent<ButtonClickTracker>();
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetState()
        {
            _instance = null;
            _screenNameOf = null;
        }

        private void Update()
        {
            if (WasPressed())
            {
                _pressedAt = PointerPosition();
                _pressed = ClickTargetAt(_pressedAt);
            }

            if (_pressed == null || !WasReleased()) return;

            var target = _pressed;
            _pressed = null;
            var releasedAt = PointerPosition();
            if (ClickTargetAt(releasedAt) == target && !IsDrag(target, releasedAt - _pressedAt)) Track(target);
        }

        #endregion

        #region Private Methods

        private GameObject ClickTargetAt(Vector2 position)
        {
            var eventSystem = EventSystem.current;
            if (eventSystem == null) return null;

            if (_pointer == null || _pointerOwner != eventSystem)
            {
                _pointer = new PointerEventData(eventSystem);
                _pointerOwner = eventSystem;
            }

            _pointer.position = position;
            _hits.Clear();
            eventSystem.RaycastAll(_pointer, _hits);
            return _hits.Count > 0
                ? ExecuteEvents.GetEventHandler<IPointerClickHandler>(_hits[0].gameObject)
                : null;
        }

        /// <summary>Kéo danh sách bắt đầu từ trên nút: uGUI huỷ click, nên ở đây cũng không tính.</summary>
        internal static bool IsDrag(GameObject target, Vector2 moved)
        {
            var eventSystem = EventSystem.current;
            if (eventSystem == null || moved.sqrMagnitude < eventSystem.pixelDragThreshold * eventSystem.pixelDragThreshold)
                return false;

            var dragHandler = ExecuteEvents.GetEventHandler<IDragHandler>(target);
            return dragHandler != null && dragHandler != target;
        }

        internal static void Track(GameObject target)
        {
            try
            {
                var selectable = target.GetComponent<Selectable>();
                if (selectable != null && !selectable.IsInteractable()) return;

                var screenName = _screenNameOf?.Invoke(target);
                if (string.IsNullOrEmpty(screenName)) screenName = SceneManager.GetActiveScene().name;
                if (string.IsNullOrEmpty(screenName)) screenName = UNKNOWN_SCREEN;
                CoreTracking.ButtonClick(screenName, target.name);
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[trk] button_click failed: {e}");
            }
        }

#if ENABLE_LEGACY_INPUT_MANAGER
        private static bool WasPressed() => Input.GetMouseButtonDown(0);
        private static bool WasReleased() => Input.GetMouseButtonUp(0);
        private static Vector2 PointerPosition() => Input.mousePosition;
#elif EZG_INPUT_SYSTEM
        private static bool WasPressed() => Pointer.current != null && Pointer.current.press.wasPressedThisFrame;
        private static bool WasReleased() => Pointer.current != null && Pointer.current.press.wasReleasedThisFrame;
        private static Vector2 PointerPosition() =>
            Pointer.current != null ? Pointer.current.position.ReadValue() : Vector2.zero;
#else
        private static bool WasPressed() => false;
        private static bool WasReleased() => false;
        private static Vector2 PointerPosition() => Vector2.zero;
#endif

        #endregion
    }
}
