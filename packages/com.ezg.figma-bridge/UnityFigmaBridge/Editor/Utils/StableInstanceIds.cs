using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Keeps the PrefabInstance ids of the components placed in every prefab an import writes, so a
    ///     screen that is not imported again keeps its overrides on a component that is.
    ///     <see cref="Begin"/> at the start of a build, <see cref="Remember"/> before each prefab is
    ///     replaced (from <see cref="StablePrefabSave"/>), <see cref="Restore"/> once every prefab is
    ///     saved, <see cref="End"/> always. Prefabs saved as binary are left as they are.
    /// </summary>
    public static class StableInstanceIds
    {
        private const string LOG_PREFIX = "[FigmaBridge][StableIds]";

        /// <summary>Asset path -> instance keys of the prefab before the import (empty for a new prefab). Null outside an import.</summary>
        private static Dictionary<string, Dictionary<string, long>> s_Before;
        private static Dictionary<string, PrefabYaml> s_Parsed;

        public static bool Active => s_Before != null;

        public static void Begin()
        {
            s_Before = new Dictionary<string, Dictionary<string, long>>();
            s_Parsed = new Dictionary<string, PrefabYaml>();
        }

        public static void End()
        {
            s_Before = null;
            s_Parsed = null;
        }

        /// <summary>Reads the instance keys of the prefab at <paramref name="assetPath"/> before its first save in this import.</summary>
        public static void Remember(string assetPath)
        {
            if (s_Before == null || string.IsNullOrEmpty(assetPath) || s_Before.ContainsKey(assetPath)) return;
            var keys = new Dictionary<string, long>();
            try
            {
                var file = ReadPath(assetPath);
                if (file != null) keys = InstanceKeys.Keys(file, ParseGuid);
            }
            catch (Exception e)
            {
                Debug.LogWarning($"{LOG_PREFIX} Could not read '{assetPath}' before saving it - its instances get new ids: {e.Message}");
            }
            s_Before[assetPath] = keys;
        }

        /// <summary>
        ///     Writes the old instance ids back into the prefabs of this import and reimports them.
        ///     Returns how many prefabs changed. All or nothing: a conflict leaves every file as saved.
        /// </summary>
        public static int Restore()
        {
            if (s_Before == null || s_Before.Count == 0) return 0;
            s_Parsed.Clear(); // what the import wrote, not what was read before it
            var maps = new Dictionary<string, Dictionary<long, long>>();
            var guidByPath = new Dictionary<string, string>();
            foreach (var (path, before) in s_Before)
            {
                var guid = AssetDatabase.AssetPathToGUID(path);
                if (string.IsNullOrEmpty(guid)) continue;
                guidByPath[path] = guid;
                var after = ParseGuid(guid);
                if (after == null) continue;
                var map = InstanceKeys.MatchInstances(before, after, ParseGuid);
                if (map.Count > 0) maps[guid] = map;
            }
            if (maps.Count == 0) return 0;

            var remap = new InstanceIdRemap(ParseGuid, maps);
            var pending = new List<(string path, string temp)>();
            try
            {
                foreach (var (path, guid) in guidByPath)
                {
                    if (ParseGuid(guid) == null) continue;
                    var text = remap.Rewrite(guid, File.ReadAllText(path));
                    if (text == null) continue;
                    var temp = path + ".stableids.tmp";
                    File.WriteAllText(temp, text);
                    pending.Add((path, temp));
                }
            }
            catch (Exception e)
            {
                foreach (var (_, temp) in pending) File.Delete(temp);
                Debug.LogWarning($"{LOG_PREFIX} Instance ids not restored, the prefabs keep the ids of this save: {e.Message}");
                return 0;
            }

            foreach (var (path, temp) in pending) File.Replace(temp, path, null);
            AssetDatabase.StartAssetEditing();
            try
            {
                foreach (var (path, _) in pending) AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceUpdate);
            }
            finally
            {
                AssetDatabase.StopAssetEditing();
            }

            var instances = 0;
            foreach (var map in maps.Values) instances += map.Count;
            Debug.Log($"{LOG_PREFIX} Kept the ids of {instances} component instance(s): {pending.Count} prefab(s) rewritten " +
                      "so overrides in prefabs not imported this time still find their objects");
            return pending.Count;
        }

        private static PrefabYaml ParseGuid(string guid)
        {
            if (s_Parsed == null || string.IsNullOrEmpty(guid)) return null;
            if (s_Parsed.TryGetValue(guid, out var file)) return file;
            var path = AssetDatabase.GUIDToAssetPath(guid);
            file = string.IsNullOrEmpty(path) ? null : ReadPath(path);
            s_Parsed[guid] = file;
            return file;
        }

        private static PrefabYaml ReadPath(string path)
        {
            if (!path.EndsWith(".prefab", StringComparison.OrdinalIgnoreCase) || !File.Exists(path)) return null;
            var text = File.ReadAllText(path);
            return PrefabYaml.IsText(text) ? PrefabYaml.Parse(text) : null;
        }
    }
}
