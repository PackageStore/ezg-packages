using System;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Every save the import makes of a prefab that is already on disk goes through <see cref="Run"/>:
    ///     the save and a rewrite of the file Unity just wrote, inside one asset-editing block, so Unity
    ///     imports only the rewritten file. The rewrite makes the file depend only on what the import
    ///     builds and on the file before it, never on the random ids Unity draws for new objects:
    ///     new plain objects (<see cref="StableObjectIds"/>), component instances
    ///     (<see cref="StableInstanceIds.KeepInstanceIds"/>), new objects under an instance's objects,
    ///     then the order Unity writes in (<see cref="PrefabDocs"/>).
    ///     Importing the same screens again then writes, at every step, the files of the previous
    ///     import, so Unity finds every artifact it needs already made instead of adding a new set to
    ///     Library/Artifacts (about 2 GB for 8 screens up to 0.8.41).
    ///
    ///     A new prefab (no file yet) is saved as before: Unity has to import it once to know it. Two
    ///     EditorPrefs turn the rewrite off without a new version: <see cref="PREF_ENABLED"/> for every save,
    ///     <see cref="PREF_CONNECTED"/> only for the saves that connect the built tree to the prefab
    ///     (<see cref="StablePrefabSave"/>; those objects follow the rewrite when Unity imports it).
    /// </summary>
    public static class StableSave
    {
        public const string PREF_ENABLED = "UnityFigmaBridge.StableSave";
        public const string PREF_CONNECTED = "UnityFigmaBridge.StableSave.Connected";
        private const string LOG_PREFIX = "[FigmaBridge][StableSave]";

        public static bool Enabled => EditorPrefs.GetBool(PREF_ENABLED, true);

        /// <summary>Files rewritten since the domain loaded (for the import's memory line and tests).</summary>
        public static int Rewritten { get; private set; }

        /// <summary>
        ///     Runs <paramref name="save"/>, a save of the prefab at <paramref name="assetPath"/>, and
        ///     makes the file it writes independent of Unity's random ids before Unity imports it.
        ///     <paramref name="connected"/>: the save connects a built tree to the prefab
        ///     (SaveAsPrefabAssetAndConnect). On any doubt the file stays as Unity saved it.
        /// </summary>
        public static void Run(string assetPath, Action save, bool connected = false)
        {
            if (!Enabled || connected && !EditorPrefs.GetBool(PREF_CONNECTED, true) || string.IsNullOrEmpty(assetPath) ||
                !assetPath.EndsWith(".prefab", StringComparison.OrdinalIgnoreCase) || !File.Exists(assetPath))
            {
                save();
                return;
            }

            string before;
            try
            {
                before = File.ReadAllText(assetPath);
            }
            catch (Exception)
            {
                save();
                return;
            }
            if (!PrefabYaml.IsText(before))
            {
                save();
                return;
            }

            StableInstanceIds.Remember(assetPath);
            AssetDatabase.StartAssetEditing();
            try
            {
                save();
                Stabilize(assetPath, before);
            }
            finally
            {
                AssetDatabase.StopAssetEditing();
            }
        }

        /// <summary>Rewrites the file just saved at <paramref name="assetPath"/>; <paramref name="before"/> is the file before the save.</summary>
        private static void Stabilize(string assetPath, string before)
        {
            var temp = assetPath + ".stablesave.tmp";
            try
            {
                if (!File.Exists(assetPath)) return;
                var saved = File.ReadAllText(assetPath);
                if (!PrefabYaml.IsText(saved)) return;
                var guid = AssetDatabase.AssetPathToGUID(assetPath);
                if (string.IsNullOrEmpty(guid)) return;

                // Plain objects first (instances are keyed by the object they sit under), then the
                // instances, then the objects placed under an instance's objects, whose ids follow it
                var importKeys = StableInstanceIds.ImportObjectKeys(assetPath);
                var text = StableObjectIds.Rewrite(guid, saved, before, importKeys) ?? saved;
                text = StableInstanceIds.KeepInstanceIds(assetPath, guid, text, before) ?? text;
                text = StableObjectIds.Rewrite(guid, text, before, importKeys) ?? text;
                text = PrefabDocs.Sorted(text);
                if (text == saved) return;

                File.WriteAllText(temp, text);
                File.Replace(temp, assetPath, null);
                // Queued until the block ends: the prefab in memory takes the ids of the file
                AssetDatabase.ImportAsset(assetPath, ImportAssetOptions.ForceUpdate);
                Rewritten++;
            }
            catch (Exception e)
            {
                if (File.Exists(temp)) File.Delete(temp);
                Debug.LogWarning($"{LOG_PREFIX} '{assetPath}' keeps the ids Unity gave it in this save: {e.Message}");
            }
        }
    }
}
