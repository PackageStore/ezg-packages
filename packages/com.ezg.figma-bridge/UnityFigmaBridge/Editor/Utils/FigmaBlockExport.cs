using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityFigmaBridge.Editor.FigmaApi;
using UnityFigmaBridge.Editor.Settings;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>One block of a screen saved as its own prefab (<see cref="UnityFigmaBridgeSettings.BlockExports"/>).</summary>
    [Serializable]
    public class FigmaBlockExportRow
    {
        [Tooltip("Tên frame màn hình (như cột FrameName của danh sách màn).\nVí dụ: Screen-BattlePrep")]
        public string ScreenName = "";

        [Tooltip("Đường dẫn tên GameObject tính từ gốc prefab màn, ngăn bằng /, mỗi đoạn có * và ?.\nVí dụ: SquadHUD/TrayHud")]
        public string NodePath = "";

        [Tooltip("Tên prefab khối. Để trống: <màn>_<đoạn cuối>.\nVí dụ: Hud-Tray")]
        public string PrefabName = "";

        [Tooltip("Tạm không xuất khối này.")]
        public bool Disabled;
    }

    /// <summary>
    ///     Saves a subtree of an imported screen prefab as a prefab of its own, so a game can ship the blocks it
    ///     places (a HUD strip, a button row, a cut-in banner) without the whole screen and its mock art. The
    ///     block keeps every nested component as a prefab instance, and its root keeps the RectTransform it had
    ///     under its parent in the screen: parented under a rect the size of that parent it lands where Figma put
    ///     it. Object ids of a block already on disk are kept (<see cref="StablePrefabSave"/>).
    /// </summary>
    public static class FigmaBlockExport
    {
        /// <summary>The block folder: <see cref="UnityFigmaBridgeSettings.BlockPrefabFolder"/>, or the assets root + /Blocks.</summary>
        public static string Folder(UnityFigmaBridgeSettings settings)
        {
            var custom = settings.BlockPrefabFolder?.Trim().Replace('\\', '/').TrimEnd('/');
            if (!string.IsNullOrEmpty(custom) && (custom == "Assets" || custom.StartsWith("Assets/"))) return custom;
            return FigmaPaths.Resolve(settings, "_", false).Root + "/Blocks";
        }

        /// <summary>The prefab path the bridge writes <paramref name="screenName"/> to, as <see cref="FigmaPaths.GetPathForScreenPrefab"/> names it.</summary>
        public static string ScreenPrefabPath(UnityFigmaBridgeSettings settings, string screenName)
        {
            var row = settings.ScreenNameOverrides?.FirstOrDefault(r => r.FrameName == screenName);
            var name = row != null && !string.IsNullOrWhiteSpace(row.PrefabName) ? row.PrefabName : screenName;
            return $"{FigmaPaths.Resolve(settings, "_", false).Screens}/{FigmaPaths.MakeValidFileName(name.Trim())}.prefab";
        }

        public static string BlockPrefabPath(UnityFigmaBridgeSettings settings, FigmaBlockExportRow row)
        {
            var name = row.PrefabName;
            if (string.IsNullOrWhiteSpace(name))
                name = $"{row.ScreenName}_{row.NodePath.Split('/').Last(s => s.Trim().Length > 0)}".Replace('*', '_').Replace('?', '_');
            return $"{Folder(settings)}/{FigmaPaths.MakeValidFileName(name.Trim())}.prefab";
        }

        /// <summary>Export every enabled row. Returns a one-line summary; each failure is also logged as a warning.</summary>
        public static string ExportAll(UnityFigmaBridgeSettings settings)
        {
            if (settings == null) return "No Figma Bridge settings asset.";
            var rows = settings.BlockExports?.Where(r => r != null && !r.Disabled).ToList() ?? new List<FigmaBlockExportRow>();
            var errors = new List<string>();
            var saved = 0;
            foreach (var row in rows)
            {
                var error = Export(settings, row);
                if (error == null) saved++;
                else errors.Add(error);
            }
            if (errors.Count > 0) Debug.LogWarning($"[FigmaBridge][Blocks] {errors.Count} block(s) not exported:\n  {string.Join("\n  ", errors)}");
            var summary = $"{saved}/{rows.Count} block(s) exported to {Folder(settings)}";
            Debug.Log($"[FigmaBridge][Blocks] {summary}");
            return errors.Count > 0 ? $"{summary}; failed: {string.Join(" | ", errors)}" : summary;
        }

        /// <summary>Export one row. Returns null when the block was saved, otherwise why it was not.</summary>
        public static string Export(UnityFigmaBridgeSettings settings, FigmaBlockExportRow row)
        {
            var label = $"{row.ScreenName}/{row.NodePath}";
            var segments = (row.NodePath ?? "").Split('/').Select(s => s.Trim()).Where(s => s.Length > 0).ToArray();
            if (string.IsNullOrWhiteSpace(row.ScreenName) || segments.Length == 0) return $"{label}: screen name and node path are both needed";
            var screenPath = ScreenPrefabPath(settings, row.ScreenName);
            var screenAsset = AssetDatabase.LoadAssetAtPath<GameObject>(screenPath);
            if (screenAsset == null) return $"{label}: no screen prefab at {screenPath} (is the screen listed and imported?)";

            var outPath = BlockPrefabPath(settings, row);
            var scene = EditorSceneManager.NewPreviewScene();
            try
            {
                var instance = (GameObject)PrefabUtility.InstantiatePrefab(screenAsset, scene);
                PrefabUtility.UnpackPrefabInstance(instance, PrefabUnpackMode.OutermostRoot, InteractionMode.AutomatedAction);
                var matches = Find(instance.transform, segments, 0).ToList();
                if (matches.Count == 0) return $"{label}: no GameObject at that path in {screenPath}";
                if (matches.Count > 1) Debug.LogWarning($"[FigmaBridge][Blocks] {label}: {matches.Count} GameObjects match, the first is exported");
                var block = matches[0].gameObject;
                if (PrefabUtility.IsPartOfPrefabInstance(block) && !PrefabUtility.IsOutermostPrefabInstanceRoot(block))
                    return $"{label}: the node is inside a component instance; export the instance itself or a frame above it";

                block.transform.SetParent(null, false);
                Directory.CreateDirectory(Path.GetDirectoryName(outPath) ?? Folder(settings));
                var prefab = StablePrefabSave.SaveAsPrefabAssetAndConnect(block, outPath, InteractionMode.AutomatedAction);
                return prefab != null ? null : $"{label}: Unity did not save {outPath}";
            }
            catch (Exception e)
            {
                return $"{label}: {e.Message}";
            }
            finally
            {
                EditorSceneManager.ClosePreviewScene(scene);
            }
        }

        private static IEnumerable<Transform> Find(Transform parent, string[] segments, int depth)
        {
            foreach (Transform child in parent)
            {
                if (!SubtreeExclusions.Matches(segments[depth], child.name, false)) continue;
                if (depth == segments.Length - 1) yield return child;
                else
                    foreach (var found in Find(child, segments, depth + 1))
                        yield return found;
            }
        }
    }
}
