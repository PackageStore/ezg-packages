using System.Linq;
using UnityEditor;
using UnityEngine;
using FigCraftBridge.Editor.Utils;
using FigCraftBridge.Runtime.UI;
using Object = UnityEngine.Object;

namespace FigCraftBridge.Editor.Components
{
    /// <summary>Removes the node markers (<see cref="FigmaNodeObject"/>) the build puts on every node, once the instances are placed.</summary>
    internal static class TemporaryNodeComponents
    {
        public static void RemoveAll(FigmaImportProcessData figmaImportProcessData)
        {
            var prefabs = figmaImportProcessData.ComponentData.AllComponentPrefabs
                .Concat(figmaImportProcessData.ScreenPrefabs)
                .Concat(figmaImportProcessData.PagePrefabs);
            // Each prefab drops only its own markers, so the order of the saves does not matter and
            // their imports (a component's pulls in every screen that nests it) run once, at the end
            AssetDatabase.StartAssetEditing();
            try
            {
                foreach (var prefab in prefabs)
                    if (prefab != null) Remove(prefab);
            }
            finally
            {
                AssetDatabase.StopAssetEditing();
            }
        }

        private static void Remove(GameObject sourcePrefab)
        {
            var assetPath = AssetDatabase.GetAssetPath(sourcePrefab);
            var prefabContents = PrefabUtility.LoadPrefabContents(assetPath);
            try
            {
                var removed = false;
                // A nested instance's markers belong to its component prefab, which drops them itself
                foreach (var marker in prefabContents.GetComponentsInChildren<FigmaNodeObject>(true))
                {
                    if (PrefabUtility.IsPartOfPrefabInstance(marker)) continue;
                    Object.DestroyImmediate(marker);
                    removed = true;
                }
                if (removed) StableSave.Run(assetPath, () => PrefabUtility.SaveAsPrefabAsset(prefabContents, assetPath));
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(prefabContents);
            }
        }
    }
}
