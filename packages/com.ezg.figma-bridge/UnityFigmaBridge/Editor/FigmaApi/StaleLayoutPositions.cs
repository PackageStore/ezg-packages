using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace UnityFigmaBridge.Editor.FigmaApi
{
    /// <summary>
    ///     An auto-layout frame places its children itself, but the REST document can keep a position
    ///     the layout no longer gives: a text-template instance hugging its "Lv.1" (60 wide) kept the
    ///     text at x = 140, half of what the master's 341-wide sample shrank by, so the label was imported
    ///     right of its own frame while every instance in Figma shows it at the frame's left edge (575 such
    ///     one-text frames in one document). In a frame that hugs its primary axis the children are packed
    ///     from the start padding with the item spacing, so their positions follow from their sizes.
    ///     <para>
    ///         <see cref="Repair"/> runs before the document is read. For each auto-layout frame that hugs
    ///         its primary axis, does not wrap and whose children's sizes add up to its own size (so only
    ///         positions are stale, never sizes), a child more than 1 unit away from its packed position is
    ///         moved there, on the counter axis too (padding and counter alignment; a stretched child keeps
    ///         the start padding), with its subtree's absolute bounds. Frames whose sizes do not add up are
    ///         left alone. The count is logged and the frames are listed in <see cref="LastReport"/>.
    ///     </para>
    /// </summary>
    public static class StaleLayoutPositions
    {
        private const float Tolerance = 1f;
        private static readonly List<string> s_LastReport = new();

        /// <summary>Frames the last <see cref="Repair"/> re-placed children in, one line each.</summary>
        public static IReadOnlyList<string> LastReport => s_LastReport;

        /// <summary>Moves stale auto-layout children to their packed positions. Returns the number of frames changed.</summary>
        public static int Repair(FigmaFile file)
        {
            s_LastReport.Clear();
            if (file?.document == null) return 0;
            var repaired = 0;
            var stack = new Stack<Node>();
            stack.Push(file.document);
            while (stack.Count > 0)
            {
                var node = stack.Pop();
                if (node.children == null) continue;
                if (RepairFrame(node)) repaired++;
                foreach (var child in node.children)
                    if (child != null) stack.Push(child);
            }
            if (repaired > 0)
                Debug.Log($"[FigmaBridge] {repaired} auto-layout frame(s) had children away from where their layout puts them " +
                          "(a stale position in the document); they were placed as the layout packs them. StaleLayoutPositions.LastReport lists them.");
            return repaired;
        }

        private static bool RepairFrame(Node frame)
        {
            var horizontal = frame.layoutMode == Node.LayoutMode.HORIZONTAL;
            if (!horizontal && frame.layoutMode != Node.LayoutMode.VERTICAL) return false;
            if (frame.size == null || frame.layoutWrap == "WRAP") return false;
            var hugsPrimary = (horizontal ? frame.layoutSizingHorizontal : frame.layoutSizingVertical) == "HUG";
            if (!hugsPrimary) return false;

            var placed = frame.children.Where(c => c != null && c.visible && c.layoutPositioning != "ABSOLUTE").ToList();
            if (placed.Count == 0 || placed.Any(c => c.size == null || c.relativeTransform == null || Rotated(c))) return false;

            float start = horizontal ? frame.paddingLeft : frame.paddingTop;
            float end = horizontal ? frame.paddingRight : frame.paddingBottom;
            var length = horizontal ? frame.size.x : frame.size.y;
            var content = placed.Sum(c => horizontal ? c.size.x : c.size.y) + frame.itemSpacing * (placed.Count - 1);
            if (Mathf.Abs(start + content + end - length) > Tolerance) return false; // sizes disagree too: nothing to derive from

            var expected = new float[placed.Count];
            var position = start;
            var stale = false;
            for (var i = 0; i < placed.Count; i++)
            {
                expected[i] = position;
                if (Mathf.Abs(Primary(placed[i], horizontal) - position) > Tolerance) stale = true;
                position += (horizontal ? placed[i].size.x : placed[i].size.y) + frame.itemSpacing;
            }
            if (!stale) return false;

            var counterStart = horizontal ? frame.paddingTop : frame.paddingLeft;
            var counterSpace = (horizontal ? frame.size.y - frame.paddingTop - frame.paddingBottom : frame.size.x - frame.paddingLeft - frame.paddingRight);
            var moved = new List<string>();
            for (var i = 0; i < placed.Count; i++)
            {
                var child = placed[i];
                var childCounter = horizontal ? child.size.y : child.size.x;
                var counter = child.layoutAlign == Node.LayoutAlign.STRETCH
                    ? counterStart
                    : counterStart + (counterSpace - childCounter) * frame.counterAxisAlignItems switch
                    {
                        Node.CounterAxisAlignItems.CENTER => 0.5f,
                        Node.CounterAxisAlignItems.MAX => 1f,
                        _ => 0f
                    };
                if (frame.counterAxisAlignItems == Node.CounterAxisAlignItems.BASELINE) counter = Counter(child, horizontal); // baselines: keep
                var dx = (horizontal ? expected[i] : counter) - child.relativeTransform[0, 2];
                var dy = (horizontal ? counter : expected[i]) - child.relativeTransform[1, 2];
                if (Mathf.Abs(dx) <= 0.001f && Mathf.Abs(dy) <= 0.001f) continue;
                child.relativeTransform[0, 2] += dx;
                child.relativeTransform[1, 2] += dy;
                Shift(child, dx, dy);
                moved.Add($"'{child.name}' {dx:+0.#;-0.#;0},{dy:+0.#;-0.#;0}");
            }
            s_LastReport.Add($"{frame.id} '{frame.name}': " + string.Join(", ", moved));
            return true;
        }

        private static bool Rotated(Node node) =>
            Mathf.Abs(node.relativeTransform[0, 1]) > 1e-3f || Mathf.Abs(node.relativeTransform[1, 0]) > 1e-3f ||
            node.relativeTransform[0, 0] < 0f || node.relativeTransform[1, 1] < 0f;

        private static float Primary(Node child, bool horizontal) => horizontal ? child.relativeTransform[0, 2] : child.relativeTransform[1, 2];

        private static float Counter(Node child, bool horizontal) => horizontal ? child.relativeTransform[1, 2] : child.relativeTransform[0, 2];

        /// <summary>The absolute bounds of a moved node and everything in it move with it.</summary>
        private static void Shift(Node node, float dx, float dy)
        {
            if (node.absoluteBoundingBox != null)
            {
                node.absoluteBoundingBox.x += dx;
                node.absoluteBoundingBox.y += dy;
            }
            if (node.absoluteRenderBounds != null)
            {
                node.absoluteRenderBounds.x += dx;
                node.absoluteRenderBounds.y += dy;
            }
            if (node.children == null) return;
            foreach (var child in node.children)
                if (child != null) Shift(child, dx, dy);
        }
    }
}
