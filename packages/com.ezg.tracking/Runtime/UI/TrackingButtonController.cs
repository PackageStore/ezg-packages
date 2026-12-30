using System.Collections.Generic;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;

namespace Ezg.Tracking.UI
{
    /// <summary>
    /// Drop-in component: sends a Firebase event when the attached <see cref="Button"/> is clicked. Reusable in
    /// any project — set the event name in the Inspector; no game-specific types are required. The clicked
    /// GameObject's name is forwarded as <c>source</c> / <c>sourceId</c>.
    /// <para>
    /// Projects that run the global <see cref="ButtonClickTracker"/> do not need this component for
    /// <c>button_click</c>; it stays silent for that event name so nothing is sent twice.
    /// </para>
    /// </summary>
    public class TrackingButtonController : MonoBehaviour
    {
        #region Fields

        [SerializeField]
        private string _eventName = "button_click";

        #endregion

        #region Initialize

        private void Start()
        {
            GetComponent<Button>()?.onClick.AddListener(OnTracking);
        }

        #endregion

        #region Event Handlers

        private void OnTracking()
        {
            // Tracker toàn cục đã bắn button_click cho mọi nút: component trên prefab cũ không gửi trùng.
            if (ButtonClickTracker.IsActive && _eventName == CoreEventNames.BUTTON_CLICK) return;

            TrackingService.SendFirebase(_eventName, new Dictionary<string, object>
            {
                ["source"] = gameObject.name,
                ["sourceId"] = gameObject.name,
            }).Forget();
        }

        #endregion
    }
}
