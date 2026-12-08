using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Gives the objects a save just created in a prefab the ids they had before, or ids that follow
    ///     from their place, instead of the random ids Unity drew for them.
    ///
    ///     Unity keeps the id of an object it matches by name when it replaces a prefab, and draws a random
    ///     id for every other one: the temporary node markers on every node, the placeholders of nested
    ///     components, a stroke ring added after the build. Each import wrote those objects (and every
    ///     override another prefab holds on them) with new random ids, so no file an import wrote, and no
    ///     artifact Unity made of it, was ever the same as in the previous import of the same screens.
    ///     An object whose id is new in this save (not in the file before it) takes, by its key
    ///     (<see cref="ObjectIdKeys"/>): the id the object at that place had before this save, else before
    ///     the import, else a hash of the prefab guid and the key. Ids Unity kept are not touched, nor
    ///     PrefabInstance and stripped objects (<see cref="StableInstanceIds"/>). Text only.
    /// </summary>
    internal static class StableObjectIds
    {
        /// <summary>
        ///     <paramref name="saved"/> with the new objects' ids replaced, or null when nothing changes.
        /// </summary>
        /// <param name="before">The file before this save, null for a new prefab.</param>
        /// <param name="importKeys">Key -> id of the prefab before the import, null when not known.</param>
        public static string Rewrite(string guid, string saved, string before, Dictionary<string, long> importKeys)
        {
            var file = PrefabDocs.Parse(saved);
            var beforeIds = new HashSet<long>();
            Dictionary<string, long> beforeKeys = null;
            if (before != null && PrefabYaml.IsText(before))
            {
                var beforeFile = PrefabDocs.Parse(before);
                foreach (var doc in beforeFile.Docs) beforeIds.Add(doc.Id);
                beforeKeys = ObjectIdKeys.IdsByKey(beforeFile);
            }

            var keysById = ObjectIdKeys.KeysById(file);
            var taken = new HashSet<long>();
            var fresh = new List<(string key, long id)>();
            foreach (var doc in file.Docs)
            {
                taken.Add(doc.Id);
                if (doc.Stripped || doc.ClassId == 1001 || beforeIds.Contains(doc.Id)) continue;
                if (keysById.TryGetValue(doc.Id, out var key)) fresh.Add((key, doc.Id));
            }
            if (fresh.Count == 0) return null;
            // Taken in key order, never in the order of the random ids
            fresh.Sort((a, b) => string.CompareOrdinal(a.key, b.key));

            var map = new Dictionary<long, long>();
            foreach (var (key, id) in fresh)
            {
                // Its own id is free for it: a second pass over the file keeps what the first gave
                taken.Remove(id);
                long target;
                if (beforeKeys != null && beforeKeys.TryGetValue(key, out var old) && !taken.Contains(old)) target = old;
                else if (importKeys != null && importKeys.TryGetValue(key, out old) && !taken.Contains(old)) target = old;
                else target = Hash(guid, key, taken);
                taken.Add(target);
                if (target != id) map[id] = target;
            }
            return map.Count > 0 ? Apply(file, map) : null;
        }

        /// <summary>A positive id from the prefab guid and <paramref name="key"/> that is not in <paramref name="taken"/>.</summary>
        public static long Hash(string guid, string key, HashSet<long> taken)
        {
            for (var salt = 0; ; salt++)
            {
                const ulong offset = 14695981039346656037UL, prime = 1099511628211UL;
                var hash = offset;
                foreach (var b in Encoding.UTF8.GetBytes($"{guid}\n{key}\n{salt.ToString(CultureInfo.InvariantCulture)}"))
                {
                    hash ^= b;
                    hash *= prime;
                }
                var id = (long)(hash & PrefabYaml.Mask);
                if (id != 0 && !taken.Contains(id)) return id;
            }
        }

        /// <summary>The file with each document id and each local reference in <paramref name="map"/> replaced.</summary>
        private static string Apply(PrefabDocs file, Dictionary<long, long> map)
        {
            foreach (var doc in file.Docs)
            {
                var text = PrefabYaml.Reference.Replace(doc.Text, match =>
                {
                    if (match.Groups[2].Success) return match.Value;
                    var id = long.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture);
                    return map.TryGetValue(id, out var newId) ? $"{{fileID: {newId.ToString(CultureInfo.InvariantCulture)}}}" : match.Value;
                });
                if (map.TryGetValue(doc.Id, out var docId))
                {
                    var header = PrefabYaml.Header.Match(text);
                    text = text.Substring(0, header.Groups[2].Index) + docId.ToString(CultureInfo.InvariantCulture) +
                           text.Substring(header.Groups[2].Index + header.Groups[2].Length);
                    doc.Id = docId;
                }
                doc.Text = text;
            }
            return file.Join();
        }
    }
}
