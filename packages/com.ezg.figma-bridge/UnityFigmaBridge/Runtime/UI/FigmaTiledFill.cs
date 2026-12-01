using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace UnityFigmaBridge.Runtime.UI
{
    /// <summary>
    ///     A Figma TILE image fill: tiles of the image's size times the fill's scaling factor, laid from the
    ///     node's TOP-left corner and cut by the node's corner radii. UGUI's tiled Image lays its tiles from
    ///     the bottom-left corner, so where the height is not a whole number of tiles the cut row is the top
    ///     one, the row Figma shows whole; and a rounded node had to be rendered by Figma at its design size,
    ///     which stretched the tiles with the node (a striped progress bar). This mesh effect draws the rect
    ///     (or the rounded rect, with a half-unit anti-aliased edge) as one shape whose UVs run from the top-
    ///     left corner, so the texture's Repeat wrap tiles it at any size. A sprite that cannot repeat (packed
    ///     in an atlas, or imported with Clamp) keeps UGUI's own tiling.
    /// </summary>
    [RequireComponent(typeof(Image))]
    public class FigmaTiledFill : BaseMeshEffect
    {
        [Tooltip("One tile in this rect's units: the image's pixels times the fill's scaling factor.")]
        public Vector2 tileSize = new Vector2(100f, 100f);

        [Tooltip("Corner radii: top-left, top-right, bottom-right, bottom-left (0 = square corner).")]
        public Vector4 cornerRadii;

        private const int ArcSegments = 8;
        private const float Feather = 0.5f;

        private static readonly List<Vector2> s_Outline = new List<Vector2>();
        private static readonly List<Vector2> s_Normals = new List<Vector2>();

        public override void ModifyMesh(VertexHelper vh)
        {
            if (!IsActive() || tileSize.x <= 0f || tileSize.y <= 0f) return;
            var image = graphic as Image;
            var sprite = image != null ? image.overrideSprite : null;
            if (sprite == null || sprite.packed || sprite.texture == null || sprite.texture.wrapMode != TextureWrapMode.Repeat) return;

            var rect = image.GetPixelAdjustedRect();
            if (rect.width <= 0f || rect.height <= 0f) return;
            // The sprite's whole rect, not its outer UV: a Tight sprite's outer UV is the trimmed texture rect (a
            // pattern of 128 px trimmed to 118 x 120), and mapping a tile onto it made each tile 128 / 0.92 = 139 wide.
            var texture = sprite.texture;
            var spriteRect = sprite.rect;
            var outer = new Vector4(spriteRect.xMin / texture.width, spriteRect.yMin / texture.height,
                spriteRect.xMax / texture.width, spriteRect.yMax / texture.height);
            Color32 color = image.color;
            vh.Clear();

            var radii = ClampedRadii(rect);
            if (radii == Vector4.zero)
            {
                AddVertex(vh, new Vector2(rect.xMin, rect.yMin), rect, outer, color);
                AddVertex(vh, new Vector2(rect.xMin, rect.yMax), rect, outer, color);
                AddVertex(vh, new Vector2(rect.xMax, rect.yMax), rect, outer, color);
                AddVertex(vh, new Vector2(rect.xMax, rect.yMin), rect, outer, color);
                vh.AddTriangle(0, 1, 2);
                vh.AddTriangle(2, 3, 0);
                return;
            }

            BuildOutline(rect, radii);
            var clear = color;
            clear.a = 0;
            var count = s_Outline.Count;
            AddVertex(vh, rect.center, rect, outer, color);
            for (var i = 0; i < count; i++)
            {
                AddVertex(vh, s_Outline[i] - s_Normals[i] * Feather, rect, outer, color); // 1 + 2i: inside the edge
                AddVertex(vh, s_Outline[i] + s_Normals[i] * Feather, rect, outer, clear); // 2 + 2i: outside, faded
            }
            for (var i = 0; i < count; i++)
            {
                var next = (i + 1) % count;
                int inner = 1 + 2 * i, outerEdge = 2 + 2 * i, innerNext = 1 + 2 * next, outerNext = 2 + 2 * next;
                vh.AddTriangle(0, inner, innerNext);
                vh.AddTriangle(inner, outerEdge, outerNext);
                vh.AddTriangle(outerNext, innerNext, inner);
            }
        }

        /// <summary>UV of a point: whole tiles start at the rect's top-left corner, the texture's Repeat wrap does the rest.</summary>
        private void AddVertex(VertexHelper vh, Vector2 position, Rect rect, Vector4 outer, Color32 color)
        {
            var u = (position.x - rect.xMin) / tileSize.x;
            var v = 1f - (rect.yMax - position.y) / tileSize.y;
            vh.AddVert(position, color, new Vector2(outer.x + u * (outer.z - outer.x), outer.y + v * (outer.w - outer.y)));
        }

        /// <summary>Figma shrinks radii that do not fit: no radius over half the short side, and two on one side never overlap.</summary>
        private Vector4 ClampedRadii(Rect rect)
        {
            var r = new Vector4(Mathf.Max(0f, cornerRadii.x), Mathf.Max(0f, cornerRadii.y), Mathf.Max(0f, cornerRadii.z), Mathf.Max(0f, cornerRadii.w));
            var half = Mathf.Min(rect.width, rect.height) * 0.5f;
            r = new Vector4(Mathf.Min(r.x, half), Mathf.Min(r.y, half), Mathf.Min(r.z, half), Mathf.Min(r.w, half));
            var scale = 1f;
            scale = Fit(scale, r.x + r.y, rect.width);
            scale = Fit(scale, r.w + r.z, rect.width);
            scale = Fit(scale, r.x + r.w, rect.height);
            scale = Fit(scale, r.y + r.z, rect.height);
            return r * scale;
        }

        private static float Fit(float scale, float sum, float side) => sum > side && sum > 0f ? Mathf.Min(scale, side / sum) : scale;

        /// <summary>Outline clockwise from the top-left corner, with the outward normal at each point.</summary>
        private static void BuildOutline(Rect rect, Vector4 radii)
        {
            s_Outline.Clear();
            s_Normals.Clear();
            // Corner centres and the angle each arc starts at (degrees, counter-clockwise from +x), drawn clockwise
            AddCorner(new Vector2(rect.xMin + radii.x, rect.yMax - radii.x), radii.x, 180f, new Vector2(-1f, 1f));
            AddCorner(new Vector2(rect.xMax - radii.y, rect.yMax - radii.y), radii.y, 90f, new Vector2(1f, 1f));
            AddCorner(new Vector2(rect.xMax - radii.z, rect.yMin + radii.z), radii.z, 0f, new Vector2(1f, -1f));
            AddCorner(new Vector2(rect.xMin + radii.w, rect.yMin + radii.w), radii.w, 270f, new Vector2(-1f, -1f));
        }

        private static void AddCorner(Vector2 centre, float radius, float startAngle, Vector2 diagonal)
        {
            if (radius <= 0f)
            {
                // A square corner: the feather moves along the diagonal so both edges move by Feather
                s_Outline.Add(centre);
                s_Normals.Add(diagonal);
                return;
            }
            for (var i = 0; i <= ArcSegments; i++)
            {
                var angle = (startAngle - 90f * i / ArcSegments) * Mathf.Deg2Rad;
                var normal = new Vector2(Mathf.Cos(angle), Mathf.Sin(angle));
                s_Outline.Add(centre + normal * radius);
                s_Normals.Add(normal);
            }
        }
    }
}
