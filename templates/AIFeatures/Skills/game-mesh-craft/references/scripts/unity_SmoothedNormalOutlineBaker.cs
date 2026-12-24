// SmoothedNormalOutlineBaker.cs
// What it does: a Unity AssetPostprocessor that, at model import, bakes the averaged normal of all
//   vertices at the same position into tangent.xyz. An inverted-hull outline on a flat-shaded mesh
//   breaks at split normals; an outline pass that reads the tangent stays continuous. The tangent is
//   GPU-skinned with the bones, so it also works on skinned meshes.
//   Opt-in per model with a marker in ModelImporter.userData (it survives later reimports):
//   - [SmoothedNormalsToTangent]                 bake every mesh of the model;
//   - [SmoothedNormalsToTangent:meshA|meshB]     bake only the listed meshes (for files that also hold
//                                                 meshes that use a normal map).
//   WARNING: the mesh's own tangents are overwritten; meshes that use a normal map or anisotropic
//   specular will light wrong. Bake only toon meshes that use neither.
// Inputs:  select model assets, then menu Tools/3D/Outline/...; or call SetBakeEnabled / EnableBakeForMeshes.
// Outputs: imported meshes with smoothed normals in tangents; the outline shader must read tangent.xyz.
// Tool:    Unity 6000.x (URP), editor only.
// Origin:  an artist-built tool, redacted.
//          Comments translated to English.
#if UNITY_EDITOR
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace ArtTools.Editor
{
    public class SmoothedNormalOutlineBaker : AssetPostprocessor
    {
        #region Fields

        public const string MARKER = "[SmoothedNormalsToTangent]";

        // Marker for a mesh list: MARKER_LIST_PREFIX + "name1|name2" + "]".
        private const string MARKER_LIST_PREFIX = "[SmoothedNormalsToTangent:";
        private const char MESH_NAME_SEPARATOR = '|';

        // Quantise vertex positions to group coincident vertices (weld tolerance = 1 / POSITION_QUANTIZE).
        private const float POSITION_QUANTIZE = 10000f;

        #endregion

        #region Import Hook

        private void OnPostprocessModel(GameObject root)
        {
            if (assetImporter == null || !TryParseMarker(assetImporter.userData, out var meshFilter, out _)) return;

            var processed = new HashSet<Mesh>();

            foreach (var filter in root.GetComponentsInChildren<MeshFilter>(true))
            {
                BakeIfListed(filter.sharedMesh, meshFilter, processed);
            }

            foreach (var skinnedRenderer in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                BakeIfListed(skinnedRenderer.sharedMesh, meshFilter, processed);
            }
        }

        #endregion

        #region Menu

        [MenuItem("Tools/3D/Outline/Enable smoothed-normal bake (selected models)")]
        private static void EnableForSelection()
        {
            ToggleForSelection(true);
        }

        [MenuItem("Tools/3D/Outline/Disable smoothed-normal bake (selected models)")]
        private static void DisableForSelection()
        {
            ToggleForSelection(false);
        }

        [MenuItem("Tools/3D/Outline/Enable smoothed-normal bake (selected models)", true)]
        [MenuItem("Tools/3D/Outline/Disable smoothed-normal bake (selected models)", true)]
        private static bool ValidateSelection()
        {
            foreach (var obj in Selection.objects)
            {
                if (AssetImporter.GetAtPath(AssetDatabase.GetAssetPath(obj)) is ModelImporter) return true;
            }

            return false;
        }

        private static void ToggleForSelection(bool enable)
        {
            foreach (var obj in Selection.objects)
            {
                var path = AssetDatabase.GetAssetPath(obj);
                SetBakeEnabled(path, enable);
            }
        }

        #endregion

        #region Public

        /// <summary>
        ///     Turns the bake on or off for EVERY mesh of one model asset, then reimports (off also removes a list marker).
        ///     Returns false when the path is not a model.
        /// </summary>
        public static bool SetBakeEnabled(string assetPath, bool enable)
        {
            if (AssetImporter.GetAtPath(assetPath) is not ModelImporter importer) return false;

            var hasMarker = TryParseMarker(importer.userData, out var meshFilter, out var markerText);
            if (enable == hasMarker && meshFilter == null) return true;

            var userData = hasMarker ? importer.userData.Replace(markerText, string.Empty) : importer.userData;
            importer.userData = enable ? userData + MARKER : userData;

            importer.SaveAndReimport();
            Debug.Log($"[SmoothedNormalOutlineBaker] {(enable ? "Enabled" : "Disabled")} bake: {assetPath}");
            return true;
        }

        /// <summary>
        ///     Adds <paramref name="meshNames"/> to the model's list of baked meshes and reimports (only when the list
        ///     changes). A model that already bakes every mesh stays as it is. Returns false when the path is not a model.
        /// </summary>
        public static bool EnableBakeForMeshes(string assetPath, IEnumerable<string> meshNames)
        {
            if (AssetImporter.GetAtPath(assetPath) is not ModelImporter importer) return false;

            var hasMarker = TryParseMarker(importer.userData, out var meshFilter, out var markerText);
            if (hasMarker && meshFilter == null) return true;

            var names = meshFilter != null ? new SortedSet<string>(meshFilter) : new SortedSet<string>();
            var changed = false;
            foreach (var name in meshNames)
            {
                if (!string.IsNullOrEmpty(name) && names.Add(name)) changed = true;
            }

            if (!changed) return true;

            var userData = hasMarker ? importer.userData.Replace(markerText, string.Empty) : importer.userData;
            importer.userData = userData + MARKER_LIST_PREFIX + string.Join(MESH_NAME_SEPARATOR.ToString(), names) + "]";

            importer.SaveAndReimport();
            Debug.Log($"[SmoothedNormalOutlineBaker] Bake {names.Count} meshes: {assetPath}");
            return true;
        }

        /// <summary>Whether mesh <paramref name="meshName"/> of model <paramref name="assetPath"/> is baked.</summary>
        public static bool IsMeshBaked(string assetPath, string meshName)
        {
            if (AssetImporter.GetAtPath(assetPath) is not ModelImporter importer) return false;
            if (!TryParseMarker(importer.userData, out var meshFilter, out _)) return false;
            return meshFilter == null || meshFilter.Contains(meshName);
        }

        #endregion

        #region Private

        /// <summary>
        ///     Reads the marker in userData. <paramref name="meshFilter"/> = null means bake every mesh;
        ///     <paramref name="markerText"/> is the whole marker text (to remove or replace it).
        /// </summary>
        private static bool TryParseMarker(string userData, out HashSet<string> meshFilter, out string markerText)
        {
            meshFilter = null;
            markerText = null;
            if (string.IsNullOrEmpty(userData)) return false;

            var listStart = userData.IndexOf(MARKER_LIST_PREFIX, System.StringComparison.Ordinal);
            if (listStart >= 0)
            {
                var listEnd = userData.IndexOf(']', listStart);
                if (listEnd < 0) return false;

                markerText = userData.Substring(listStart, listEnd - listStart + 1);
                var list = userData.Substring(listStart + MARKER_LIST_PREFIX.Length, listEnd - listStart - MARKER_LIST_PREFIX.Length);
                meshFilter = new HashSet<string>(list.Split(new[] { MESH_NAME_SEPARATOR }, System.StringSplitOptions.RemoveEmptyEntries));
                return true;
            }

            if (!userData.Contains(MARKER)) return false;

            markerText = MARKER;
            return true;
        }

        private static void BakeIfListed(Mesh mesh, HashSet<string> meshFilter, HashSet<Mesh> processed)
        {
            if (mesh == null) return;
            if (meshFilter != null && !meshFilter.Contains(mesh.name)) return;
            BakeIntoTangents(mesh, processed);
        }

        private static void BakeIntoTangents(Mesh mesh, HashSet<Mesh> processed)
        {
            if (mesh == null || !processed.Add(mesh)) return;

            var vertices = mesh.vertices;
            var normals = mesh.normals;
            if (normals == null || normals.Length != vertices.Length) return;

            // Pass 1: sum normals per quantised position.
            var accumulated = new Dictionary<Vector3Int, Vector3>(vertices.Length);
            for (var i = 0; i < vertices.Length; i++)
            {
                var key = QuantizePosition(vertices[i]);
                accumulated.TryGetValue(key, out var sum);
                accumulated[key] = sum + normals[i];
            }

            // Pass 2: write the averaged normal into the tangent (w stays 1: no normal map on toon assets).
            var tangents = new Vector4[vertices.Length];
            for (var i = 0; i < vertices.Length; i++)
            {
                var smoothed = accumulated[QuantizePosition(vertices[i])];
                smoothed = smoothed.sqrMagnitude > 1e-12f ? smoothed.normalized : normals[i];
                tangents[i] = new Vector4(smoothed.x, smoothed.y, smoothed.z, 1f);
            }

            mesh.tangents = tangents;
        }

        private static Vector3Int QuantizePosition(Vector3 position)
        {
            return new Vector3Int(
                Mathf.RoundToInt(position.x * POSITION_QUANTIZE),
                Mathf.RoundToInt(position.y * POSITION_QUANTIZE),
                Mathf.RoundToInt(position.z * POSITION_QUANTIZE));
        }

        #endregion
    }
}
#endif
