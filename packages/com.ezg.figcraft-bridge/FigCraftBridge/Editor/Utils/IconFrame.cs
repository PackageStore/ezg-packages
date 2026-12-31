using System.Collections.Generic;
using System.IO;
using UnityEngine;
using FigCraftBridge.Editor.FigmaApi;

namespace FigCraftBridge.Editor.Utils
{
    /// <summary>
    ///     The picture of an icon component: a component or instance whose only layer, named
    ///     <see cref="Settings.FigCraftBridgeSettings.IconShapeLayer" />, is a rectangle with an image fill that scales with
    ///     the box. The layer is usually drawn a margin inside its box. A framed copy of the fill
    ///     (<c>&lt;fill&gt;_icon-…png</c>) holds that margin as clear pixels, so the layer can cover the box and look the same.
    ///     An icon of vectors only needs none of this: it is one render of the whole box.
    /// </summary>
    public readonly struct IconFrame
    {
        private const int MaxGrowth = 4;

        /// <summary>Path of the framed copy; the layer keeps its own sprite when <see cref="IsWholeFill" />.</summary>
        public readonly string Path;
        /// <summary>The part of the fill the layer shows, in its pixels, rows bottom up.</summary>
        public readonly RectInt Shown;
        /// <summary>The icon box in the pixels of <see cref="Shown" />.</summary>
        public readonly RectInt Box;

        private IconFrame(string path, RectInt shown, RectInt box)
        {
            Path = path;
            Shown = shown;
            Box = box;
        }

        /// <summary>The layer already covers its box (within a pixel of the fill).</summary>
        public bool IsWholeFill => IsWhole(Shown, Box);

        private static bool IsWhole(RectInt shown, RectInt box) =>
            Mathf.Abs(box.x) <= 1 && Mathf.Abs(box.y) <= 1 &&
            Mathf.Abs(box.width - shown.width) <= 1 && Mathf.Abs(box.height - shown.height) <= 1;

        /// <summary>Writes the framed copy of every icon picture whose fill the import reached.</summary>
        public static void Run(FigmaFile file, IEnumerable<string> reachedImageRefs, string layerName)
        {
            if (string.IsNullOrEmpty(layerName)) return;
            var reached = new HashSet<string>(reachedImageRefs);
            var frames = new Dictionary<string, (string fillPath, IconFrame frame)>();
            Collect(file.document, layerName, reached, FigmaDataUtils.BuildNodeLookupDictionary(file), frames);

            var written = 0;
            foreach (var pair in frames)
                if (ImageFillCover.WriteCrop(pair.Value.fillPath, pair.Key, pair.Value.frame.Shown, pair.Value.frame.Box)) written++;
            if (frames.Count > 0) Debug.Log($"[FigCraftBridge] {frames.Count} icon picture(s) framed to their icon box, {written} written");
        }

        private static void Collect(Node node, string layerName, HashSet<string> reached, Dictionary<string, Node> nodes,
            Dictionary<string, (string, IconFrame)> frames)
        {
            if (node?.children == null) return;
            foreach (var child in node.children)
            {
                if (IsIconShape(child, node, layerName))
                {
                    var imageRef = ImageFillCover.TopVisibleFill(child).imageRef;
                    if (reached.Contains(imageRef) && TryGet(child, node, nodes, out var frame) && !frame.IsWholeFill)
                        frames[frame.Path] = (FigmaPaths.GetPathForImageFill(imageRef), frame);
                }
                Collect(child, layerName, reached, nodes, frames);
            }
        }

        public static bool IsIconShape(Node shape, Node box, string layerName)
        {
            if (string.IsNullOrEmpty(layerName) || shape.name != layerName || shape.type != NodeType.RECTANGLE || shape.isMask) return false;
            if (box == null || box.type is not (NodeType.COMPONENT or NodeType.INSTANCE) || box.children is not { Length: 1 }) return false;
            if (!HasArea(shape) || !HasArea(box) || !IsUpright(shape)) return false;
            if (shape.constraints is not
                {
                    horizontal: LayoutConstraint.HorizontalLayoutConstraint.SCALE,
                    vertical: LayoutConstraint.VerticalLayoutConstraint.SCALE
                }) return false;
            if (FigmaDataUtils.NeedsShapeRender(shape) || FigmaDataUtils.NeedsShaderRender(shape)) return false;
            var fill = ImageFillCover.TopVisibleFill(shape);
            return fill != null && fill.type == Paint.PaintType.IMAGE && !string.IsNullOrEmpty(fill.imageRef) &&
                   fill.scaleMode is Paint.ScaleMode.FIT or Paint.ScaleMode.FILL && Mathf.Approximately(fill.rotation, 0f);
        }

        /// <summary>False when the fill is not on disk, or the box is more than four times the picture.</summary>
        public static bool TryGet(Node shape, Node box, Dictionary<string, Node> nodes, out IconFrame frame)
        {
            frame = default;
            UseComponentSide(ref shape, ref box, nodes);
            var fill = ImageFillCover.TopVisibleFill(shape);
            var fillPath = FigmaPaths.GetPathForImageFill(fill.imageRef);
            if (!ImageFillCover.TryGetImageSize(fillPath, out var image)) return false;

            var place = new Rect(shape.relativeTransform[0, 2], shape.relativeTransform[1, 2], shape.size.x, shape.size.y);
            var (shown, boxRect) = Measure(image, place, new Vector2(box.size.x, box.size.y), fill.scaleMode == Paint.ScaleMode.FILL);
            if (boxRect.width > image.x * MaxGrowth || boxRect.height > image.y * MaxGrowth) return false;
            var directory = System.IO.Path.GetDirectoryName(fillPath)?.Replace('\\', '/');
            var crop = shown.width == image.x && shown.height == image.y ? "" : $"-of-{shown.width}x{shown.height}";
            var top = boxRect.y + boxRect.height - shown.height;
            var name = $"{System.IO.Path.GetFileNameWithoutExtension(fillPath)}_icon-{ImageFillCover.Signed(-boxRect.x)}-" +
                       $"{ImageFillCover.Signed(top)}-{boxRect.width}x{boxRect.height}{crop}.png";
            frame = new IconFrame($"{directory}/{name}", shown, boxRect);
            return true;
        }

        /// <param name="image">Size of the fill in pixels.</param>
        /// <param name="place">The layer in its box, y down from the box top.</param>
        /// <param name="boxSize">Size of the icon box.</param>
        /// <param name="fills">True: the fill covers the layer and is cropped to it. False: all of it fits inside.</param>
        internal static (RectInt shown, RectInt box) Measure(Vector2Int image, Rect place, Vector2 boxSize, bool fills)
        {
            var scaleX = place.width / image.x;
            var scaleY = place.height / image.y;
            var scale = fills ? Mathf.Max(scaleX, scaleY) : Mathf.Min(scaleX, scaleY);
            var width = fills ? Mathf.Clamp(Mathf.RoundToInt(place.width / scale), 1, image.x) : image.x;
            var height = fills ? Mathf.Clamp(Mathf.RoundToInt(place.height / scale), 1, image.y) : image.y;
            var shown = new RectInt((image.x - width) / 2, (image.y - height) / 2, width, height);

            var drawnSize = new Vector2(width, height) * scale;
            var drawn = new Rect(place.center - drawnSize * 0.5f, drawnSize);
            var margins = NearestMargins(drawn, boxSize, scale, shown.size);
            // Texture rows run bottom up, the layer's place runs top down
            return (shown, new RectInt(-margins.x, margins.y + height - margins.height, margins.width, margins.height));
        }

        /// <summary>
        ///     The left and top margin and the box size, in whole pixels, that put the picture's edges nearest to where
        ///     they are drawn. The box size sets the scale, so four values rounded on their own can add up their errors.
        /// </summary>
        private static RectInt NearestMargins(Rect drawn, Vector2 boxSize, float scale, Vector2Int picture)
        {
            var rounded = new RectInt(Mathf.RoundToInt(drawn.x / scale), Mathf.RoundToInt(drawn.y / scale),
                Mathf.Max(1, Mathf.RoundToInt(boxSize.x / scale)), Mathf.Max(1, Mathf.RoundToInt(boxSize.y / scale)));
            const float better = 1e-3f;
            var best = rounded;
            var bestOff = EdgeOffset(rounded, drawn, boxSize, picture);
            for (var i = 0; i < 81; i++)
            {
                var near = new RectInt(rounded.x + i % 3 - 1, rounded.y + i / 3 % 3 - 1,
                    rounded.width + i / 9 % 3 - 1, rounded.height + i / 27 - 1);
                if (near.width < 1 || near.height < 1) continue;
                var off = EdgeOffset(near, drawn, boxSize, picture);
                if (off >= bestOff - better) continue;
                best = near;
                bestOff = off;
            }
            return best;
        }

        /// <summary>How far the worst edge of the picture lands from its drawn place, the box shown keeping its aspect.</summary>
        private static float EdgeOffset(RectInt margins, Rect drawn, Vector2 boxSize, Vector2Int picture)
        {
            var scale = Mathf.Min(boxSize.x / margins.width, boxSize.y / margins.height);
            var left = (boxSize.x - margins.width * scale) * 0.5f + margins.x * scale;
            var top = (boxSize.y - margins.height * scale) * 0.5f + margins.y * scale;
            var horizontal = Mathf.Max(Mathf.Abs(left - drawn.xMin), Mathf.Abs(left + picture.x * scale - drawn.xMax));
            var vertical = Mathf.Max(Mathf.Abs(top - drawn.yMin), Mathf.Abs(top + picture.y * scale - drawn.yMax));
            return Mathf.Max(horizontal, vertical);
        }

        /// <summary>
        ///     An instance of the same aspect shows its component's picture, so both use one copy: measured at the
        ///     instance's own size, the margins round to other pixels.
        /// </summary>
        private static void UseComponentSide(ref Node shape, ref Node box, Dictionary<string, Node> nodes)
        {
            if (box.type != NodeType.INSTANCE || nodes == null || string.IsNullOrEmpty(box.componentId)) return;
            if (!nodes.TryGetValue(box.componentId, out var component) || component?.children is not { Length: 1 }) return;
            var source = component.children[0];
            if (!HasArea(component) || !HasArea(source) || !IsUpright(source)) return;
            var own = ImageFillCover.TopVisibleFill(shape);
            var other = ImageFillCover.TopVisibleFill(source);
            if (other == null || own.imageRef != other.imageRef || own.scaleMode != other.scaleMode) return;
            const float tolerance = 0.02f;
            if (Mathf.Abs(box.size.x * component.size.y / (box.size.y * component.size.x) - 1f) > tolerance) return;
            shape = source;
            box = component;
        }

        private static bool HasArea(Node node) => node.size != null && node.size.x > 0f && node.size.y > 0f;

        private static bool IsUpright(Node node)
        {
            var m = node.relativeTransform;
            return m != null && Mathf.Abs(m[0, 1]) < 1e-4f && Mathf.Abs(m[1, 0]) < 1e-4f && m[0, 0] > 0f && m[1, 1] > 0f;
        }
    }
}
