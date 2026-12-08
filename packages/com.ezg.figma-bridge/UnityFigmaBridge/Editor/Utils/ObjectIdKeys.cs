using System.Collections.Generic;
using System.Globalization;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Tells the plain objects (GameObjects and their components) of a prefab apart across saves by
    ///     their place, not their id: <c>/Frame#0/Text#1</c> for a GameObject (each level's name and how
    ///     many earlier sibling GameObjects share it), the same plus <c>|224#0</c> or
    ///     <c>|114:&lt;script guid&gt;#0</c> for a component (its class, script and place among the
    ///     components of that kind). A GameObject placed under an object of a component instance starts
    ///     from that object's id (<c>S&lt;id&gt;</c>). An object whose place cannot be told has no key.
    ///     Text only, so it is tested without the Editor.
    /// </summary>
    internal static class ObjectIdKeys
    {
        /// <summary>Object id -> key, for every plain object that has one.</summary>
        public static Dictionary<long, string> KeysById(PrefabDocs file)
        {
            var byId = new Dictionary<long, PrefabDocs.Doc>();
            foreach (var doc in file.Docs) byId[doc.Id] = doc;
            var transformOf = new Dictionary<long, PrefabDocs.Doc>();
            foreach (var doc in file.Docs)
                if (!doc.Stripped && IsTransform(doc.ClassId) && doc.GameObject != 0) transformOf[doc.GameObject] = doc;

            var keys = new Dictionary<long, string>();
            var visiting = new HashSet<long>();
            string GameObjectKey(PrefabDocs.Doc gameObject)
            {
                if (keys.TryGetValue(gameObject.Id, out var known)) return known;
                if (!transformOf.TryGetValue(gameObject.Id, out var transform) || !visiting.Add(gameObject.Id)) return null;
                string key = null;
                if (transform.Father == 0) key = "R";
                else if (byId.TryGetValue(transform.Father, out var father))
                {
                    if (father.Stripped) key = UnderStripped(father, gameObject, transformOf, file);
                    else if (byId.TryGetValue(father.GameObject, out var parentObject))
                    {
                        var parentKey = GameObjectKey(parentObject);
                        var occurrence = Occurrence(father.Children, transform.Id, gameObject.Name, byId);
                        if (parentKey != null && occurrence >= 0) key = $"{parentKey}/{gameObject.Name}#{occurrence}";
                    }
                }
                visiting.Remove(gameObject.Id);
                if (key != null) keys[gameObject.Id] = key;
                return key;
            }

            foreach (var doc in file.Docs)
            {
                if (doc.Stripped || doc.ClassId != 1) continue;
                var gameObjectKey = GameObjectKey(doc);
                if (gameObjectKey == null) continue;
                var seen = new Dictionary<string, int>();
                foreach (var componentId in doc.Components)
                {
                    if (!byId.TryGetValue(componentId, out var component) || component.Stripped) continue;
                    var kind = component.ScriptGuid != null
                        ? $"{component.ClassId.ToString(CultureInfo.InvariantCulture)}:{component.ScriptGuid}"
                        : component.ClassId.ToString(CultureInfo.InvariantCulture);
                    seen[kind] = seen.TryGetValue(kind, out var n) ? n + 1 : 0;
                    keys[componentId] = $"{gameObjectKey}|{kind}#{seen[kind]}";
                }
            }
            return keys;
        }

        /// <summary>Key -> object id (the inverse of <see cref="KeysById"/>).</summary>
        public static Dictionary<string, long> IdsByKey(PrefabDocs file)
        {
            var ids = new Dictionary<string, long>();
            foreach (var (id, key) in KeysById(file)) ids[key] = id;
            return ids;
        }

        private static bool IsTransform(int classId) => classId == 4 || classId == 224;

        /// <summary>How many earlier sibling GameObjects in <paramref name="siblings"/> share the name; -1 when not listed.</summary>
        private static int Occurrence(List<long> siblings, long transformId, string name, Dictionary<long, PrefabDocs.Doc> byId)
        {
            var occurrence = 0;
            foreach (var sibling in siblings)
            {
                if (sibling == transformId) return occurrence;
                if (!byId.TryGetValue(sibling, out var transform) || transform.Stripped) continue;
                if (byId.TryGetValue(transform.GameObject, out var gameObject) && gameObject.Name == name) occurrence++;
            }
            return -1;
        }

        /// <summary>
        ///     A GameObject added under an object of a component instance: keyed from that object when it is
        ///     the only one of its name there (the instance lists added objects without a stable order).
        /// </summary>
        private static string UnderStripped(PrefabDocs.Doc father, PrefabDocs.Doc gameObject,
            Dictionary<long, PrefabDocs.Doc> transformOf, PrefabDocs file)
        {
            var sameName = 0;
            foreach (var other in file.Docs)
            {
                if (other.Stripped || other.ClassId != 1 || other.Name != gameObject.Name) continue;
                if (transformOf.TryGetValue(other.Id, out var transform) && transform.Father == father.Id) sameName++;
            }
            return sameName == 1 ? $"S{father.Id.ToString(CultureInfo.InvariantCulture)}/{gameObject.Name}" : null;
        }
    }
}
