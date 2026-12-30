using System;
using System.Linq;
using UnityEditor;
using UnityEngine;
using FigCraftBridge.Editor.Nodes;
using FigCraftBridge.Editor.Utils;

namespace FigCraftBridge.Editor
{
    /// <summary>What an import does to the prefabs once they are built: linear alpha, component instance ids.</summary>
    public static partial class FigCraftBridgeImporter
    {
        /// <summary>Fits translucent layers and soft textures to a Linear project's blending.</summary>
        private static void CompensateLinearAlpha(FigmaImportProcessData figmaBridgeProcessData)
        {
            if (!s_FigCraftBridgeSettings.CompensateLinearAlpha || !LinearAlphaCompensation.IsNeeded) return;
            FigmaImportTimer.Begin("Linear alpha textures");
            var screenPaths = figmaBridgeProcessData.ScreenPrefabs.Where(prefab => prefab != null)
                .Select(AssetDatabase.GetAssetPath).ToList();
            var prefabPaths = figmaBridgeProcessData.ComponentData.AllComponentPrefabs
                .Concat(figmaBridgeProcessData.PagePrefabs).Concat(figmaBridgeProcessData.ScreenPrefabs)
                .Where(prefab => prefab != null).Select(AssetDatabase.GetAssetPath).Distinct().ToList();
            var (textures, images) = LinearAlphaTextures.Apply(screenPaths, prefabPaths);
            FigmaImportTimer.SetDetail("Linear alpha textures", $"{textures} soft texture(s), {images} image(s) repointed; {LinearAlphaTextures.LastTiming}");

            FigmaImportTimer.Begin("Linear alpha compensation");
            var corrected = 0;
            foreach (var screenPrefab in figmaBridgeProcessData.ScreenPrefabs)
                corrected += LinearAlphaCompensation.Apply(AssetDatabase.GetAssetPath(screenPrefab));
            FigmaImportTimer.SetDetail("Linear alpha compensation",
                $"{corrected} layer(s) in {figmaBridgeProcessData.ScreenPrefabs.Count} screen(s)");

            FigmaImportTimer.Begin("Linear alpha textures per use");
            var (useCopies, useImages) = LinearAlphaTextures.ApplyPerUse(screenPaths);
            FigmaImportTimer.SetDetail("Linear alpha textures per use", $"{useCopies} copies, {useImages} image(s); {LinearAlphaTextures.LastTiming}");
        }

        /// <summary>
        ///     Writes back the PrefabInstance ids the components placed in the prefabs of this import had
        ///     before it (<see cref="StableInstanceIds"/>), so prefabs not imported this time keep their overrides.
        /// </summary>
        private static void KeepInstanceIds()
        {
            FigmaImportTimer.Begin("Keep component instance ids");
            try
            {
                StableInstanceIds.Restore();
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[FigCraftBridge] Component instance ids not kept, the prefabs keep the ids of this save: {e}");
            }
            finally
            {
                StableInstanceIds.End();
            }
        }
    }
}
