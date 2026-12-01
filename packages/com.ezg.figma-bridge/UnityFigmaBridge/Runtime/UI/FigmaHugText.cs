using TMPro;
using UnityEngine;

namespace UnityFigmaBridge.Runtime.UI
{
    /// <summary>
    ///     A one-line auto-width text inside a row that <see cref="FigmaHugRow"/> lays out. It holds the
    ///     design characters so the row can tell how much wider (or narrower) the current characters are
    ///     than the sample it was imported with, measured with the same font and size.
    /// </summary>
    [RequireComponent(typeof(TMP_Text))]
    public class FigmaHugText : MonoBehaviour
    {
        [Tooltip("The characters the text was imported with (Figma's sample).")]
        public string sample = string.Empty;

        private TMP_Text m_Text;
        private string m_MeasuredSample;
        private float m_SampleWidth;

        public TMP_Text Text => m_Text != null ? m_Text : m_Text = GetComponent<TMP_Text>();

        /// <summary>Current line width minus the sample's (0 when the characters are the sample's).</summary>
        public float Growth()
        {
            var text = Text;
            if (text == null || !isActiveAndEnabled) return 0f;
            var current = text.text ?? string.Empty;
            if (current == sample) return 0f;
            if (!ReferenceEquals(m_MeasuredSample, sample))
            {
                m_SampleWidth = Width(text, sample);
                m_MeasuredSample = sample;
            }
            return Width(text, current) - m_SampleWidth;
        }

        private static float Width(TMP_Text text, string characters)
        {
            if (string.IsNullOrEmpty(characters)) return 0f;
            var width = text.GetPreferredValues(characters, float.PositiveInfinity, float.PositiveInfinity).x;
            return float.IsNaN(width) || float.IsInfinity(width) ? 0f : width;
        }
    }
}
