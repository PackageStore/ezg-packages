using System.Collections.Generic;
using FigCraftBridge.Editor.FigmaApi;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace FigCraftBridge.Editor.Source
{
    /// <summary>
    ///     Gives a layer of an instance the render bounds found for the component's layer it draws the render of.
    ///     Without them the instance sets the layout box over the size its component prefab holds.
    /// </summary>
    public static class RenderBoundsShare
    {
        static readonly HashSet<string> NoOverrides = new HashSet<string>();

        /// <summary>Sets the found bounds on a node and its REST source.</summary>
        public static void Set(string id, float[] outsets, Dictionary<string, Node> nodes, Dictionary<string, JObject> restNodes)
        {
            if (restNodes.TryGetValue(id, out var restNode)) RenderBoundsFit.Apply(restNode, outsets);
            if (!nodes.TryGetValue(id, out var node) || node.absoluteBoundingBox == null) return;
            var box = node.absoluteBoundingBox;
            node.absoluteRenderBounds = new Rectangle
            {
                x = box.x - outsets[0],
                y = box.y - outsets[1],
                width = box.width + outsets[0] + outsets[2],
                height = box.height + outsets[1] + outsets[3],
            };
        }

        /// <summary>Returns how many instance layers took their component's bounds.</summary>
        public static int Fill(Node root, Dictionary<string, Node> nodes, Dictionary<string, JObject> restNodes,
            Dictionary<string, float[]> outsets)
        {
            if (root == null || outsets.Count == 0) return 0;
            var axes = new Dictionary<string, Vector4>();
            CollectAxes(root, new Vector4(1f, 0f, 0f, 1f), axes);
            var filled = 0;
            foreach (var pair in nodes)
            {
                if (outsets.ContainsKey(pair.Key)) continue;
                var source = SourceOf(pair.Value, nodes, outsets, axes);
                if (source == null) continue;
                Set(pair.Key, outsets[source], nodes, restNodes);
                filled++;
            }
            return filled;
        }

        static string SourceOf(Node node, Dictionary<string, Node> nodes, Dictionary<string, float[]> outsets,
            Dictionary<string, Vector4> axes)
        {
            string source = null;
            foreach (var componentNode in FigmaDataUtils.ComponentSideNodes(node, nodes))
                if (outsets.ContainsKey(componentNode.id) && SameBox(node, componentNode) &&
                    SameAxes(axes, node.id, componentNode.id)) source = componentNode.id;
            return source != null && !FigmaDataUtils.NeedsOwnRender(node, NoOverrides, nodes) ? source : null;
        }

        static bool SameBox(Node a, Node b)
        {
            const float tolerance = 0.5f;
            return a.absoluteBoundingBox != null && b.absoluteBoundingBox != null &&
                   Mathf.Abs(a.absoluteBoundingBox.width - b.absoluteBoundingBox.width) <= tolerance &&
                   Mathf.Abs(a.absoluteBoundingBox.height - b.absoluteBoundingBox.height) <= tolerance;
        }

        /// <summary>The outsets lie along the page's axes, so a layer turned or mirrored on its page has others.</summary>
        static bool SameAxes(Dictionary<string, Vector4> axes, string a, string b) =>
            axes.TryGetValue(a, out var first) && axes.TryGetValue(b, out var second) && (first - second).sqrMagnitude < 1e-4f;

        static void CollectAxes(Node node, Vector4 parent, Dictionary<string, Vector4> axes)
        {
            var own = parent;
            if (node.relativeTransform is { } m)
                own = new Vector4(parent.x * m[0, 0] + parent.y * m[1, 0], parent.x * m[0, 1] + parent.y * m[1, 1],
                    parent.z * m[0, 0] + parent.w * m[1, 0], parent.z * m[0, 1] + parent.w * m[1, 1]);
            axes[node.id] = own;
            if (node.children == null) return;
            foreach (var child in node.children) CollectAxes(child, own, axes);
        }
    }
}
