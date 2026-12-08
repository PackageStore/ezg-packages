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
        /// <summary>Guid -> prefab as last read from disk during the import, with the file's time and size (<see cref="SaveKeepingIds"/>).</summary>
        private static Dictionary<string, ((long, long) stamp, PrefabYaml file)> s_Current;

        public static bool Active => s_Before != null;

        public static void Begin()
        {
            s_Before = new Dictionary<string, Dictionary<string, long>>();
            s_Parsed = new Dictionary<string, PrefabYaml>();
            s_Current = new Dictionary<string, ((long, long), PrefabYaml)>();
        }

        public static void End()
        {
            s_Before = null;
            s_Parsed = null;
            s_Current = null;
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

        /// <summary>
        ///     Runs <paramref name="save"/> (a save of the prefab at <paramref name="assetPath"/> that
        ///     places component instances) and gives those instances their old ids before Unity imports
        ///     the file, so the prefab is imported once, with the ids it keeps, instead of once with new
        ///     random ids and again when <see cref="Restore"/> rewrites it. Every import of a prefab is a
        ///     new artifact for it and for every prefab nesting it, and an artifact keyed by random ids
        ///     is never met again, so each re-import of the same screens wrote a new set (+2 GB for 8
        ///     screens). Only this prefab's file is written inside the asset-editing block and nothing
        ///     reads it there, so a component is still imported before the next prefab places it.
        ///     Instances of nested components whose ids are not back yet are left to <see cref="Restore"/>,
        ///     which composes with this. Outside an import it is just <paramref name="save"/>.
        /// </summary>
        public static void SaveKeepingIds(string assetPath, Action save)
        {
            if (s_Before == null || !s_Before.TryGetValue(assetPath ?? "", out var before) || before.Count == 0)
            {
                save();
                return;
            }
            AssetDatabase.StartAssetEditing();
            try
            {
                save();
                RestoreOne(assetPath, before);
            }
            finally
            {
                AssetDatabase.StopAssetEditing();
            }
        }

        /// <summary>Rewrites the instance ids of one prefab just saved; the file stays as saved on any doubt.</summary>
        private static void RestoreOne(string assetPath, Dictionary<string, long> before)
        {
            var temp = assetPath + ".stableids.tmp";
            try
            {
                var guid = AssetDatabase.AssetPathToGUID(assetPath);
                if (string.IsNullOrEmpty(guid) || !File.Exists(assetPath)) return;
                var text = File.ReadAllText(assetPath);
                if (!PrefabYaml.IsText(text)) return;
                var after = PrefabYaml.Parse(text);
                // Nested components as they are on disk now (already given their ids back), this prefab
                // as just saved; never the cache of what was read before the import
                PrefabYaml Current(string g) => g == guid ? after : ReadCurrent(g);
                var map = InstanceKeys.MatchInstances(before, after, Current);
                if (map.Count == 0) return;
                var remap = new InstanceIdRemap(Current, new Dictionary<string, Dictionary<long, long>> { [guid] = map });
                var rewritten = remap.Rewrite(guid, text);
                if (rewritten == null) return;
                File.WriteAllText(temp, rewritten);
                File.Replace(temp, assetPath, null);
            }
            catch (Exception e)
            {
                if (File.Exists(temp)) File.Delete(temp);
                Debug.LogWarning($"{LOG_PREFIX} '{assetPath}' keeps the ids of this save until the end of the import: {e.Message}");
            }
        }

        /// <summary>A prefab as it is on disk now, parsed once per write (time + size of the file).</summary>
        private static PrefabYaml ReadCurrent(string guid)
        {
            if (s_Current == null || string.IsNullOrEmpty(guid)) return null;
            var path = AssetDatabase.GUIDToAssetPath(guid);
            if (string.IsNullOrEmpty(path) || !File.Exists(path)) return null;
            var info = new FileInfo(path);
            var stamp = (info.LastWriteTimeUtc.Ticks, info.Length);
            if (s_Current.TryGetValue(guid, out var cached) && cached.stamp == stamp) return cached.file;
            var file = ReadPath(path);
            s_Current[guid] = (stamp, file);
            return file;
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
