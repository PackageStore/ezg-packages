using System;
using System.Collections.Generic;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Tells the component instances of a prefab apart across two saves: the same key in the
    ///     prefab before and after an import is the same instance (see <see cref="InstanceIdRemap"/>).
    /// </summary>
    internal static class InstanceKeys
    {
        /// <summary>
        ///     <c>parent|name|component guid|n</c> for every instance: the transform it is placed under
        ///     (a plain object, whose id the save keeps), its name, its component, and how many earlier
        ///     siblings share those. An instance whose place cannot be told has no key.
        /// </summary>
        public static Dictionary<string, long> Keys(PrefabYaml file, Func<string, PrefabYaml> fileByGuid)
        {
            var named = new Dictionary<long, string>();
            foreach (var instance in file.Instances.Values)
                named[instance.Id] = $"{instance.Parent}|{InstanceName(instance, fileByGuid)}|{instance.SourceGuid}";

            var keys = new Dictionary<string, long>();
            var groupSizes = new Dictionary<string, int>();
            foreach (var group in named.Values) groupSizes[group] = groupSizes.TryGetValue(group, out var n) ? n + 1 : 1;

            foreach (var instance in file.Instances.Values)
            {
                var group = named[instance.Id];
                var ordinal = groupSizes[group] == 1 ? 0 : SiblingOrdinal(file, instance, group, named);
                if (ordinal >= 0) keys[$"{group}|{ordinal}"] = instance.Id;
            }
            return keys;
        }

        private static string InstanceName(PrefabYaml.Instance instance, Func<string, PrefabYaml> fileByGuid)
        {
            var source = instance.SourceGuid != null ? fileByGuid(instance.SourceGuid) : null;
            var sourceRoot = source?.RootGameObject ?? 0;
            foreach (var (target, value) in instance.Names)
                if (target == sourceRoot) return value;
            if (sourceRoot == 0 && instance.Names.Count == 1) return instance.Names[0].value;
            return source != null && source.GameObjectNames.TryGetValue(sourceRoot, out var name) ? name : "?";
        }

        /// <summary>Place among the siblings of the same group, or -1 when the parent's child list does not show it.</summary>
        private static int SiblingOrdinal(PrefabYaml file, PrefabYaml.Instance instance, string group, Dictionary<long, string> named)
        {
            if (!file.Children.TryGetValue(instance.Parent, out var children)) return -1;
            var ordinal = 0;
            foreach (var child in children)
            {
                if (!file.StrippedInstance.TryGetValue(child, out var owner) || named[owner] != group) continue;
                if (owner == instance.Id) return ordinal;
                ordinal++;
            }
            return -1;
        }

        /// <summary>New -> old PrefabInstance ids for the instances found under the same key in both saves.</summary>
        public static Dictionary<long, long> MatchInstances(Dictionary<string, long> oldKeys, PrefabYaml newFile,
            Func<string, PrefabYaml> fileByGuid)
        {
            var map = new Dictionary<long, long>();
            if (oldKeys == null || oldKeys.Count == 0) return map;
            var taken = new HashSet<long>();
            foreach (var (key, newId) in Keys(newFile, fileByGuid))
            {
                if (!oldKeys.TryGetValue(key, out var oldId) || oldId == newId) continue;
                // An id the new save already gives another object stays where it is
                if (newFile.Anchors.Contains(oldId) || !taken.Add(oldId)) continue;
                map[newId] = oldId;
            }
            return map;
        }
    }
}
