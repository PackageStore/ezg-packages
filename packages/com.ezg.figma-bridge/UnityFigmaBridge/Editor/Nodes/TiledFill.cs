using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using UnityFigmaBridge.Editor.FigmaApi;
using UnityFigmaBridge.Runtime.UI;

namespace UnityFigmaBridge.Editor.Nodes
{
    /// <summary>
    ///     A TILE image fill (and a PATTERN fill's tiles) as Figma lays it: tiles of the image's pixels times
    ///     the fill's <c>scalingFactor</c>, from the node's top-left corner, inside the node's corner radii.
    ///     The Image was tiled at the image's own size (a cloud pattern at x1.35 came out at x1) from the
    ///     bottom-left corner (the cut row at the top, across the frame's border), and a rounded node with
    ///     such a fill was rendered by Figma at its design size and stretched with the node (a 30.5 px
    ///     stripe of a progress bar widened with every longer bar). <see cref="DrawsLocally"/> keeps a
    ///     rounded node with nothing but one tiled image fill out of the server renders, and
    ///     <see cref="FigmaTiledFill"/> draws its tiles and corners at any size.
    /// </summary>
    public static class TiledFill
    {
        /// <summary>
        ///     A childless rectangle-like node whose only visible paint is one TILE image fill, without stroke
        ///     or effect: Unity draws it (tiles and rounded corners) at any size, no render needed.
        /// </summary>
        public static bool DrawsLocally(Node node)
        {
            if (node == null || (node.children != null && node.children.Length > 0)) return false;
            if (node.type != NodeType.RECTANGLE && node.type != NodeType.FRAME && node.type != NodeType.COMPONENT && node.type != NodeType.INSTANCE)
                return false;
            if (node.strokes != null && node.strokeWeight > 0f && node.strokes.Any(p => p != null && p.visible)) return false;
            if (node.effects != null && node.effects.Any(e => e != null && e.visible)) return false;
            var fills = node.fills?.Where(p => p != null && p.visible && !FigmaDataUtils.IsShaderPaint(p)).ToList();
            return fills != null && fills.Count == 1 && fills[0].type == Paint.PaintType.IMAGE &&
                   fills[0].scaleMode == Paint.ScaleMode.TILE && !string.IsNullOrEmpty(fills[0].imageRef);
        }

        /// <summary>One tile in design units: the image's source pixels (before any max texture size) times the fill's scaling factor.</summary>
        public static Vector2 TileSize(Sprite sprite, Paint fill)
        {
            var size = sprite.rect.size;
            if (AssetImporter.GetAtPath(AssetDatabase.GetAssetPath(sprite)) is TextureImporter importer)
            {
                importer.GetSourceTextureWidthAndHeight(out var width, out var height);
                if (width > 0 && height > 0) size = new Vector2(width, height);
            }
            var scale = fill.scalingFactor > 0f ? fill.scalingFactor : 1f;
            return size * scale;
        }

        /// <summary>Adds (or updates) the mesh effect that lays the tiles from the top-left corner inside the corner radii.</summary>
        public static void Apply(GameObject nodeGameObject, Image image, Node node, Vector2 tile)
        {
            if (image == null || tile.x <= 0f || tile.y <= 0f) return;
            var effect = nodeGameObject.GetComponent<FigmaTiledFill>();
            if (effect == null) effect = nodeGameObject.AddComponent<FigmaTiledFill>();
            effect.enabled = true;
            effect.tileSize = tile;
            effect.cornerRadii = CornerRadii(node);
        }

        /// <summary>Switches the effect off where the node no longer has a tiled fill (removed, or off in a prefab instance).</summary>
        public static void Remove(GameObject nodeGameObject)
        {
            var effect = nodeGameObject.GetComponent<FigmaTiledFill>();
            if (effect == null) return;
            if (PrefabUtility.IsPartOfPrefabInstance(effect)) effect.enabled = false;
            else Object.DestroyImmediate(effect);
        }

        /// <summary>Top-left, top-right, bottom-right, bottom-left, as Figma lists rectangleCornerRadii.</summary>
        private static Vector4 CornerRadii(Node node)
        {
            var radii = node.rectangleCornerRadii;
            if (radii != null && radii.Length == 4) return new Vector4(radii[0], radii[1], radii[2], radii[3]);
            var radius = Mathf.Max(0f, node.cornerRadius);
            return new Vector4(radius, radius, radius, radius);
        }
    }
}
