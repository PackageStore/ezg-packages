using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Gives the component instances of re-saved prefabs back the PrefabInstance ids they had
    ///     before the import, and rewrites every id derived from them, in the prefabs of the import.
    ///
    ///     An import saves a component with placeholders and then places the nested components as new
    ///     instances, so each PrefabInstance got a new random id on every import, and with it every
    ///     object of that instance (<c>(instance ^ source) &amp; Mask</c>). A screen that was not imported
    ///     again kept overrides on the old ids: re-importing one screen lost the titles and card texts
    ///     of the others. An instance is matched across the two saves by its key
    ///     (<see cref="InstanceKeys"/>); everything here is text, so it is tested without the Editor.
    /// </summary>
    internal sealed class InstanceIdRemap
    {
        private readonly Func<string, PrefabYaml> m_FileByGuid;
        private readonly Dictionary<string, Dictionary<long, long>> m_InstanceMaps;
        private readonly Dictionary<(string, long), long> m_Remapped = new();
        private readonly Dictionary<(string, long), bool> m_Known = new();

        /// <param name="fileByGuid">Parsed prefab of an asset guid as the import left it, null when not a text prefab.</param>
        /// <param name="instanceMaps">Per prefab guid: new PrefabInstance id -> id before the import.</param>
        public InstanceIdRemap(Func<string, PrefabYaml> fileByGuid, Dictionary<string, Dictionary<long, long>> instanceMaps)
        {
            m_FileByGuid = fileByGuid;
            m_InstanceMaps = instanceMaps;
        }

        public long RemapInstance(string guid, long instanceId) =>
            m_InstanceMaps.TryGetValue(guid, out var map) && map.TryGetValue(instanceId, out var old) ? old : instanceId;

        /// <summary>The id an object of the prefab <paramref name="guid"/> has once its instances got their old ids back.</summary>
        public long Remap(string guid, long id)
        {
            if (guid == null || !m_InstanceMaps.ContainsKey(guid) && !DependsOnRemapped(guid, 0)) return id;
            if (m_Remapped.TryGetValue((guid, id), out var cached)) return cached;
            var result = id;
            var file = m_FileByGuid(guid);
            if (file != null && !file.Instances.ContainsKey(id))
            {
                foreach (var instance in file.Instances.Values)
                {
                    var inSource = (id ^ instance.Id) & PrefabYaml.Mask;
                    if (instance.SourceGuid == null || !Known(instance.SourceGuid, inSource, 0)) continue;
                    result = (RemapInstance(guid, instance.Id) ^ Remap(instance.SourceGuid, inSource)) & PrefabYaml.Mask;
                    break;
                }
            }
            else if (file != null) result = RemapInstance(guid, id);
            m_Remapped[(guid, id)] = result;
            return result;
        }

        /// <summary>True when <paramref name="id"/> names an object of the prefab, its own or one of a placed component.</summary>
        private bool Known(string guid, long id, int depth)
        {
            if (depth > 8) return false;
            if (m_Known.TryGetValue((guid, id), out var known)) return known;
            var file = m_FileByGuid(guid);
            known = file != null && file.Anchors.Contains(id);
            if (file != null && !known)
                foreach (var instance in file.Instances.Values)
                    if (instance.SourceGuid != null && Known(instance.SourceGuid, (id ^ instance.Id) & PrefabYaml.Mask, depth + 1))
                    {
                        known = true;
                        break;
                    }
            m_Known[(guid, id)] = known;
            return known;
        }

        private readonly Dictionary<string, bool> m_Depends = new();

        /// <summary>True when the prefab places, at any depth, a component whose instance ids change.</summary>
        private bool DependsOnRemapped(string guid, int depth)
        {
            if (depth > 8) return false;
            if (m_Depends.TryGetValue(guid, out var depends)) return depends;
            m_Depends[guid] = false;
            var file = m_FileByGuid(guid);
            if (file != null)
                foreach (var instance in file.Instances.Values)
                {
                    if (instance.SourceGuid == null) continue;
                    if (m_InstanceMaps.TryGetValue(instance.SourceGuid, out var map) && map.Count > 0
                        || DependsOnRemapped(instance.SourceGuid, depth + 1))
                    {
                        depends = true;
                        break;
                    }
                }
            m_Depends[guid] = depends;
            return depends;
        }

        /// <summary>
        ///     The text of the prefab <paramref name="guid"/> with remapped ids, or null when nothing
        ///     changes. Throws when two objects would end up with one id.
        /// </summary>
        public string Rewrite(string guid, string text)
        {
            var lines = text.Split('\n');
            var local = LocalIds(guid, lines);
            var anchors = new HashSet<long>();
            var changed = false;
            var output = new StringBuilder(text.Length);
            for (var i = 0; i < lines.Length; i++)
            {
                var line = lines[i];
                var header = PrefabYaml.Header.Match(line);
                if (header.Success)
                {
                    var id = long.Parse(header.Groups[2].Value, CultureInfo.InvariantCulture);
                    var newId = local.TryGetValue(id, out var mapped) ? mapped : id;
                    if (!anchors.Add(newId)) throw new InvalidOperationException($"two objects would share id {newId}");
                    if (newId != id) line = line.Substring(0, header.Groups[2].Index) + newId.ToString(CultureInfo.InvariantCulture) +
                                            line.Substring(header.Groups[2].Index + header.Groups[2].Length);
                }
                else if (line.Contains("{fileID: "))
                    line = PrefabYaml.Reference.Replace(line, m => RewriteReference(m, local));

                changed |= !ReferenceEquals(line, lines[i]) && line != lines[i];
                output.Append(line);
                if (i < lines.Length - 1) output.Append('\n');
            }
            return changed ? output.ToString() : null;
        }

        private string RewriteReference(System.Text.RegularExpressions.Match match, Dictionary<long, long> local)
        {
            var id = long.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture);
            if (id == 0) return match.Value;
            long newId;
            if (!match.Groups[2].Success) newId = local.TryGetValue(id, out var mapped) ? mapped : id;
            else newId = Remap(match.Groups[2].Value, id);
            if (newId == id) return match.Value;
            return match.Groups[2].Success
                ? $"{{fileID: {newId}, guid: {match.Groups[2].Value}, type: {match.Groups[3].Value}}}"
                : $"{{fileID: {newId}}}";
        }

        /// <summary>Old -> new id of every object of this file that moves: its instances and their written objects.</summary>
        private Dictionary<long, long> LocalIds(string guid, string[] lines)
        {
            var local = new Dictionary<long, long>();
            long id = 0, instance = 0, source = 0;
            string sourceGuid = null;
            var isInstance = false;
            void Close()
            {
                if (isInstance) local[id] = RemapInstance(guid, id);
                else if (instance != 0 && sourceGuid != null && ((instance ^ source) & PrefabYaml.Mask) == id)
                    local[id] = (RemapInstance(guid, instance) ^ Remap(sourceGuid, source)) & PrefabYaml.Mask;
            }
            foreach (var line in lines)
            {
                var header = PrefabYaml.Header.Match(line);
                if (header.Success)
                {
                    if (id != 0) Close();
                    id = long.Parse(header.Groups[2].Value, CultureInfo.InvariantCulture);
                    isInstance = header.Groups[1].Value == "1001";
                    instance = source = 0;
                    sourceGuid = null;
                }
                else if (line.StartsWith("  m_PrefabInstance: ")) instance = PrefabYaml.FirstId(line);
                else if (line.StartsWith("  m_CorrespondingSourceObject: "))
                {
                    var reference = PrefabYaml.Reference.Match(line);
                    if (!reference.Success || !reference.Groups[2].Success) continue;
                    source = long.Parse(reference.Groups[1].Value, CultureInfo.InvariantCulture);
                    sourceGuid = reference.Groups[2].Value;
                }
            }
            if (id != 0) Close();
            foreach (var key in new List<long>(local.Keys))
                if (local[key] == key) local.Remove(key);
            return local;
        }
    }
}
