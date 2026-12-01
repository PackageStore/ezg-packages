using System.Collections.Generic;
using UnityEngine;

namespace UnityFigmaBridge.Runtime.UI
{
    /// <summary>
    ///     A Figma auto-layout row that hugs its width, laid out again when its content changes (when the
    ///     project imports without Unity layout groups). Figma packs the children from the left padding with
    ///     the item spacing and grows the row from the side its constraint or parent keeps; the import places
    ///     them at the sample's positions only, so a longer number ran into the arrow after it. When a text
    ///     of the row (<see cref="FigmaHugText"/>) changes or a child is shown or hidden, the row repacks its
    ///     children (each child's design length plus how much its texts and nested rows grew) and resizes
    ///     itself around the edge at <see cref="growFrom"/>. Nothing moves while the content is the sample's.
    ///     A row placed by an outer row (<see cref="driven"/>) is laid out by that row, first.
    /// </summary>
    [DisallowMultipleComponent]
    public class FigmaHugRow : MonoBehaviour
    {
        [Tooltip("Children of this transform in the Figma row, by sibling index, in the order Figma lays them out.")]
        public int[] items = new int[0];

        [Tooltip("Design length of each item (Figma size along the row).")]
        public float[] lengths = new float[0];

        [Tooltip("Number of children the row had at import; another count means the hierarchy was changed and the row is left alone.")]
        public int childCount;

        public float spacing;
        public float paddingLeft;
        public float paddingRight;

        [Tooltip("Design width of the row.")]
        public float width;

        [Tooltip("The edge the row keeps when it grows: 0 left, 0.5 centre, 1 right.")]
        [Range(0f, 1f)] public float growFrom;

        [Tooltip("Placed by an outer FigmaHugRow, which lays this one out first.")]
        public bool driven;

        private Transform[] m_Children;
        private List<FigmaHugText>[] m_Texts;
        private List<FigmaHugRow>[] m_Rows;
        private bool[] m_Active;
        private string[] m_Seen;
        private float m_Width = -1f;

        private RectTransform Rect => (RectTransform)transform;

        private void LateUpdate()
        {
            if (!driven) Relayout();
        }

        /// <summary>Lays the row out when its content differs from what it last laid out (the sample at first).</summary>
        public void Relayout(bool force = false)
        {
            if (!Valid()) return;
            var swapped = Collect();
            if (!force && !swapped && !Changed()) return;
            Layout();
        }

        /// <summary>How much wider the row is than its design width after the last layout.</summary>
        public float Growth() => m_Width < 0f ? 0f : m_Width - width;

        private bool Valid() =>
            items != null && lengths != null && items.Length == lengths.Length && items.Length > 0 && transform.childCount == childCount;

        private bool Changed()
        {
            var changed = false;
            for (var i = 0; i < items.Length; i++)
            {
                var active = transform.GetChild(items[i]).gameObject.activeSelf;
                if (active != m_Active[i]) changed = true;
                foreach (var row in m_Rows[i])
                    if (row.ChangedNested()) changed = true;
            }
            var k = 0;
            for (var i = 0; i < items.Length; i++)
                foreach (var text in m_Texts[i])
                {
                    var characters = text.Text != null ? text.Text.text : null;
                    if (!ReferenceEquals(characters, m_Seen[k]) && characters != m_Seen[k]) changed = true;
                    k++;
                }
            return changed;
        }

        private bool ChangedNested()
        {
            if (!Valid()) return false;
            return Collect() | Changed();
        }

        private void Layout()
        {
            var rect = Rect;
            float total = paddingLeft + paddingRight, placed = 0;
            var length = new float[items.Length];
            for (var i = 0; i < items.Length; i++)
            {
                var child = transform.GetChild(items[i]);
                m_Active[i] = child.gameObject.activeSelf;
                if (!m_Active[i]) continue;
                length[i] = lengths[i];
                foreach (var text in m_Texts[i]) length[i] += text.Growth();
                foreach (var row in m_Rows[i])
                {
                    row.Relayout(true);
                    length[i] += row.Growth();
                }
                length[i] = Mathf.Max(0f, length[i]);
                total += length[i] + (placed > 0 ? spacing : 0f);
                placed++;
            }

            // Resize around the edge the row keeps
            var scale = rect.localScale.x;
            var grow = total - rect.rect.width;
            if (Mathf.Abs(grow) > 0.001f)
            {
                var size = rect.sizeDelta;
                size.x += grow;
                rect.sizeDelta = size;
                var position = rect.localPosition;
                position.x -= (growFrom - rect.pivot.x) * grow * scale;
                rect.localPosition = position;
            }

            // Pack the children from the left padding
            var x = paddingLeft;
            for (var i = 0; i < items.Length; i++)
            {
                if (!m_Active[i]) continue;
                var child = (RectTransform)transform.GetChild(items[i]);
                var left = child.localPosition.x + child.rect.xMin * child.localScale.x - rect.rect.xMin;
                var position = child.localPosition;
                position.x += x - left;
                child.localPosition = position;
                x += length[i] + spacing;
            }

            m_Width = total;
            var k = 0;
            for (var i = 0; i < items.Length; i++)
                foreach (var text in m_Texts[i])
                    m_Seen[k++] = text.Text != null ? text.Text.text : null;
        }

        /// <summary>
        ///     The texts and nested rows of each item: the FigmaHugText / driven FigmaHugRow below the item
        ///     whose nearest row is this one. The seen state starts as the import's (samples, design visibility).
        ///     Collected again when game code replaced an item (a swapped component); returns true then.
        /// </summary>
        private bool Collect()
        {
            if (m_Texts != null && m_Texts.Length == items.Length && Current()) return false;
            var again = m_Texts != null;
            m_Children = new Transform[items.Length];
            m_Texts = new List<FigmaHugText>[items.Length];
            m_Rows = new List<FigmaHugRow>[items.Length];
            m_Active = new bool[items.Length];
            var seen = new List<string>();
            for (var i = 0; i < items.Length; i++)
            {
                var child = transform.GetChild(items[i]);
                m_Children[i] = child;
                m_Active[i] = child.gameObject.activeSelf;
                m_Texts[i] = new List<FigmaHugText>();
                m_Rows[i] = new List<FigmaHugRow>();
                foreach (var text in child.GetComponentsInChildren<FigmaHugText>(true))
                    if (NearestRow(text.transform) == this)
                    {
                        m_Texts[i].Add(text);
                        seen.Add(text.sample);
                    }
                foreach (var row in child.GetComponentsInChildren<FigmaHugRow>(true))
                    if (row != this && row.driven && NearestRow(row.transform.parent) == this)
                        m_Rows[i].Add(row);
            }
            m_Seen = seen.ToArray();
            return again;
        }

        /// <summary>Every item is still the child it was and none of its texts or rows was destroyed.</summary>
        private bool Current()
        {
            for (var i = 0; i < items.Length; i++)
            {
                if (transform.GetChild(items[i]) != m_Children[i]) return false;
                foreach (var text in m_Texts[i])
                    if (text == null) return false;
                foreach (var row in m_Rows[i])
                    if (row == null) return false;
            }
            return true;
        }

        private static FigmaHugRow NearestRow(Transform from)
        {
            for (var t = from; t != null; t = t.parent)
            {
                var row = t.GetComponent<FigmaHugRow>();
                if (row != null && row.enabled) return row;
            }
            return null;
        }
    }
}
