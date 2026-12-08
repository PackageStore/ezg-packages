using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityFigmaBridge.Editor.FigmaApi;
using UnityFigmaBridge.Editor.Settings;
using UnityFigmaBridge.Editor.Utils;

namespace UnityFigmaBridge.Editor.Verify
{
    /// <summary>
    ///     Visual Check of several screen prefabs on one read of the cached document. A check per
    ///     screen read the whole document again each time (a 280 MB file is gigabytes once parsed):
    ///     109 screens in a row grew the Editor by the garbage of 109 documents.
    /// </summary>
    public static partial class FigmaVisualCheck
    {
        /// <summary>Asset paths of every prefab selected in the Project window.</summary>
        public static List<string> SelectedPrefabPaths() =>
            Selection.objects.Select(AssetDatabase.GetAssetPath)
                .Where(path => !string.IsNullOrEmpty(path) && path.EndsWith(".prefab"))
                .Distinct()
                .ToList();

        /// <summary>
        ///     <see cref="Run(string,float,float,bool)"/> for each prefab, reading the document once.
        ///     A prefab that cannot be checked is reported in the log and left out of the result.
        /// </summary>
        public static List<Report> RunAll(IEnumerable<string> screenPrefabPaths, float passScore = DefaultPassScore,
            float textPassScore = DefaultTextPassScore, bool refreshReference = false)
        {
            var wanted = new HashSet<string>(screenPrefabPaths);
            var frames = FindFrames(wanted);
            var reports = new List<Report>();
            try
            {
                foreach (var path in wanted)
                {
                    if (!frames.TryGetValue(path, out var frame))
                    {
                        Debug.LogWarning($"[FigmaVisualCheck] {path}: no frame of the cached document writes this prefab");
                        continue;
                    }
                    try
                    {
                        reports.Add(Run(path, frame, passScore, textPassScore, refreshReference));
                    }
                    catch (Exception e)
                    {
                        Debug.LogWarning($"[FigmaVisualCheck] {path}: {e.Message}");
                    }
                }
            }
            finally
            {
                foreach (var frame in frames.Values) ImportMemory.ReleaseTree(frame);
                ImportMemory.Collect("after the visual check", unloadAssets: false);
            }
            return reports;
        }

        /// <summary>The frames of the cached document that write <paramref name="paths"/>; the rest of the document is released.</summary>
        private static Dictionary<string, Node> FindFrames(HashSet<string> paths)
        {
            var document = FigmaApiUtils.LoadCachedDocument(false);
            if (document == null) throw new InvalidOperationException("No cached Figma document - run Sync Document once");
            var settings = UnityFigmaBridgeSettingsProvider.FindUnityBridgeSettingsAsset();
            SubtreeExclusions.Apply(document, settings, false);
            FigmaPaths.Configure(settings, document.name);
            var frames = new Dictionary<string, Node>();
            foreach (var screenNode in FigmaDataUtils.GetScreenNodes(document, settings.ScreensPageName))
            {
                var path = FigmaPaths.GetPathForScreenPrefab(screenNode, 0);
                if (path != null && paths.Contains(path) && !frames.ContainsKey(path)) frames[path] = screenNode;
            }
            // Only the frames are read from here on; the rest of the document goes now
            ImportMemory.ReleaseDocument(document, frames.Values.ToArray());
            return frames;
        }
    }
}
