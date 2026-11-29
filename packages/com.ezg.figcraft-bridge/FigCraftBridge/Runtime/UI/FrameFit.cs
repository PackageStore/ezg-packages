using UnityEngine;

namespace FigCraftBridge.Runtime.UI
{
    /// <summary>
    ///     Keeps a screen laid out for a design height (e.g. 1080 × 2400) when its parent is shorter (a notch phone's safe
    ///     area): scales the whole layer by min(1, parent height / design height) and sizes it (parent width / scale,
    ///     design height) in the middle of the parent, so blocks anchored to the top and to the bottom never overlap.
    ///     A parent at least as tall stretches it full size with no scale. The skin pass adds it to a screen's page layer.
    /// </summary>
    [DisallowMultipleComponent]
    [RequireComponent(typeof(RectTransform))]
    public sealed class FrameFit : MonoBehaviour
    {
        private const float MinShrink = 0.999f;
        private static readonly Vector2 Center = new Vector2(0.5f, 0.5f);

        [Tooltip("Height of the design frame the layer was laid out in.")]
        public float designHeight = 2400f;

        private RectTransform m_Rect;
        private RectTransform m_Parent;
        private Vector2 m_LastSize;
        private float m_LastDesignHeight;

        private void OnEnable()
        {
            m_Rect = (RectTransform)transform;
            Rebind();
        }

        private void OnTransformParentChanged() => Rebind();

        private void LateUpdate() => Fit();

        private void Rebind()
        {
            m_Parent = transform.parent as RectTransform;
            m_LastSize = -Vector2.one;
            Fit();
        }

        private void Fit()
        {
            if (m_Parent == null || m_Rect == null || designHeight <= 0f) return;

            var size = m_Parent.rect.size;
            if (size == m_LastSize && Mathf.Approximately(designHeight, m_LastDesignHeight) || size.y <= 0f) return;
            m_LastSize = size;
            m_LastDesignHeight = designHeight;

            var scale = size.y / designHeight;
            if (scale >= MinShrink)
            {
                m_Rect.anchorMin = Vector2.zero;
                m_Rect.anchorMax = Vector2.one;
                m_Rect.offsetMin = Vector2.zero;
                m_Rect.offsetMax = Vector2.zero;
                m_Rect.localScale = Vector3.one;
                return;
            }

            m_Rect.anchorMin = Center;
            m_Rect.anchorMax = Center;
            m_Rect.pivot = Center;
            m_Rect.anchoredPosition = Vector2.zero;
            m_Rect.sizeDelta = new Vector2(size.x / scale, designHeight);
            m_Rect.localScale = new Vector3(scale, scale, 1f);
        }
    }
}
