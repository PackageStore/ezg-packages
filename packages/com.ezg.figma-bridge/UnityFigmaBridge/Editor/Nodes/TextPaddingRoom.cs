using System.Collections.Generic;
using UnityEngine;
using UnityFigmaBridge.Editor.FigmaApi;

namespace UnityFigmaBridge.Editor.Nodes
{
    /// <summary>
    ///     How far an auto-resized text may grow sideways before it passes the edge of the frame around it
    ///     (<see cref="Settings.UnityFigmaBridgeSettings.TextPaddingStaysInParent"/>). The frame is the nearest
    ///     ancestor wider than the text: a Label instance that hugs its text has no room of its own, the button
    ///     container around it has. A text that already reaches past that frame in Figma gets no padding.
    /// </summary>
    public static class TextPaddingRoom
    {
        private const float Tolerance = 0.5f;

        /// <returns>The widest growth that keeps the box inside the frame; <see cref="float.MaxValue"/> when nothing bounds it.</returns>
        public static float Horizontal(Node textNode, Node parentNode, IReadOnlyDictionary<Node, Node> parents,
            TypeStyle.TextAlignHorizontal growSide)
        {
            var box = textNode?.absoluteBoundingBox;
            if (box == null || IsRotated(textNode)) return float.MaxValue;

            var frame = parentNode;
            while (frame?.absoluteBoundingBox != null && frame.absoluteBoundingBox.width <= box.width + Tolerance)
                frame = parents != null && parents.TryGetValue(frame, out var up) ? up : null;
            var bounds = frame?.absoluteBoundingBox;
            if (bounds == null || frame.type is NodeType.CANVAS or NodeType.DOCUMENT || IsRotated(frame)) return float.MaxValue;

            var left = Mathf.Max(0f, box.x - bounds.x);
            var right = Mathf.Max(0f, bounds.x + bounds.width - (box.x + box.width));
            return growSide switch
            {
                TypeStyle.TextAlignHorizontal.CENTER => 2f * Mathf.Min(left, right),
                TypeStyle.TextAlignHorizontal.RIGHT => left,
                _ => right
            };
        }

        private static bool IsRotated(Node node) =>
            node.relativeTransform != null && Mathf.Abs(node.relativeTransform[1, 0]) > 1e-4f;
    }
}
