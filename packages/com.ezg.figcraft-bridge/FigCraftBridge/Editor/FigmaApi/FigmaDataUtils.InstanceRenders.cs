using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using FigCraftBridge.Editor.Nodes;

namespace FigCraftBridge.Editor.FigmaApi
{
    /// <summary>Which layers of an instance need a render of their own instead of their component's.</summary>
    public static partial class FigmaDataUtils
    {
        /// <summary>Instance override fields that change what a server render of the node looks like.</summary>
        private static readonly HashSet<string> s_RenderedOverrideFields = new HashSet<string>
        {
            "fills", "strokes", "strokeWeight", "strokeAlign", "strokeDashes", "individualStrokeWeights",
            "effects", "cornerRadius", "rectangleCornerRadii", "opacity", "blendMode", "visible", "arcData"
        };

        private static HashSet<string> RestyledNodeIds(Node instance, HashSet<string> inherited)
        {
            var ids = inherited != null ? new HashSet<string>(inherited) : new HashSet<string>();
            if (instance.overrides == null) return ids;
            foreach (var instanceOverride in instance.overrides)
            {
                if (instanceOverride?.overriddenFields == null || string.IsNullOrEmpty(instanceOverride.id)) continue;
                if (instanceOverride.overriddenFields.Any(s_RenderedOverrideFields.Contains)) ids.Add(instanceOverride.id);
            }
            return ids;
        }

        /// <summary>
        ///     Queue a render for each node inside an instance that its component draws as one server
        ///     render, when the instance restyles that node or anything under it, or stretches it in a
        ///     way the component's render cannot follow. The render is keyed by the instance-side id, so
        ///     the instance gets its own sprite instead of the component's.
        /// </summary>
        private static void AddRestyledSublayerRenders(Node node, HashSet<string> restyledIds,
            List<ServerRenderNodeData> substitutionNodeList, int recursiveNodeDepth, Dictionary<string, Node> nodeLookup)
        {
            if (GetNodeSubstitutionStatus(node, recursiveNodeDepth))
            {
                var needsOwnRender = NeedsOwnRender(node, restyledIds, nodeLookup);
                if (needsOwnRender && !substitutionNodeList.Exists(entry => entry.SourceNode.id == node.id))
                    substitutionNodeList.Add(new ServerRenderNodeData { RenderType = ServerRenderType.Substitution, SourceNode = node });
                return;
            }
            if (node.children == null) return;
            foreach (var childNode in node.children)
            {
                var childIds = childNode.type == NodeType.INSTANCE ? RestyledNodeIds(childNode, restyledIds) : restyledIds;
                AddRestyledSublayerRenders(childNode, childIds, substitutionNodeList, recursiveNodeDepth + 1, nodeLookup);
            }
        }

        /// <summary>
        ///     The slicer can only stretch a render that has a uniform band or a rectangle's corner geometry.
        ///     A vector shape, or an image or pattern fill, rendered at the component's size and drawn at
        ///     another size distorts, so an instance that resizes such a node needs a render at its own size.
        ///     So does a box whose children scale with it: FigCraft scales their geometry but keeps their stroke
        ///     widths, which neither a sliced nor a scaled render draws. So does a box that paints nothing itself
        ///     and pins its children to its edges: they move, and a scaled render squashes them. The node is a layer inside an instance
        ///     (compared with the component's layer) or an instance placed on its own (compared with its component).
        /// </summary>
        internal static bool IsStretchedUnsliceable(Node node, Dictionary<string, Node> nodeLookup)
        {
            if (node.size == null) return false;
            var separator = node.id.LastIndexOf(';');
            var componentId = separator >= 0 ? node.id.Substring(separator + 1)
                : node.type == NodeType.INSTANCE ? node.componentId : null;
            if (string.IsNullOrEmpty(componentId) || !nodeLookup.TryGetValue(componentId, out var componentNode) ||
                componentNode?.size == null) return false;
            const float tolerance = 0.5f;
            var stretchedX = Mathf.Abs(node.size.x - componentNode.size.x) > tolerance;
            var stretchedY = Mathf.Abs(node.size.y - componentNode.size.y) > tolerance;
            if (!stretchedX && !stretchedY) return false;

            var hasBitmapFill = node.fills != null && node.fills.Any(fill => fill != null && fill.visible &&
                (fill.type == Paint.PaintType.IMAGE || fill.type == Paint.PaintType.PATTERN || IsShaderPaint(fill)));
            var isRectangleLike = node.type is NodeType.RECTANGLE or NodeType.FRAME or NodeType.COMPONENT or NodeType.INSTANCE;
            return hasBitmapFill || !isRectangleLike || HasScalingChild(node, stretchedX, stretchedY) ||
                   IsBareBoxOfPinnedChildren(node, stretchedX, stretchedY);
        }

        private static bool HasScalingChild(Node node, bool stretchedX, bool stretchedY) =>
            node.children != null && node.children.Any(child => child?.constraints != null &&
                (stretchedX && child.constraints.horizontal == LayoutConstraint.HorizontalLayoutConstraint.SCALE ||
                 stretchedY && child.constraints.vertical == LayoutConstraint.VerticalLayoutConstraint.SCALE));

        private static bool IsBareBoxOfPinnedChildren(Node node, bool stretchedX, bool stretchedY)
        {
            var paints = (node.fills ?? System.Array.Empty<Paint>()).Concat(node.strokes ?? System.Array.Empty<Paint>());
            if (paints.Any(paint => paint != null && paint.visible) ||
                node.effects != null && node.effects.Any(effect => effect != null && effect.visible)) return false;
            return node.children != null && node.children.Any(child => child?.constraints != null && child.visible &&
                (stretchedX && child.constraints.horizontal != LayoutConstraint.HorizontalLayoutConstraint.LEFT_RIGHT ||
                 stretchedY && child.constraints.vertical != LayoutConstraint.VerticalLayoutConstraint.TOP_BOTTOM));
        }

        /// <summary>
        ///     Whether an instance sublayer drawn as one render needs a render of its own. The node is
        ///     compared with each component-side node it can show (<see cref="ComponentSideNodes"/>), so a
        ///     recolour through a variable mode (no override entry) is seen. A pair that both pass the
        ///     render-tint predicate leaves RGB out of the compare and drops the override rule:
        ///     Image.color covers the colour.
        /// </summary>
        internal static bool NeedsOwnRender(Node node, HashSet<string> restyledIds, Dictionary<string, Node> nodeLookup)
        {
            if (IsStretchedUnsliceable(node, nodeLookup)) return true;
            // A layer the instance adds in a slot has no component-side id: the component's renders never drew it.
            // An instance (the walk's root, or one placed in a slot) still draws with its own component's render.
            if (node.type != NodeType.INSTANCE && node.id.IndexOf(';') < 0) return true;
            var overridden = SubtreeContainsAny(node, restyledIds);
            var compared = false;
            foreach (var componentNode in ComponentSideNodes(node, nodeLookup))
            {
                compared = true;
                var bothTint = BothRootsTint(node, componentNode);
                if ((overridden && !bothTint) || NodesRenderDifferently(node, componentNode, bothTint, true)) return true;
            }
            return !compared && overridden;
        }

        /// <summary>
        ///     The component-side nodes whose render a node inside an instance can end up showing. For
        ///     <c>I&lt;a&gt;;&lt;b&gt;;&lt;c&gt;</c>: the innermost component's own node <c>&lt;c&gt;</c>, and the node
        ///     <c>I&lt;b&gt;;&lt;c&gt;</c> of the nearest component, whose prefab the instance is built from and which
        ///     can restyle its nested instance b itself (a variant setting another colour mode on its base, a
        ///     screen setting the default back on one card). A node that draws unlike either gets its own
        ///     render. An instance placed directly in a frame or a variant has a plain id: its component is
        ///     the node its componentId names, so a variant that sets a variable mode on a nested instance is
        ///     compared too instead of taking the shared render.
        /// </summary>
        internal static IEnumerable<Node> ComponentSideNodes(Node node, Dictionary<string, Node> nodeLookup)
        {
            var separator = node.id.LastIndexOf(';');
            if (separator < 0)
            {
                if (node.type == NodeType.INSTANCE && !string.IsNullOrEmpty(node.componentId) &&
                    nodeLookup.TryGetValue(node.componentId, out var componentNode) && componentNode != null &&
                    componentNode.type == NodeType.COMPONENT)
                    yield return componentNode;
                yield break;
            }
            var innermostId = node.id.Substring(separator + 1);
            if (nodeLookup.TryGetValue(innermostId, out var innermost) && innermost != null) yield return innermost;
            var nearestId = NearestComponentSideId(node.id);
            if (nearestId != null && nearestId != innermostId &&
                nodeLookup.TryGetValue(nearestId, out var nearest) && nearest != null)
                yield return nearest;
        }

        /// <summary>
        ///     The id a node inside an instance has in the definition of that instance's component: the
        ///     leading instance segment dropped (<c>I2;4;6</c> → <c>I4;6</c>, <c>I4;6</c> → <c>6</c>).
        ///     Null for a plain id.
        /// </summary>
        internal static string NearestComponentSideId(string nodeId)
        {
            if (string.IsNullOrEmpty(nodeId) || nodeId[0] != 'I') return null;
            var first = nodeId.IndexOf(';');
            if (first < 0 || first == nodeId.Length - 1) return null;
            var rest = nodeId.Substring(first + 1);
            return rest.IndexOf(';') >= 0 ? "I" + rest : rest;
        }

        private static bool BothRootsTint(Node instanceNode, Node componentNode) =>
            SolidTint.TryGetRenderTint(instanceNode, out _) && SolidTint.TryGetRenderTint(componentNode, out _);

        private static bool NodesRenderDifferently(Node a, Node b, bool ignoreRgb, bool isRoot)
        {
            // A render root is exported shown whatever its own visibility, so only its look is compared
            if (!isRoot)
            {
                if (a.visible != b.visible) return true;
                if (!a.visible) return false;
            }
            // An instance compared with its own component, or with the instance it mirrors in the nearest
            // component: the root's type, opacity and blend mode are the placement's, which the bridge
            // applies to the node, not part of the render
            var placedInstance = isRoot && a.type == NodeType.INSTANCE && b.type is (NodeType.COMPONENT or NodeType.INSTANCE);
            if (!placedInstance && (a.type != b.type || FloatsDiffer(a.opacity, b.opacity) || a.blendMode != b.blendMode)) return true;
            if (a.isMask != b.isMask) return true;
            var aChildren = a.children ?? System.Array.Empty<Node>();
            var bChildren = b.children ?? System.Array.Empty<Node>();
            if (aChildren.Length != bChildren.Length) return true;
            if (a.type == NodeType.TEXT && !string.Equals(a.characters, b.characters, StringComparison.Ordinal)) return true;
            if (PaintsDiffer(a.fills, b.fills, ignoreRgb) || PaintsDiffer(a.strokes, b.strokes, ignoreRgb)) return true;
            if (FloatsDiffer(a.strokeWeight, b.strokeWeight) || a.strokeAlign != b.strokeAlign) return true;
            if (CornersRenderDifferently(a, b)) return true;
            if (ArcDataDiffers(a.arcData, b.arcData) || EffectsDiffer(a.effects, b.effects)) return true;
            if (!isRoot)
            {
                if ((a.size == null) != (b.size == null)) return true;
                if (a.size != null && (Mathf.Abs(a.size.x - b.size.x) > 0.5f || Mathf.Abs(a.size.y - b.size.y) > 0.5f)) return true;
            }
            for (var i = 0; i < aChildren.Length; i++)
                if (NodesRenderDifferently(aChildren[i], bChildren[i], ignoreRgb, false)) return true;
            return false;
        }

        private static bool PaintsDiffer(Paint[] a, Paint[] b, bool ignoreRgb)
        {
            var aLength = a?.Length ?? 0;
            if (aLength != (b?.Length ?? 0)) return true;
            for (var i = 0; i < aLength; i++)
            {
                var first = a[i];
                var second = b[i];
                if (first == null || second == null)
                {
                    if (first != second) return true;
                    continue;
                }
                if (first.visible != second.visible) return true;
                if (!first.visible) continue;
                if (first.type != second.type || FloatsDiffer(first.opacity, second.opacity) ||
                    first.blendMode != second.blendMode || first.scaleMode != second.scaleMode) return true;

                var firstColor = first.color;
                var secondColor = second.color;
                if (first.type == Paint.PaintType.SOLID)
                {
                    firstColor ??= new Color { r = 1, g = 1, b = 1, a = 1 };
                    secondColor ??= new Color { r = 1, g = 1, b = 1, a = 1 };
                }
                if (ColorsDiffer(firstColor, secondColor, ignoreRgb)) return true;

                var firstStops = first.gradientStops ?? System.Array.Empty<ColorStop>();
                var secondStops = second.gradientStops ?? System.Array.Empty<ColorStop>();
                if (firstStops.Length != secondStops.Length) return true;
                for (var s = 0; s < firstStops.Length; s++)
                {
                    if (firstStops[s] == null || secondStops[s] == null)
                    {
                        if (firstStops[s] != secondStops[s]) return true;
                        continue;
                    }
                    if (FloatsDiffer(firstStops[s].position, secondStops[s].position) ||
                        ColorsDiffer(firstStops[s].color, secondStops[s].color, ignoreRgb)) return true;
                }

                var firstHandles = first.gradientHandlePositions ?? System.Array.Empty<Vector>();
                var secondHandles = second.gradientHandlePositions ?? System.Array.Empty<Vector>();
                if (firstHandles.Length != secondHandles.Length) return true;
                for (var h = 0; h < firstHandles.Length; h++)
                {
                    if (firstHandles[h] == null || secondHandles[h] == null)
                    {
                        if (firstHandles[h] != secondHandles[h]) return true;
                        continue;
                    }
                    if (FloatsDiffer(firstHandles[h].x, secondHandles[h].x) || FloatsDiffer(firstHandles[h].y, secondHandles[h].y)) return true;
                }

                if (MatricesDiffer(first.imageTransform, second.imageTransform)) return true;
                if (FloatsDiffer(first.scalingFactor, second.scalingFactor) || FloatsDiffer(first.rotation, second.rotation)) return true;
                if (!string.Equals(first.imageRef, second.imageRef, StringComparison.Ordinal) ||
                    !string.Equals(first.gifRef, second.gifRef, StringComparison.Ordinal) ||
                    !string.Equals(first.sourceNodeId, second.sourceNodeId, StringComparison.Ordinal) ||
                    !string.Equals(first.tileType, second.tileType, StringComparison.Ordinal) ||
                    !string.Equals(first.customEffectId, second.customEffectId, StringComparison.Ordinal)) return true;
            }
            return false;
        }

        private static bool EffectsDiffer(Effect[] a, Effect[] b)
        {
            var aLength = a?.Length ?? 0;
            if (aLength != (b?.Length ?? 0)) return true;
            for (var i = 0; i < aLength; i++)
            {
                var first = a[i];
                var second = b[i];
                if (first == null || second == null)
                {
                    if (first != second) return true;
                    continue;
                }
                if (first.visible != second.visible) return true;
                if (!first.visible) continue;
                if (first.type != second.type || ColorsDiffer(first.color, second.color, false) ||
                    FloatsDiffer(first.radius, second.radius) || FloatsDiffer(first.spread, second.spread) ||
                    first.blendMode != second.blendMode) return true;
                if ((first.offset == null) != (second.offset == null)) return true;
                if (first.offset != null &&
                    (FloatsDiffer(first.offset.x, second.offset.x) || FloatsDiffer(first.offset.y, second.offset.y))) return true;
            }
            return false;
        }

        private static bool ArcDataDiffers(ArcData a, ArcData b)
        {
            if (a == null || b == null) return a != b;
            return FloatsDiffer(a.startingAngle, b.startingAngle) || FloatsDiffer(a.endingAngle, b.endingAngle) ||
                   FloatsDiffer(a.innerRadius, b.innerRadius);
        }

        /// <summary>Paint.imageTransform: both null equal, one null differs, else shape then element-wise.</summary>
        private static bool MatricesDiffer(float[,] a, float[,] b)
        {
            if (a == null || b == null) return a != b;
            if (a.GetLength(0) != b.GetLength(0) || a.GetLength(1) != b.GetLength(1)) return true;
            for (var row = 0; row < a.GetLength(0); row++)
                for (var column = 0; column < a.GetLength(1); column++)
                    if (FloatsDiffer(a[row, column], b[row, column])) return true;
            return false;
        }

        private static bool ColorsDiffer(Color a, Color b, bool ignoreRgb)
        {
            if (a == null || b == null) return a != b;
            if (ToByte(a.a) != ToByte(b.a)) return true;
            return !ignoreRgb && (ToByte(a.r) != ToByte(b.r) || ToByte(a.g) != ToByte(b.g) || ToByte(a.b) != ToByte(b.b));
        }

        /// <summary>
        ///     The four corner radii a node draws (top left, top right, bottom right, bottom left; one
        ///     cornerRadius stands for all four), each clamped to half the node's short side as FigCraft draws
        ///     them, so a resized instance layer reporting its master's radius compares by what it draws.
        /// </summary>
        public static float[] ClampedCornerRadii(Node node)
        {
            var radii = RawCornerRadii(node);
            var limit = node.size != null ? Mathf.Max(0f, Mathf.Min(node.size.x, node.size.y) * 0.5f) : float.MaxValue;
            for (var i = 0; i < radii.Length; i++) radii[i] = Mathf.Clamp(radii[i], 0f, limit);
            return radii;
        }

        private static float[] RawCornerRadii(Node node) =>
            node.rectangleCornerRadii is { Length: 4 }
                ? (float[])node.rectangleCornerRadii.Clone()
                : new[] { node.cornerRadius, node.cornerRadius, node.cornerRadius, node.cornerRadius };

        /// <summary>
        ///     Corners draw alike when their clamped radii match. A corner held at half the short side is
        ///     fully round, and its render cannot stretch (the slicer keeps that axis whole), so it only
        ///     matches a node with the same short side: an instance resized from a 128 disc master (r 64) to
        ///     240 draws a 240 square with r 64 corners, not the master's disc stretched to 240.
        /// </summary>
        internal static bool CornersRenderDifferently(Node a, Node b)
        {
            if (!FloatArraysEqual(ClampedCornerRadii(a), ClampedCornerRadii(b))) return true;
            if (a.size == null || b.size == null) return false;
            var aShort = Mathf.Min(a.size.x, a.size.y);
            var bShort = Mathf.Min(b.size.x, b.size.y);
            if (Mathf.Abs(aShort - bShort) <= 0.5f) return false;
            return IsFullyRound(a, aShort) || IsFullyRound(b, bShort);
        }

        private static bool IsFullyRound(Node node, float shortSide) =>
            shortSide > 0f && RawCornerRadii(node).Any(radius => radius > 0f && radius >= shortSide * 0.5f - 1e-3f);

        private static bool FloatArraysEqual(float[] a, float[] b)
        {
            if (a == null || b == null) return a == b;
            if (a.Length != b.Length) return false;
            for (var i = 0; i < a.Length; i++)
                if (FloatsDiffer(a[i], b[i])) return false;
            return true;
        }

        private static bool FloatsDiffer(float a, float b) => Mathf.Abs(a - b) > 1e-4f;

        private static int ToByte(float channel) => Mathf.RoundToInt(channel * 255f);

        private static bool SubtreeContainsAny(Node node, HashSet<string> ids)
        {
            if (ids.Contains(node.id)) return true;
            return node.children != null && node.children.Any(childNode => SubtreeContainsAny(childNode, ids));
        }
    }
}
