using UnityEngine;

namespace FigCraftBridge.Tests
{
    /// <summary>Test stand-in for a game's safe area component: owns the anchors of its layer, as the real one does.</summary>
    public sealed class SafeArea : MonoBehaviour
    {
        public void Apply(Vector2 anchorMin, Vector2 anchorMax)
        {
            var rt = (RectTransform)transform;
            rt.anchorMin = anchorMin;
            rt.anchorMax = anchorMax;
        }
    }
}
