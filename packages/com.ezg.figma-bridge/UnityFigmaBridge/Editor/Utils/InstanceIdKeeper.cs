using System;
using System.Collections.Generic;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Gives every component instance of a prefab just saved the id that follows from its key
    ///     (<see cref="InstanceKeys"/>), whatever id Unity gave it in this save: the id that key had before
    ///     the import, else in the file before this save, else a hash of the prefab guid and the key.
    ///     Unity draws a new id for each instance a save places, and when it replaces a prefab holding
    ///     several instances of one name it may hand their old ids around between them; either way the
    ///     file, and every prefab nesting it, came out different on each import of the same screens.
    ///
    ///     An instance placed under an object of another instance is keyed by that object's id, which
    ///     follows the outer instance's id: instances are settled level by level, outer ones first.
    ///     Instances without a key keep their id. Text only, so it is tested without the Editor.
    /// </summary>
    internal static class InstanceIdKeeper
    {
        private const int MaxLevels = 8;

        /// <summary>
        ///     <paramref name="text"/> with its instance ids settled, or null when nothing changes.
        ///     Throws when two objects would share an id (the caller then keeps the file as saved).
        /// </summary>
        /// <param name="fileByGuid">Another prefab as it is on disk now, null when not a text prefab.</param>
        /// <param name="importKeys">Key -> id of the instances before the import, null when not known.</param>
        /// <param name="before">The file before this save, null for a new prefab.</param>
        public static string Keep(string guid, string text, Func<string, PrefabYaml> fileByGuid,
            Dictionary<string, long> importKeys, PrefabYaml before)
        {
            var beforeKeys = before != null ? InstanceKeys.Keys(before, g => g == guid ? before : fileByGuid(g)) : null;
            var settled = new HashSet<long>();
            var current = text;
            var changed = false;
            for (var level = 0; level < MaxLevels; level++)
            {
                var after = PrefabYaml.Parse(current);
                if (after.Instances.Count == 0) break;
                PrefabYaml Current(string g) => g == guid ? after : fileByGuid(g);

                var keyed = new List<KeyValuePair<string, long>>(InstanceKeys.Keys(after, Current));
                keyed.Sort((a, b) => string.CompareOrdinal(a.Key, b.Key));
                var ready = new List<KeyValuePair<string, long>>();
                foreach (var entry in keyed)
                    if (!settled.Contains(entry.Value) && IsReady(after, entry.Value, settled)) ready.Add(entry);
                if (ready.Count == 0) break;

                // Ids of this level: the preferred id of each key; the others are free to be hashed into
                var target = new Dictionary<long, long>();
                var claimed = new HashSet<long>();
                foreach (var (key, id) in ready)
                {
                    if (!Preferred(key, importKeys, beforeKeys, out var preferred) || !claimed.Add(preferred)) continue;
                    target[id] = preferred;
                }
                var taken = new HashSet<long>(after.Anchors);
                taken.UnionWith(claimed);
                foreach (var (key, id) in ready)
                {
                    if (target.ContainsKey(id)) continue;
                    var hashed = StableObjectIds.Hash(guid, "PrefabInstance|" + key, taken);
                    taken.Add(hashed);
                    target[id] = hashed;
                }

                var map = new Dictionary<long, long>();
                foreach (var (id, newId) in target)
                {
                    settled.Add(newId);
                    if (newId != id) map[id] = newId;
                }
                // An instance of a later level holding an id handed out here moves aside until its level;
                // one with no key keeps its id, so it must not be one handed out
                var keyOf = new Dictionary<long, string>();
                foreach (var (key, id) in keyed) keyOf[id] = key;
                foreach (var id in after.Instances.Keys)
                {
                    if (target.ContainsKey(id) || !claimed.Contains(id)) continue;
                    if (!keyOf.TryGetValue(id, out var key))
                        throw new InvalidOperationException($"instance {id} has no key and its id goes to another instance");
                    var aside = StableObjectIds.Hash(guid, "PrefabInstance-aside|" + key, taken);
                    taken.Add(aside);
                    map[id] = aside;
                }
                if (map.Count == 0) continue;

                current = new InstanceIdRemap(Current, new Dictionary<string, Dictionary<long, long>> { [guid] = map })
                    .Rewrite(guid, current) ?? current;
                changed = true;
            }
            return changed ? current : null;
        }

        private static bool Preferred(string key, Dictionary<string, long> importKeys, Dictionary<string, long> beforeKeys, out long id)
        {
            if (importKeys != null && importKeys.TryGetValue(key, out id)) return true;
            if (beforeKeys != null && beforeKeys.TryGetValue(key, out id)) return true;
            id = 0;
            return false;
        }

        /// <summary>Under a plain object, or under an object of an instance already settled.</summary>
        private static bool IsReady(PrefabYaml file, long instanceId, HashSet<long> settled)
        {
            var parent = file.Instances[instanceId].Parent;
            return !file.StrippedInstance.TryGetValue(parent, out var owner) || settled.Contains(owner);
        }
    }
}
