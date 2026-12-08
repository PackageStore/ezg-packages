using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     A prefab saved as text, split into its YAML documents (one per object), with the fields
    ///     <see cref="ObjectIdKeys"/> and <see cref="StableObjectIds"/> read, and the order Unity writes
    ///     them in (<see cref="SortUnityOrder"/>). Text only, so it is tested without the Editor.
    /// </summary>
    internal sealed class PrefabDocs
    {
        internal sealed class Doc
        {
            public int ClassId;
            public long Id;
            public bool Stripped;
            /// <summary>The document from its header line to the next header, end of line included.</summary>
            public string Text;
            public long GameObject;
            public long PrefabInstance;
            public long Father;
            public long TransformParent;
            public string Name;
            public string ScriptGuid;
            public readonly List<long> Children = new();
            public readonly List<long> Components = new();
        }

        public string Prelude = "";
        public readonly List<Doc> Docs = new();

        public static PrefabDocs Parse(string text)
        {
            var file = new PrefabDocs();
            var start = 0;
            Doc doc = null;
            var docStart = 0;
            var list = 0; // 1 = m_Children, 2 = m_Component
            while (start < text.Length)
            {
                var end = text.IndexOf('\n', start);
                var next = end < 0 ? text.Length : end + 1;
                var line = text.Substring(start, (end < 0 ? text.Length : end) - start).TrimEnd('\r');
                var header = PrefabYaml.Header.Match(line);
                if (header.Success)
                {
                    if (doc != null) doc.Text = text.Substring(docStart, start - docStart);
                    else file.Prelude = text.Substring(0, start);
                    doc = new Doc
                    {
                        ClassId = int.Parse(header.Groups[1].Value, CultureInfo.InvariantCulture),
                        Id = long.Parse(header.Groups[2].Value, CultureInfo.InvariantCulture),
                        Stripped = header.Groups[3].Success
                    };
                    file.Docs.Add(doc);
                    docStart = start;
                    list = 0;
                }
                else if (doc != null) ReadLine(doc, line, ref list);
                start = next;
            }
            if (doc != null) doc.Text = text.Substring(docStart);
            else file.Prelude = text;
            return file;
        }

        private static void ReadLine(Doc doc, string line, ref int list)
        {
            if (list == 1 && line.StartsWith("  - {fileID: ")) { doc.Children.Add(PrefabYaml.FirstId(line)); return; }
            if (list == 2 && line.StartsWith("  - component: ")) { doc.Components.Add(PrefabYaml.FirstId(line)); return; }
            list = 0;
            if (line.StartsWith("  m_GameObject: ")) doc.GameObject = PrefabYaml.FirstId(line);
            else if (line.StartsWith("  m_PrefabInstance: ")) doc.PrefabInstance = PrefabYaml.FirstId(line);
            else if (line.StartsWith("  m_Father: ")) doc.Father = PrefabYaml.FirstId(line);
            else if (line.StartsWith("    m_TransformParent: ")) doc.TransformParent = PrefabYaml.FirstId(line);
            else if (line.StartsWith("  m_Children:")) list = line.EndsWith("[]") ? 0 : 1;
            else if (line.StartsWith("  m_Component:")) list = line.EndsWith("[]") ? 0 : 2;
            else if (doc.ClassId == 1 && line.StartsWith("  m_Name: ")) doc.Name = line.Substring("  m_Name: ".Length);
            else if (line.StartsWith("  m_Script: "))
            {
                var reference = PrefabYaml.Reference.Match(line);
                if (reference.Success && reference.Groups[2].Success) doc.ScriptGuid = reference.Groups[2].Value;
            }
        }

        public string Join()
        {
            var output = new StringBuilder(Prelude);
            foreach (var doc in Docs) output.Append(doc.Text);
            return output.ToString();
        }

        /// <summary>
        ///     The order Unity writes a prefab in: each plain GameObject by id, followed by its components
        ///     in its component list; then each PrefabInstance by id, followed by its stripped objects by id,
        ///     each stripped GameObject followed by the components added to it. Anything else keeps its
        ///     place at the end. A file that does not end each document with a line break is left as it is.
        /// </summary>
        public void SortUnityOrder()
        {
            foreach (var doc in Docs)
                if (!doc.Text.EndsWith("\n")) return;

            var plain = new Dictionary<long, Doc>();
            var strippedOf = new Dictionary<long, List<Doc>>();
            var addedTo = new Dictionary<long, List<Doc>>();
            foreach (var doc in Docs)
            {
                if (doc.Stripped) Add(strippedOf, doc.PrefabInstance, doc);
                else plain[doc.Id] = doc;
            }
            foreach (var doc in Docs)
                if (!doc.Stripped && doc.ClassId != 1 && doc.ClassId != 1001 && doc.GameObject != 0 && !plain.ContainsKey(doc.GameObject))
                    Add(addedTo, doc.GameObject, doc);

            var ordered = new List<Doc>(Docs.Count);
            var used = new HashSet<Doc>();
            void Emit(Doc doc)
            {
                if (used.Add(doc)) ordered.Add(doc);
            }

            foreach (var gameObject in ById(Docs.FindAll(d => d.ClassId == 1 && !d.Stripped)))
            {
                Emit(gameObject);
                foreach (var component in gameObject.Components)
                    if (plain.TryGetValue(component, out var doc)) Emit(doc);
            }
            foreach (var instance in ById(Docs.FindAll(d => d.ClassId == 1001 && !d.Stripped)))
            {
                Emit(instance);
                if (!strippedOf.TryGetValue(instance.Id, out var stripped)) continue;
                foreach (var doc in ById(stripped))
                {
                    Emit(doc);
                    if (addedTo.TryGetValue(doc.Id, out var added))
                        foreach (var component in ById(added)) Emit(component);
                }
            }
            foreach (var doc in Docs) Emit(doc);
            Docs.Clear();
            Docs.AddRange(ordered);
        }

        private static List<Doc> ById(List<Doc> docs)
        {
            var sorted = new List<Doc>(docs);
            sorted.Sort((a, b) => a.Id.CompareTo(b.Id));
            return sorted;
        }

        private static void Add(Dictionary<long, List<Doc>> map, long key, Doc doc)
        {
            if (!map.TryGetValue(key, out var list)) map[key] = list = new List<Doc>();
            list.Add(doc);
        }

        private static readonly System.Text.RegularExpressions.Regex IdToken =
            new(@"(?<=^--- !u!\d+ &)-?\d+|(?<=\{fileID: )-?\d+", System.Text.RegularExpressions.RegexOptions.Compiled | System.Text.RegularExpressions.RegexOptions.Multiline);

        /// <summary>
        ///     True when <paramref name="a"/> and <paramref name="b"/> hold the same documents once every object
        ///     id is blanked, in any order, and the same number of distinct ids (no two objects merged into one).
        ///     The check <see cref="StableSave"/> makes before writing a rewrite.
        /// </summary>
        public static bool SameButIds(string a, string b)
        {
            List<string> Blank(string text, HashSet<string> ids)
            {
                var docs = new List<string>();
                foreach (var doc in Parse(text).Docs)
                    docs.Add(IdToken.Replace(doc.Text, m =>
                    {
                        ids.Add(m.Value);
                        return "#";
                    }));
                docs.Sort(string.CompareOrdinal);
                return docs;
            }
            var idsA = new HashSet<string>();
            var idsB = new HashSet<string>();
            var docsA = Blank(a, idsA);
            var docsB = Blank(b, idsB);
            if (docsA.Count != docsB.Count || idsA.Count != idsB.Count) return false;
            for (var i = 0; i < docsA.Count; i++)
                if (docsA[i] != docsB[i]) return false;
            return true;
        }

        /// <summary>The text of a prefab in the order Unity writes it.</summary>
        public static string Sorted(string text)
        {
            var file = Parse(text);
            file.SortUnityOrder();
            return file.Join();
        }
    }
}
