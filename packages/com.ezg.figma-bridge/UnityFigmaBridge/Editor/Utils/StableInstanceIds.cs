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
    ///     replaced (from <see cref="StablePrefabSave"/> and <see cref="StableSave"/>), <see cref="KeepInstanceIds"/>
    ///     right after each save (from <see cref="StableSave"/>), <see cref="Restore"/> once every prefab is
    ///     saved, <see cref="End"/> always. Prefabs saved as binary are left as they are.
    /// </summary>
    public static class StableInstanceIds
    {
        private const string LOG_PREFIX = "[FigmaBridge][StableIds]";

        /// <summary>Asset path -> instance keys of the prefab before the import (empty for a new prefab). Null outside an import.</summary>
        private static Dictionary<string, Dictionary<string, long>> s_Before;
        /// <summary>Asset path -> object keys of the prefab before the import (<see cref="ObjectIdKeys"/>).</summary>
        private static Dictionary<string, Dictionary<string, long>> s_BeforeObjects;
        private static Dictionary<string, PrefabYaml> s_Parsed;
        /// <summary>Guid -> prefab as last read from disk during the import, with the file's time and size (<see cref="KeepInstanceIds"/>).</summary>
        private static Dictionary<string, ((long, long) stamp, PrefabYaml file)> s_Current;

        public static bool Active => s_Before != null;

        public static void Begin()
        {
            s_Before = new Dictionary<string, Dictionary<string, long>>();
            s_BeforeObjects = new Dictionary<string, Dictionary<string, long>>();
            s_Parsed = new Dictionary<string, PrefabYaml>();
            s_Current = new Dictionary<string, ((long, long), PrefabYaml)>();
        }

        public static void End()
        {
            s_Before = null;
            s_BeforeObjects = null;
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
                var text = ReadText(assetPath);
                if (text != null)
                {
                    keys = InstanceKeys.Keys(PrefabYaml.Parse(text), ParseGuid);
                    s_BeforeObjects[assetPath] = ObjectIdKeys.IdsByKey(PrefabDocs.Parse(text));
                }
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
                    // Written in the order Unity writes, not in the order of the ids before the rewrite
                    text = PrefabDocs.Sorted(text);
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

        /// <summary>Key -> object id of the prefab at <paramref name="assetPath"/> before the import, null when not read.</summary>
        internal static Dictionary<string, long> ImportObjectKeys(string assetPath) =>
            s_BeforeObjects != null && assetPath != null && s_BeforeObjects.TryGetValue(assetPath, out var keys) ? keys : null;

        /// <summary>
        ///     <paramref name="text"/> (the prefab at <paramref name="assetPath"/> just saved, before Unity
        ///     imports it) with the ids of its component instances settled by <see cref="InstanceIdKeeper"/>:
        ///     the id each key had before the import, else in <paramref name="before"/> (the file before this
        ///     save), else a hash; every id derived from them follows. Null when nothing changes. Throws when
        ///     two objects would share an id. Up to 0.8.41 an instance not met before the import kept its
        ///     random id, and instances of one name could trade ids.
        /// </summary>
        internal static string KeepInstanceIds(string assetPath, string guid, string text, string before)
        {
            var importKeys = s_Before != null && assetPath != null && s_Before.TryGetValue(assetPath, out var keys) ? keys : null;
            var beforeFile = before != null && PrefabYaml.IsText(before) ? PrefabYaml.Parse(before) : null;
            // Nested components as they are on disk now (already given their ids back), never the
            // cache of what was read before the import
            return InstanceIdKeeper.Keep(guid, text, ReadCurrent, importKeys, beforeFile);
        }

        /// <summary>A prefab as it is on disk now, parsed once per write (time + size of the file).</summary>
        private static PrefabYaml ReadCurrent(string guid)
        {
            if (string.IsNullOrEmpty(guid)) return null;
            var path = AssetDatabase.GUIDToAssetPath(guid);
            if (string.IsNullOrEmpty(path) || !File.Exists(path)) return null;
            if (s_Current == null) return ReadPath(path);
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
            var text = ReadText(path);
            return text != null ? PrefabYaml.Parse(text) : null;
        }

        /// <summary>The text of a prefab saved as text, null otherwise.</summary>
        private static string ReadText(string path)
        {
            if (!path.EndsWith(".prefab", StringComparison.OrdinalIgnoreCase) || !File.Exists(path)) return null;
            var text = File.ReadAllText(path);
            return PrefabYaml.IsText(text) ? text : null;
        }
    }
}
