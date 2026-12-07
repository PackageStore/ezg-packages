using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityFigmaBridge.Editor.FigmaApi;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Loads the sprite an image fill draws with. A fill that gives no Sprite leaves the Image with none, which draws a
    ///     flat box in the fill's colour (white) where the art is; the prefab is saved like that and nothing else reports
    ///     it. Each path that gives no Sprite is warned once per import, with the first node that uses it.
    /// </summary>
    internal static class FillSpriteLoad
    {
        private static readonly HashSet<string> s_Warned = new();

        /// <summary>At the start of an import, so each import warns again.</summary>
        internal static void Reset() => s_Warned.Clear();

        internal static Sprite Load(string path, Node node)
        {
            var sprite = AssetDatabase.LoadAssetAtPath<Sprite>(path);
            if (sprite != null || string.IsNullOrEmpty(path) || !s_Warned.Add(path)) return sprite;

            var reason = !File.Exists(path)
                ? "is not on disk"
                : AssetImporter.GetAtPath(path) is TextureImporter importer
                    ? $"is a {importer.textureType} texture, not a sprite"
                    : "has no texture importer";
            Debug.LogWarning($"[FigmaBridge] Image fill '{path}' {reason}: '{node?.name}' ({node?.id}) and every node that uses it " +
                             "is left without a sprite (a flat box where the art is).");
            return null;
        }
    }
}
