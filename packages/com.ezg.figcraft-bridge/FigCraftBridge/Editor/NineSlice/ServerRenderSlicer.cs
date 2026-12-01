using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Utils;
using Object = UnityEngine.Object;

namespace FigCraftBridge.Editor.NineSlice
{
    /// <summary>
    ///     Gives every server-rendered node with corners, strokes or shadows a sprite border, so a render
    ///     made at the component's size keeps them where an instance draws it at another size. A node
    ///     without them (plain art such as an icon) keeps no border and scales as a whole.
    ///     A band of identical columns (rows) is stretched without loss, so it becomes the border
    ///     centre and is cut down to <see cref="KeptCenterPixels"/>. An axis without one (a gradient
    ///     along it) takes its border from the node geometry instead and keeps its pixels.
    /// </summary>
    public static class ServerRenderSlicer
    {
        private const int KeptCenterPixels = 2;

        /// <summary>
        ///     Band lines kept on each side of the stretched centre, inside the border. Bilinear
        ///     filtering samples one texel past the centre's edge; without a band texel there, the
        ///     stretched centre fades into the border colour over a quarter of its width.
        /// </summary>
        private const int GuardPixels = 1;

        /// <summary>
        ///     Largest premultiplied 8 bit channel difference two render lines may have and still count as
        ///     one. Figma dithers gradients and shadows by up to 3 levels, so exact equality finds no band.
        /// </summary>
        private const int ChannelTolerance = 4;

        /// <summary>Canvas reference pixels per unit: a sprite at this density draws one texel per UI unit.</summary>
        private const float ReferencePixelsPerUnit = 100f;

        /// <summary>
        ///     The render format, which goes up with every slicer change. A download can be byte for byte
        ///     the PNG an older version left (one it did not cut down), so only this number tells that the
        ///     border on it was made by older rules.
        /// </summary>
        internal const int SlicerVersion = ServerRenderCache.FormatVersion;

        /// <summary>
        ///     Importer userData of a render this pass wrote, followed by the MD5 of the PNG it left. A
        ///     compacted render has lost the long band that placed its border, so slicing it again would
        ///     guess; a file with a matching hash is skipped. A new download changes the hash.
        /// </summary>
        internal static readonly string SlicedMarker = $"figcraft-bridge-sliced:v{SlicerVersion}:";

        /// <summary>Marker prefixes of older slicer versions: the version-less one, and any other version.</summary>
        private const string LegacyMarker = "figma-bridge-sliced:";
        private const string VersionedMarker = "figcraft-bridge-sliced:v";

        /// <param name="serverRenderNodes">
        ///     Renders downloaded by this import (every render offline). A render reused through
        ///     <see cref="ServerRenderCache"/> is already sliced and keeps its importer border.
        /// </param>
        /// <param name="serverRenderScale">Scale the renders were made at (<see cref="FigmaImportProcessData.ServerRenderScale"/>).</param>
        public static void Run(List<ServerRenderNodeData> serverRenderNodes, int serverRenderScale)
        {
            var renderScale = serverRenderScale > 0 ? serverRenderScale : 1;
            int sliced = 0, compacted = 0;
            AssetDatabase.StartAssetEditing();
            try
            {
                foreach (var renderNode in serverRenderNodes)
                {
                    if (renderNode.RenderType != ServerRenderType.Substitution) continue;
                    var path = FigmaPaths.GetPathForServerRenderedImage(renderNode.SourceNode.id, serverRenderNodes);
                    if (!File.Exists(path)) continue;
                    if (SliceRender(path, renderNode.SourceNode, renderScale, out var wasCompacted)) sliced++;
                    if (wasCompacted) compacted++;
                }
            }
            finally
            {
                AssetDatabase.StopAssetEditing();
            }
            Debug.Log($"[ServerRenderSlicer] {sliced} render(s) given a border, {compacted} cut down to their corners");
        }

        internal static bool SliceRender(string path, Node node, int renderScale, out bool wasCompacted)
        {
            wasCompacted = false;
            var bytes = File.ReadAllBytes(path);
            if (AssetImporter.GetAtPath(path) is TextureImporter previous &&
                ReadMarker(previous.userData, out var prefix, out var markedHash) && markedHash == Md5(bytes))
            {
                if (prefix == SlicedMarker) return previous.spriteBorder != Vector4.zero;
                // An older version left these bytes. Cut down (an offline import has no fresh download),
                // they lost the band that placed the border: keep it. Whole, they are sliced again.
                if (IsSmallerThanRender(bytes, node, renderScale))
                {
                    Debug.LogWarning($"[ServerRenderSlicer] '{path}' was cut down by slicer {prefix.TrimEnd(':')}; " +
                                     "its border is kept until an online sync downloads the render again");
                    ConfigureImporter(path, previous.spriteBorder, ReferencePixelsPerUnit * renderScale, SlicedMarker + markedHash);
                    return previous.spriteBorder != Vector4.zero;
                }
            }

            var texture = new Texture2D(2, 2, TextureFormat.RGBA32, false);
            try
            {
                if (!texture.LoadImage(bytes)) return false;
                var width = texture.width;
                var height = texture.height;
                var pixels = texture.GetPixels32();

                var geometry = GeometryBorder(node);
                // Art with no corner, stroke or shadow border (an icon) scales as a whole: a run of equal
                // lines inside it is no stretch zone, and a border on one axis only squashes it at any other size.
                if (geometry == Vector4.zero)
                {
                    ConfigureImporter(path, Vector4.zero, ReferencePixelsPerUnit * renderScale, SlicedMarker + Md5(bytes));
                    return false;
                }

                var result = Slice(pixels, width, height, new Vector4(
                    ToPixels(geometry.x, renderScale), ToPixels(geometry.y, renderScale),
                    ToPixels(geometry.z, renderScale), ToPixels(geometry.w, renderScale)));

                if (result.Compacted)
                {
                    bytes = EncodePng(result);
                    File.WriteAllBytes(path, bytes);
                    AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceUpdate);
                    wasCompacted = true;
                }

                ConfigureImporter(path, result.Border, ReferencePixelsPerUnit * renderScale, SlicedMarker + Md5(bytes));
                return result.Border != Vector4.zero;
            }
            finally
            {
                Object.DestroyImmediate(texture);
            }
        }

        internal struct SliceResult
        {
            public Color32[] Pixels;
            public int Width;
            public int Height;
            /// <summary>Sprite border in texels: left, bottom, right, top.</summary>
            public Vector4 Border;
            public bool Compacted;
        }

        /// <param name="geometryBorder">
        ///     Border in texels (left, bottom, right, top) that an axis without a uniform band falls back to.
        /// </param>
        internal static SliceResult Slice(Color32[] pixels, int width, int height, Vector4 geometryBorder)
        {
            var columns = SliceAxis(pixels, width, height, true, (int)geometryBorder.x, (int)geometryBorder.z);
            // Texture rows count from the bottom, so the near side of the row axis is the bottom border
            var rows = SliceAxis(pixels, width, height, false, (int)geometryBorder.y, (int)geometryBorder.w);
            var result = new SliceResult
            {
                Pixels = pixels,
                Width = width,
                Height = height,
                Border = new Vector4(columns.near, rows.near, columns.far, rows.far)
            };
            if (columns.removed <= 0 && rows.removed <= 0) return result;

            AverageBand(pixels, width, height, true, columns);
            AverageBand(pixels, width, height, false, rows);
            result.Pixels = Compact(pixels, width, height, columns, rows, out result.Width, out result.Height);
            result.Compacted = true;
            return result;
        }

        internal static byte[] EncodePng(SliceResult result)
        {
            var texture = new Texture2D(result.Width, result.Height, TextureFormat.RGBA32, false);
            try
            {
                texture.SetPixels32(result.Pixels);
                texture.Apply();
                return texture.EncodeToPNG();
            }
            finally
            {
                Object.DestroyImmediate(texture);
            }
        }

        private struct AxisSlice
        {
            public int near;
            public int far;
            /// <summary>First line of the uniform band, and how many of its lines stay in the sprite.</summary>
            public int bandStart;
            public int kept;
            /// <summary>First line of the uniform band that is dropped, and how many lines are dropped.</summary>
            public int removedStart;
            public int removed;
        }

        private static AxisSlice SliceAxis(Color32[] pixels, int width, int height, bool columns, int geometryNear, int geometryFar)
        {
            var lineCount = columns ? width : height;
            // Corners or strokes that meet across the axis (a circle, a pill's short side): the lines near the
            // middle of the curve differ by less than the tolerance and read as a band, and slicing there draws
            // the round shape as a squircle at any other size. The axis keeps its pixels and scales as a whole.
            if (geometryNear + geometryFar >= lineCount - 1) return new AxisSlice();
            var (start, length) = UniformBand(pixels, width, height, columns);
            // A gradient along the axis still repeats a few lines per 8 bit step. Such a short band
            // would stretch as one flat stripe, so the geometry border (the whole centre stretches) wins.
            var geometryCenter = lineCount - geometryNear - geometryFar;
            var bandIsCenter = geometryNear + geometryFar == 0 || length * 2 >= geometryCenter;
            if (length >= KeptCenterPixels && bandIsCenter)
            {
                var kept = Mathf.Min(length, KeptCenterPixels + 2 * GuardPixels);
                var nearGuard = (kept - KeptCenterPixels) / 2;
                return new AxisSlice
                {
                    near = start + nearGuard,
                    far = lineCount - start - length + kept - KeptCenterPixels - nearGuard,
                    bandStart = start,
                    kept = kept,
                    removedStart = start + kept,
                    removed = length - kept
                };
            }

            if (geometryNear + geometryFar >= lineCount - 1) return new AxisSlice();
            return new AxisSlice { near = geometryNear, far = geometryFar };
        }

        /// <summary>
        ///     The band of lines identical to its first line, away from the image edges. The band that
        ///     holds the centre line wins; otherwise the longest. Lines with nothing drawn on them (a
        ///     transparent margin, a faint shadow tail) are never a band: stretching them moves the art.
        /// </summary>
        private static (int start, int length) UniformBand(Color32[] pixels, int width, int height, bool columns)
        {
            var lineCount = columns ? width : height;
            var center = lineCount / 2;
            (int start, int length) best = (0, 0);
            var bestHoldsCenter = false;

            var start = 1;
            while (start < lineCount - 1)
            {
                var end = start + 1;
                while (end < lineCount - 1 && LinesMatch(pixels, width, height, columns, start, end)) end++;
                var length = end - start;
                var holdsCenter = start <= center && center < end;
                if (length >= KeptCenterPixels && !LineIsBlank(pixels, width, height, columns, start) &&
                    (holdsCenter && !bestHoldsCenter || holdsCenter == bestHoldsCenter && length > best.length))
                {
                    best = (start, length);
                    bestHoldsCenter = holdsCenter;
                }
                start = end;
            }
            return best;
        }

        private static bool LineIsBlank(Color32[] pixels, int width, int height, bool columns, int line)
        {
            var span = columns ? height : width;
            for (var i = 0; i < span; i++)
                if ((columns ? pixels[i * width + line] : pixels[line * width + i]).a > ChannelTolerance) return false;
            return true;
        }

        private static bool LinesMatch(Color32[] pixels, int width, int height, bool columns, int a, int b)
        {
            var span = columns ? height : width;
            for (var i = 0; i < span; i++)
            {
                var pa = columns ? pixels[i * width + a] : pixels[a * width + i];
                var pb = columns ? pixels[i * width + b] : pixels[b * width + i];
                // Premultiplied: a nearly transparent texel carries arbitrary colour that draws as nothing
                if (Mathf.Abs(pa.a - pb.a) > ChannelTolerance ||
                    Mathf.Abs(pa.r * pa.a - pb.r * pb.a) > ChannelTolerance * 255 ||
                    Mathf.Abs(pa.g * pa.a - pb.g * pb.a) > ChannelTolerance * 255 ||
                    Mathf.Abs(pa.b * pa.a - pb.b * pb.a) > ChannelTolerance * 255)
                    return false;
            }
            return true;
        }

        /// <summary>
        ///     Write the band's alpha-weighted mean into the lines that are kept, so the stretched centre
        ///     carries no dither pattern of its own.
        /// </summary>
        private static void AverageBand(Color32[] pixels, int width, int height, bool columns, AxisSlice slice)
        {
            if (slice.removed <= 0) return;
            var bandStart = slice.bandStart;
            var bandLength = slice.removed + slice.kept;
            var span = columns ? height : width;
            for (var i = 0; i < span; i++)
            {
                double r = 0, g = 0, b = 0, alpha = 0;
                for (var line = bandStart; line < bandStart + bandLength; line++)
                {
                    var pixel = columns ? pixels[i * width + line] : pixels[line * width + i];
                    r += pixel.r * pixel.a; g += pixel.g * pixel.a; b += pixel.b * pixel.a; alpha += pixel.a;
                }
                var mean = alpha > 0
                    ? new Color32((byte)Math.Round(r / alpha), (byte)Math.Round(g / alpha), (byte)Math.Round(b / alpha),
                        (byte)Math.Round(alpha / bandLength))
                    : new Color32(0, 0, 0, 0);
                for (var line = bandStart; line < bandStart + slice.kept; line++)
                {
                    if (columns) pixels[i * width + line] = mean;
                    else pixels[line * width + i] = mean;
                }
            }
        }

        private static Color32[] Compact(Color32[] pixels, int width, int height, AxisSlice columns, AxisSlice rows,
            out int compactWidth, out int compactHeight)
        {
            compactWidth = width - columns.removed;
            compactHeight = height - rows.removed;
            var result = new Color32[compactWidth * compactHeight];
            var targetRow = 0;
            for (var y = 0; y < height; y++)
            {
                if (y >= rows.removedStart && y < rows.removedStart + rows.removed) continue;
                var targetColumn = 0;
                for (var x = 0; x < width; x++)
                {
                    if (x >= columns.removedStart && x < columns.removedStart + columns.removed) continue;
                    result[targetRow * compactWidth + targetColumn++] = pixels[y * width + x];
                }
                targetRow++;
            }
            return result;
        }

        /// <summary>
        ///     Border in design units (left, bottom, right, top) measured on the render bounds: what
        ///     draws outside the layout box, plus the widest of corner radius, inside stroke and shadow
        ///     reach on that side. Only rectangle-like nodes have one; any other shape returns zero.
        /// </summary>
        private static Vector4 GeometryBorder(Node node)
        {
            switch (node.type)
            {
                case NodeType.RECTANGLE:
                case NodeType.FRAME:
                case NodeType.COMPONENT:
                case NodeType.INSTANCE:
                    break;
                default:
                    return Vector4.zero;
            }

            var box = node.absoluteBoundingBox;
            if (box == null) return Vector4.zero;
            var bounds = NodeRenderBounds.Of(node);
            var outsideLeft = Mathf.Max(0f, box.x - bounds.x);
            var outsideTop = Mathf.Max(0f, box.y - bounds.y);
            var outsideRight = Mathf.Max(0f, bounds.x + bounds.width - (box.x + box.width));
            var outsideBottom = Mathf.Max(0f, bounds.y + bounds.height - (box.y + box.height));

            // Figma order: top-left, top-right, bottom-right, bottom-left
            var radii = node.rectangleCornerRadii is { Length: 4 }
                ? node.rectangleCornerRadii
                : new[] { node.cornerRadius, node.cornerRadius, node.cornerRadius, node.cornerRadius };
            // Clamped to half the short side as the renderer draws it: a 9999 "full round" on a pill must
            // still leave the long axis its stretch zone.
            var maxRadius = Mathf.Min(box.width, box.height) * 0.5f;
            radii = new[] { Mathf.Min(radii[0], maxRadius), Mathf.Min(radii[1], maxRadius), Mathf.Min(radii[2], maxRadius), Mathf.Min(radii[3], maxRadius) };

            var hasStroke = node.strokes != null && node.strokes.Length > 0 && node.strokeWeight > 0;
            var insideStroke = !hasStroke ? 0f : node.strokeAlign switch
            {
                Node.StrokeAlign.INSIDE => node.strokeWeight,
                Node.StrokeAlign.CENTER => node.strokeWeight * 0.5f,
                _ => 0f
            };

            float reachX = 0f, reachY = 0f;
            if (node.effects != null)
            {
                foreach (var effect in node.effects)
                {
                    if (!effect.visible) continue;
                    if (effect.type != Effect.EffectType.DROP_SHADOW && effect.type != Effect.EffectType.INNER_SHADOW) continue;
                    var offsetX = effect.offset != null ? Mathf.Abs(effect.offset.x) : 0f;
                    var offsetY = effect.offset != null ? Mathf.Abs(effect.offset.y) : 0f;
                    reachX = Mathf.Max(reachX, effect.radius + effect.spread + offsetX);
                    reachY = Mathf.Max(reachY, effect.radius + effect.spread + offsetY);
                }
            }

            var left = outsideLeft + Mathf.Max(radii[0], radii[3], insideStroke, reachX);
            var right = outsideRight + Mathf.Max(radii[1], radii[2], insideStroke, reachX);
            var top = outsideTop + Mathf.Max(radii[0], radii[1], insideStroke, reachY);
            var bottom = outsideBottom + Mathf.Max(radii[2], radii[3], insideStroke, reachY);
            return new Vector4(left, bottom, right, top);
        }

        /// <summary>Design units to render pixels, with one pixel for the anti-aliased edge.</summary>
        private static int ToPixels(float designUnits, int renderScale)
        {
            return designUnits <= 0f ? 0 : Mathf.CeilToInt(designUnits * renderScale) + 1;
        }

        /// <summary>A slicer marker of this or an older version: its prefix (up to the hash) and the PNG hash.</summary>
        internal static bool ReadMarker(string userData, out string prefix, out string hash)
        {
            prefix = hash = null;
            if (string.IsNullOrEmpty(userData)) return false;
            int hashStart;
            if (userData.StartsWith(LegacyMarker, StringComparison.Ordinal)) hashStart = LegacyMarker.Length;
            else if (userData.StartsWith(VersionedMarker, StringComparison.Ordinal))
                hashStart = userData.IndexOf(':', VersionedMarker.Length) + 1;
            else return false;
            if (hashStart <= 0) return false;
            prefix = userData.Substring(0, hashStart);
            hash = userData.Substring(hashStart);
            return true;
        }

        /// <summary>Whether the PNG is narrower or shorter than the node renders: the slicer cut its band down.</summary>
        private static bool IsSmallerThanRender(byte[] png, Node node, int renderScale)
        {
            // PNG: 8 byte signature, IHDR length and type, then width and height big-endian
            if (png.Length < 24) return false;
            var width = (png[16] << 24) | (png[17] << 16) | (png[18] << 8) | png[19];
            var height = (png[20] << 24) | (png[21] << 16) | (png[22] << 8) | png[23];
            var bounds = NodeRenderBounds.Of(node);
            if (bounds == null) return false;
            // One pixel of slack for how the renderer rounds a fractional edge
            return width + 1 < Mathf.FloorToInt(bounds.width * renderScale) ||
                   height + 1 < Mathf.FloorToInt(bounds.height * renderScale);
        }

        private static string Md5(byte[] bytes)
        {
            using var md5 = System.Security.Cryptography.MD5.Create();
            return BitConverter.ToString(md5.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
        }

        private static void ConfigureImporter(string path, Vector4 border, float pixelsPerUnit, string userData)
        {
            if (AssetImporter.GetAtPath(path) is not TextureImporter importer) return;
            var settings = new TextureImporterSettings();
            importer.ReadTextureSettings(settings);
            var meshType = border != Vector4.zero ? SpriteMeshType.FullRect : settings.spriteMeshType;
            if (importer.textureType == TextureImporterType.Sprite &&
                importer.spriteImportMode == SpriteImportMode.Single &&
                settings.spriteBorder == border &&
                Mathf.Approximately(settings.spritePixelsPerUnit, pixelsPerUnit) &&
                settings.spriteMeshType == meshType &&
                importer.userData == userData) return;

            importer.textureType = TextureImporterType.Sprite;
            importer.spriteImportMode = SpriteImportMode.Single;
            importer.ReadTextureSettings(settings);
            settings.spriteBorder = border;
            settings.spritePixelsPerUnit = pixelsPerUnit;
            settings.spriteMeshType = meshType;
            importer.SetTextureSettings(settings);
            importer.userData = userData;
            importer.SaveAndReimport();
        }

        internal static void RestampMarker(string path, byte[] previousBytes, byte[] currentBytes)
        {
            if (previousBytes == null || currentBytes == null) return;
            if (AssetImporter.GetAtPath(path) is not TextureImporter importer) return;
            // An older version's marker keeps its prefix, so the slicer still sees who sliced these bytes
            if (!ReadMarker(importer.userData, out var prefix, out var hash) || hash != Md5(previousBytes)) return;
            var next = prefix + Md5(currentBytes);
            if (next == importer.userData) return;
            importer.userData = next;
            importer.SaveAndReimport();
        }
    }
}
