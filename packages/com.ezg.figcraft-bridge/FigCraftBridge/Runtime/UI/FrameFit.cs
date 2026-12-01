using UnityEngine;

namespace FigCraftBridge.Runtime.UI
{
    /// <summary>
    ///     Keeps a screen laid out for a design height (e.g. 1080 × 2400) when its box is shorter (a notch phone's safe
    ///     area): scales the whole layer by min(1, box height / design height) and sizes it (box width / scale, design
    ///     height) in the middle of the box, so blocks anchored to the top and to the bottom never overlap. A box at least
    ///     as tall stretches it full size with no scale. The skin pass adds it to a screen's page layer.
    ///     The box is the parent, or, when a safe area component on this layer owns its anchors, the box those anchors
    ///     span: FrameFit then never writes the anchors, so the layer stays inside the safe area.
    /// </summary>
    [DisallowMultipleComponent]
    [RequireComponent(typeof(RectTransform))]
    public sealed class FrameFit : MonoBehaviour
    {
        private const float MinShrink = 0.999f;
        private const string AnchorOwnerName = "SafeArea";
        private static readonly Vector2 Center = new Vector2(0.5f, 0.5f);

        [Tooltip("Height of the design frame the layer was laid out in.")]
        public float designHeight = 2400f;

        private RectTransform m_Rect;
        private RectTransform m_Parent;
        private bool m_KeepAnchors;
        private Vector2 m_LastSize;
        private float m_LastDesignHeight;

        /// <summary>True when a component on <paramref name="go" /> sets its anchors to the safe area (a <c>SafeArea</c>).</summary>
        public static bool HasAnchorOwner(GameObject go)
        {
            foreach (var mb in go.GetComponents<MonoBehaviour>())
                if (mb != null && !(mb is FrameFit) && mb.GetType().Name == AnchorOwnerName) return true;
            return false;
        }

        private void OnEnable()
        {
            m_Rect = (RectTransform)transform;
            m_KeepAnchors = HasAnchorOwner(gameObject);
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
            if (m_KeepAnchors) size = Vector2.Scale(size, m_Rect.anchorMax - m_Rect.anchorMin);
            if (size == m_LastSize && Mathf.Approximately(designHeight, m_LastDesignHeight) || size.y <= 0f) return;
            m_LastSize = size;
            m_LastDesignHeight = designHeight;

            var scale = size.y / designHeight;
            if (scale >= MinShrink)
            {
                if (!m_KeepAnchors)
                {
                    m_Rect.anchorMin = Vector2.zero;
                    m_Rect.anchorMax = Vector2.one;
                }
                m_Rect.offsetMin = Vector2.zero;
                m_Rect.offsetMax = Vector2.zero;
                m_Rect.localScale = Vector3.one;
                return;
            }

            var fitted = new Vector2(size.x / scale, designHeight);
            m_Rect.pivot = Center;
            if (m_KeepAnchors)
            {
                // Stretch anchors: sizeDelta is the size past the anchor box, the pivot sits on the box centre
                m_Rect.sizeDelta = fitted - size;
            }
            else
            {
                m_Rect.anchorMin = Center;
                m_Rect.anchorMax = Center;
                m_Rect.sizeDelta = fitted;
            }
            m_Rect.anchoredPosition = Vector2.zero;
            m_Rect.localScale = new Vector3(scale, scale, 1f);
        }
    }
}
