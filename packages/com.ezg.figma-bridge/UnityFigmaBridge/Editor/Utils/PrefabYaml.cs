using System.Collections.Generic;
using System.Globalization;
using System.Text.RegularExpressions;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     What <see cref="StableInstanceIds"/> needs from a prefab saved as text: the object ids, the
    ///     component instances placed in it (PrefabInstance) with their parent and name, the objects of
    ///     those instances written in the file (stripped), and the child order of each transform.
    ///     Read line by line from the YAML Unity writes; nothing else of the file is kept.
    /// </summary>
    internal sealed class PrefabYaml
    {
        /// <summary>
        ///     An object inside a component instance has the id
        ///     <c>(PrefabInstance id ^ id in the component) &amp; Mask</c> in the prefab that places it.
        /// </summary>
        internal const long Mask = 0x7FFFFFFFFFFFFFFF;

        internal static readonly Regex Header = new(@"^--- !u!(\d+) &(-?\d+)( stripped)?", RegexOptions.Compiled);
        internal static readonly Regex Reference =
            new(@"\{fileID: (-?\d+)(?:, guid: ([0-9a-f]{32}), type: (-?\d+))?\}", RegexOptions.Compiled);

        internal sealed class Instance
        {
            public long Id;
            /// <summary>Transform the instance root sits under (0 for the root of a variant).</summary>
            public long Parent;
            public string SourceGuid;
            /// <summary>Every <c>m_Name</c> override: target id in the component, raw YAML value.</summary>
            public readonly List<(long target, string value)> Names = new();
        }

        /// <summary>Every object id in the file, the stripped ones included.</summary>
        public readonly HashSet<long> Anchors = new();
        public readonly Dictionary<long, Instance> Instances = new();
        /// <summary>Stripped object id (an object of a placed component) -> its PrefabInstance id.</summary>
        public readonly Dictionary<long, long> StrippedInstance = new();
        /// <summary>Transform id -> its children in sibling order.</summary>
        public readonly Dictionary<long, List<long>> Children = new();
        public readonly Dictionary<long, long> TransformGameObject = new();
        public readonly Dictionary<long, string> GameObjectNames = new();
        /// <summary>GameObject at the root of the prefab, 0 when the root belongs to a variant base.</summary>
        public long RootGameObject;

        private const int CLASS_GAME_OBJECT = 1;
        private const int CLASS_TRANSFORM = 4;
        private const int CLASS_RECT_TRANSFORM = 224;
        private const int CLASS_PREFAB_INSTANCE = 1001;

        public static bool IsText(string text) => text != null && text.StartsWith("%YAML");

        public static PrefabYaml Parse(string text)
        {
            var file = new PrefabYaml();
            var classId = 0;
            long id = 0;
            var stripped = false;
            var inChildren = false;
            long rootTransform = 0;
            Instance instance = null;
            long lastTarget = 0;
            var nameOverride = false;

            foreach (var line in text.Split('\n'))
            {
                var header = Header.Match(line);
                if (header.Success)
                {
                    classId = int.Parse(header.Groups[1].Value, CultureInfo.InvariantCulture);
                    id = long.Parse(header.Groups[2].Value, CultureInfo.InvariantCulture);
                    stripped = header.Groups[3].Success;
                    file.Anchors.Add(id);
                    inChildren = false;
                    nameOverride = false;
                    instance = classId == CLASS_PREFAB_INSTANCE ? new Instance { Id = id } : null;
                    if (instance != null) file.Instances[id] = instance;
                    continue;
                }

                var trimmed = line.TrimEnd('\r');
                if (inChildren)
                {
                    if (trimmed.StartsWith("  - {fileID: "))
                    {
                        file.Children[id].Add(FirstId(trimmed));
                        continue;
                    }
                    inChildren = false;
                }

                if (stripped)
                {
                    if (trimmed.StartsWith("  m_PrefabInstance: ")) file.StrippedInstance[id] = FirstId(trimmed);
                    continue;
                }

                switch (classId)
                {
                    case CLASS_GAME_OBJECT when trimmed.StartsWith("  m_Name: "):
                        file.GameObjectNames[id] = trimmed.Substring("  m_Name: ".Length);
                        break;
                    case CLASS_TRANSFORM or CLASS_RECT_TRANSFORM:
                        if (trimmed.StartsWith("  m_GameObject: ")) file.TransformGameObject[id] = FirstId(trimmed);
                        else if (trimmed.StartsWith("  m_Father: ") && FirstId(trimmed) == 0) rootTransform = id;
                        else if (trimmed.StartsWith("  m_Children:"))
                        {
                            file.Children[id] = new List<long>();
                            inChildren = !trimmed.EndsWith("[]");
                        }
                        break;
                    case CLASS_PREFAB_INSTANCE when instance != null:
                        ReadInstanceLine(trimmed.TrimStart(), instance, ref lastTarget, ref nameOverride);
                        break;
                }
            }

            if (rootTransform != 0) file.TransformGameObject.TryGetValue(rootTransform, out file.RootGameObject);
            return file;
        }

        private static void ReadInstanceLine(string line, Instance instance, ref long lastTarget, ref bool nameOverride)
        {
            if (line.StartsWith("m_TransformParent: ")) instance.Parent = FirstId(line);
            else if (line.StartsWith("- target: ")) lastTarget = FirstId(line);
            else if (line.StartsWith("propertyPath: ")) nameOverride = line == "propertyPath: m_Name";
            else if (nameOverride && line.StartsWith("value:"))
            {
                instance.Names.Add((lastTarget, line.Substring("value:".Length).Trim()));
                nameOverride = false;
            }
            else if (line.StartsWith("m_SourcePrefab: "))
            {
                var reference = Reference.Match(line);
                if (reference.Success && reference.Groups[2].Success) instance.SourceGuid = reference.Groups[2].Value;
            }
        }

        internal static long FirstId(string line)
        {
            var reference = Reference.Match(line);
            return reference.Success ? long.Parse(reference.Groups[1].Value, CultureInfo.InvariantCulture) : 0;
        }
    }
}
