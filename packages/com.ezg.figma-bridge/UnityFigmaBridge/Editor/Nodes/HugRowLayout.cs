using System.Collections.Generic;
using System.Linq;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityFigmaBridge.Editor.FigmaApi;
using UnityFigmaBridge.Editor.Settings;
using UnityFigmaBridge.Runtime.UI;

namespace UnityFigmaBridge.Editor.Nodes
{
    /// <summary>
    ///     Rows that hug their width, laid out again at runtime when the project imports without Unity
    ///     layout groups (<c>EnableAutoLayout</c> off, <c>RelayoutHugRows</c> on). Without them a row such as
    ///     "120 -> 148 +28" kept the sample's positions, so "1333" ran into the arrow after it.
    ///     <para>
    ///         A row is an auto-layout frame laid out horizontally that hugs its width, draws nothing (no
    ///         fill, stroke or effect: a plate keeps its design size, as for <see cref="HugTextGrowth"/>),
    ///         does not wrap or space its children apart, and has two or more children in the layout, at
    ///         least one of which can change length: a one-line auto-width text, a row, or a frame hugging
    ///         one of them. The row gets <see cref="FigmaHugRow"/> (items, design lengths, spacing, padding and
    ///         the edge it keeps, the side <see cref="HugTextGrowth.Walk"/> finds for it) and each text that grows in it
    ///         <see cref="FigmaHugText"/> with its sample. The texts are aligned left in their box (the row
    ///         places them), and in <c>FixedRectAutoSize</c> they neither shrink nor end in an ellipsis: Figma
    ///         never shrinks a hugging text, the row makes room.
    ///     </para>
    /// </summary>
    public static class HugRowLayout
    {
        private static bool s_Active;
        private static readonly Dictionary<Node, bool> s_Manages = new();
        private static readonly Dictionary<Node, bool> s_Feeds = new();

        /// <summary>True when rows are laid out at runtime in this import.</summary>
        public static bool Active => s_Active;

        /// <summary>Starts an import: reads the settings and forgets the rows of the last document.</summary>
        public static void Begin(UnityFigmaBridgeSettings settings)
        {
            s_Active = settings != null && !settings.EnableAutoLayout && settings.RelayoutHugRows;
            s_Manages.Clear();
            s_Feeds.Clear();
        }

        /// <summary>Ends an import: the tables hold nodes of the document, which must not outlive it.</summary>
        public static void End()
        {
            s_Active = false;
            s_Manages.Clear();
            s_Feeds.Clear();
        }

        /// <summary>True when <paramref name="node"/> is a row laid out at runtime.</summary>
        public static bool Manages(Node node)
        {
            if (!s_Active || node == null) return false;
            if (s_Manages.TryGetValue(node, out var manages)) return manages;
            s_Manages[node] = false; // a cycle cannot happen in a tree; this only guards the recursion
            manages = IsRowShape(node) && Placed(node).Any(Feeds);
            s_Manages[node] = manages;
            return manages;
        }

        private static bool IsRowShape(Node node)
        {
            if (node.layoutMode != Node.LayoutMode.HORIZONTAL || node.layoutSizingHorizontal != "HUG") return false;
            if (node.layoutWrap == "WRAP" || node.primaryAxisAlignItems == Node.PrimaryAxisAlignItems.SPACE_BETWEEN) return false;
            if (node.size == null || HugTextGrowth.DrawsSomething(node) || node.children == null) return false;
            // A "Use as mask" child moves its masked siblings under it, so the children are no longer the row's
            if (node.children.Any(c => c == null || c.isMask)) return false;
            var placed = Placed(node);
            return placed.Count >= 2 && placed.All(c => c.size != null && c.relativeTransform != null &&
                                                         Mathf.Abs(c.relativeTransform[0, 1]) < 1e-3f && c.relativeTransform[0, 0] > 0f);
        }

        /// <summary>Children laid out by the row, shown or hidden (a hidden one takes its place when shown).</summary>
        private static List<Node> Placed(Node node) =>
            node.children == null ? new List<Node>() : node.children.Where(c => c != null && c.layoutPositioning != "ABSOLUTE").ToList();

        /// <summary>A child whose length follows its content, the way <see cref="HugTextGrowth.Walk"/> walks up.</summary>
        private static bool Feeds(Node child)
        {
            if (s_Feeds.TryGetValue(child, out var feeds)) return feeds;
            s_Feeds[child] = false;
            if (child.type == NodeType.TEXT) feeds = HugTextGrowth.IsGrowingText(child);
            else if (HugTextGrowth.DrawsSomething(child)) feeds = false;
            else if (child.layoutMode == Node.LayoutMode.HORIZONTAL && child.layoutSizingHorizontal == "HUG")
                feeds = Manages(child) || Placed(child).Any(Feeds);
            else if (child.layoutMode == Node.LayoutMode.VERTICAL && child.layoutSizingHorizontal == "HUG")
            {
                var shown = child.children?.Where(c => c != null && c.visible && c.layoutPositioning != "ABSOLUTE").ToList();
                feeds = shown != null && shown.Count == 1 && shown[0].layoutAlign != Node.LayoutAlign.STRETCH && Feeds(shown[0]);
            }
            s_Feeds[child] = feeds;
            return feeds;
        }

        /// <summary>Adds, updates or switches off the row layout of a frame (component, instance or plain frame).</summary>
        public static void ApplyRow(GameObject nodeGameObject, Node node, FigmaImportProcessData data)
        {
            var row = nodeGameObject.GetComponent<FigmaHugRow>();
            if (!Manages(node))
            {
                Remove(row);
                return;
            }
            if (row == null) row = nodeGameObject.AddComponent<FigmaHugRow>();
            row.enabled = true;

            var count = node.children.Length;
            var items = new List<int>();
            var lengths = new List<float>();
            for (var i = 0; i < count; i++)
            {
                var child = node.children[i];
                if (child.layoutPositioning == "ABSOLUTE") continue;
                // "First on top" builds the children in reverse sibling order
                items.Add(node.itemReverseZIndex ? count - 1 - i : i);
                lengths.Add(child.size.x);
            }
            row.items = items.ToArray();
            row.lengths = lengths.ToArray();
            row.childCount = count;
            row.spacing = node.itemSpacing;
            row.paddingLeft = node.paddingLeft;
            row.paddingRight = node.paddingRight;
            row.width = node.size.x;
            var side = HugTextGrowth.Walk(node, data.NodeParentLookup, out var outer);
            row.driven = outer != null;
            row.growFrom = side switch
            {
                TypeStyle.TextAlignHorizontal.CENTER => 0.5f,
                TypeStyle.TextAlignHorizontal.RIGHT => 1f,
                _ => 0f
            };
        }

        /// <summary>
        ///     Marks a text that grows in a row with its sample, and in <c>FixedRectAutoSize</c> lets it draw at its
        ///     design size past its box (the row moves what follows). Any other text loses an earlier mark.
        /// </summary>
        public static void ApplyText(GameObject nodeGameObject, TMP_Text text, Node node, FigmaImportProcessData data)
        {
            var mark = nodeGameObject.GetComponent<FigmaHugText>();
            if (HugTextGrowth.RowOf(node, data.NodeParentLookup) == null)
            {
                Remove(mark);
                return;
            }
            if (mark == null) mark = nodeGameObject.AddComponent<FigmaHugText>();
            mark.enabled = true;
            mark.sample = text.text;
            if (data.Settings != null && data.Settings.TextFitMode == TextFitMode.FixedRectAutoSize)
            {
                text.enableAutoSizing = false;
                text.fontSize = text.fontSizeMax > 0f ? text.fontSizeMax : text.fontSize;
                text.overflowMode = TextOverflowModes.Overflow;
            }
        }

        /// <summary>A component a prefab instance inherits cannot be removed there, only switched off.</summary>
        private static void Remove(Behaviour component)
        {
            if (component == null) return;
            if (PrefabUtility.IsPartOfPrefabInstance(component)) component.enabled = false;
            else Object.DestroyImmediate(component);
        }
    }
}
