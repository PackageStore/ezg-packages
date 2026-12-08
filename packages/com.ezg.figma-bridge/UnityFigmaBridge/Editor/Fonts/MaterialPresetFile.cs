using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace UnityFigmaBridge.Editor.Fonts
{
    /// <summary>
    ///     Writes a text effect material preset to its file only when it changes. Every import builds every
    ///     preset again and wrote it with <see cref="AssetDatabase.CreateAsset"/> (about 95 files a group of
    ///     8 screens), each one a new import of the material and of everything using it. A preset already on
    ///     disk with the same shader, keywords and values is used as it is; one that differs takes the new
    ///     values in place, keeping its file and guid.
    /// </summary>
    internal static class MaterialPresetFile
    {
        /// <summary>The material at <paramref name="path"/> holding <paramref name="preset"/>'s values (<paramref name="preset"/> itself for a new file).</summary>
        public static Material Save(Material preset, string path)
        {
            var existing = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (existing == null)
            {
                AssetDatabase.CreateAsset(preset, path);
                return preset;
            }

            if (!Same(existing, preset))
            {
                var name = existing.name;
                EditorUtility.CopySerialized(preset, existing);
                existing.name = name;
                EditorUtility.SetDirty(existing);
            }
            Object.DestroyImmediate(preset);
            return existing;
        }

        private static bool Same(Material a, Material b)
        {
            if (a.shader != b.shader || a.renderQueue != b.renderQueue) return false;
            if (!a.shaderKeywords.OrderBy(k => k).SequenceEqual(b.shaderKeywords.OrderBy(k => k))) return false;
            var shader = a.shader;
            for (var i = 0; i < shader.GetPropertyCount(); i++)
            {
                var id = shader.GetPropertyNameId(i);
                switch (shader.GetPropertyType(i))
                {
                    case ShaderPropertyType.Float:
                    case ShaderPropertyType.Range:
                        if (a.GetFloat(id) != b.GetFloat(id)) return false;
                        break;
                    case ShaderPropertyType.Int:
                        if (a.GetInteger(id) != b.GetInteger(id)) return false;
                        break;
                    case ShaderPropertyType.Color:
                        if (a.GetColor(id) != b.GetColor(id)) return false;
                        break;
                    case ShaderPropertyType.Vector:
                        if (a.GetVector(id) != b.GetVector(id)) return false;
                        break;
                    case ShaderPropertyType.Texture:
                        if (a.GetTexture(id) != b.GetTexture(id) || a.GetTextureOffset(id) != b.GetTextureOffset(id) ||
                            a.GetTextureScale(id) != b.GetTextureScale(id)) return false;
                        break;
                }
            }
            return true;
        }
    }
}
