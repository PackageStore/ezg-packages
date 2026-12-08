using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityFigmaBridge.Editor.Utils;
using UnityFigmaBridge.Runtime.UI;
using Object = UnityEngine.Object;

namespace UnityFigmaBridge.Editor.Components
{
    /// <summary>
    ///     Removes the node markers (<see cref="FigmaNodeObject"/>) the build puts on every node, once the
    ///     instances are placed. Every component comes before the prefabs that place it (the order of
    ///     their nesting), so an instance meets a component that has no marker left: nothing is removed
    ///     on the instance side, and the override the placement set on the marker of the instance root
    ///     (its node id) now targets nothing and is dropped with the other unused overrides. Up to
    ///     0.8.41 the prefabs went in document order: a prefab placed before its component was cleaned
    ///     kept a removed-component entry and a node id override on markers its component no longer
    ///     had, under ids drawn anew on every import (128 of 132 prefabs that differed between two
    ///     imports of the same 8 screens).
    /// </summary>
    internal static class TemporaryNodeComponents
    {
        public static void RemoveAll(FigmaImportProcessData figmaImportProcessData)
        {
            var prefabs = new List<GameObject>(figmaImportProcessData.ComponentData.AllComponentPrefabs);
            prefabs.AddRange(figmaImportProcessData.ScreenPrefabs);
            prefabs.AddRange(figmaImportProcessData.PagePrefabs);
            var unused = 0;
            foreach (var prefab in NestedFirst(prefabs)) unused += Remove(prefab);
            if (unused > 0) Debug.Log($"[FigmaBridge] Dropped {unused} instance override(s) on node markers no longer in their component");
        }

        /// <summary>
        ///     <paramref name="prefabs"/> (duplicates and missing ones left out) ordered so that every prefab
        ///     comes after the prefabs of the list it nests, by the nesting Unity records for each file. A
        ///     cycle keeps the order it is met in.
        /// </summary>
        internal static List<GameObject> NestedFirst(List<GameObject> prefabs)
        {
            var byPath = new Dictionary<string, GameObject>();
            foreach (var prefab in prefabs)
            {
                if (prefab == null) continue;
                var path = AssetDatabase.GetAssetPath(prefab);
                if (!string.IsNullOrEmpty(path) && !byPath.ContainsKey(path)) byPath[path] = prefab;
            }

            var ordered = new List<GameObject>(byPath.Count);
            var visited = new HashSet<string>();
            void Visit(string path)
            {
                if (!visited.Add(path)) return;
                foreach (var dependency in AssetDatabase.GetDependencies(path, false))
                    if (dependency != path && byPath.ContainsKey(dependency)) Visit(dependency);
                ordered.Add(byPath[path]);
            }
            foreach (var path in byPath.Keys.ToList()) Visit(path);
            return ordered;
        }

        /// <summary>Removes the markers of one prefab and the unused overrides of its instances; returns how many overrides went.</summary>
        private static int Remove(GameObject sourcePrefab)
        {
            var assetPath = AssetDatabase.GetAssetPath(sourcePrefab);
            var prefabContents = PrefabUtility.LoadPrefabContents(assetPath);
            try
            {
                var markers = prefabContents.GetComponentsInChildren<FigmaNodeObject>(true);
                foreach (var marker in markers) Object.DestroyImmediate(marker);

                var instanceRoots = new List<GameObject>();
                foreach (var transform in prefabContents.GetComponentsInChildren<Transform>(true))
                    if (PrefabUtility.IsOutermostPrefabInstanceRoot(transform.gameObject)) instanceRoots.Add(transform.gameObject);
                var overridesBefore = CountOverrides(instanceRoots);
                if (instanceRoots.Count > 0) PrefabUtility.RemoveUnusedOverrides(instanceRoots.ToArray(), InteractionMode.AutomatedAction);
                var unused = overridesBefore - CountOverrides(instanceRoots);

                // Save only when something changed: a save that changes nothing still imports the prefab
                // and every prefab nesting it again
                if (markers.Length > 0 || unused > 0)
                    StableSave.Run(assetPath, () => PrefabUtility.SaveAsPrefabAsset(prefabContents, assetPath));
                return unused;
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(prefabContents);
                UnityEventRegistry.PruneIfGrown();
            }
        }

        private static int CountOverrides(List<GameObject> instanceRoots)
        {
            var count = 0;
            foreach (var root in instanceRoots)
            {
                if (root == null) continue;
                count += PrefabUtility.GetPropertyModifications(root)?.Length ?? 0;
                count += PrefabUtility.GetRemovedComponents(root).Count;
            }
            return count;
        }
    }
}
