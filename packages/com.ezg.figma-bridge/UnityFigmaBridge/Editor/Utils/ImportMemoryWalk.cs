using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.Serialization;
using System.Text;
using UnityFigmaBridge.Editor.FigmaApi;
using Object = UnityEngine.Object;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Finds what keeps document data alive after an import. Walks every managed reference from the
    ///     static fields of every loaded assembly and from every ScriptableObject / MonoBehaviour the
    ///     Editor holds, counts the objects reached by type, and writes the reference path from a root
    ///     to the first nodes, documents and import records it reaches. A clean Editor reaches none: any
    ///     path in the report is a leak to cut. Slow (a minute on a large Editor); call it on demand or
    ///     set the environment variable <c>FIGMA_BRIDGE_MEMWALK=1</c> to run it after every Sync.
    /// </summary>
    public static class ImportMemoryWalk
    {
        private const BindingFlags INSTANCE = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
        private const BindingFlags STATIC = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
        private const int PATHS_PER_TYPE = 3;
        private const int MAX_PATH_STEPS = 60;

        /// <summary>True when the environment asks for a walk after every Sync.</summary>
        public static bool EnabledAfterSync => Environment.GetEnvironmentVariable("FIGMA_BRIDGE_MEMWALK") == "1";

        /// <summary>
        ///     Walks the managed references (at most <paramref name="maxObjects"/> objects), writes the report
        ///     to <paramref name="reportPath"/> (default <c>Logs/FigmaBridgeMemWalk.txt</c>) and returns one summary line.
        /// </summary>
        public static string Run(string reportPath = null, long maxObjects = 10_000_000)
        {
            var watch = Stopwatch.StartNew();
            GC.Collect(); GC.WaitForPendingFinalizers(); GC.Collect();
            var walk = new Walk();
            walk.AddStaticRoots();
            walk.AddUnityObjectRoots();
            walk.Run(maxObjects);
            var report = new StringBuilder();
            var bridgeTypes = walk.Counts.Where(c => IsDocumentData(c.Key)).OrderByDescending(c => c.Value).ToList();
            var summary = $"[FigmaBridge] Memory walk: {walk.Visited} object(s) reached in {watch.Elapsed.TotalSeconds:0} s" +
                          (walk.Truncated ? " (stopped at the limit)" : "") + $", strings {walk.StringChars * 2 / 1048576} MB, document data reached: " +
                          (bridgeTypes.Count == 0 ? "none" : string.Join(", ", bridgeTypes.Take(8).Select(c => $"{c.Value} {c.Key.Name}")));
            report.AppendLine(summary).AppendLine();
            foreach (var (type, objects) in walk.Hits)
            {
                report.AppendLine($"== {type.FullName}");
                foreach (var hit in objects) report.Append(walk.PathTo(hit)).AppendLine();
            }
            report.AppendLine("== Most reached types (strings are counted in the summary only)");
            foreach (var count in walk.Counts.OrderByDescending(c => c.Value).Take(60))
                report.Append(count.Value).Append('\t').AppendLine(count.Key.FullName);

            reportPath ??= Path.Combine("Logs", "FigmaBridgeMemWalk.txt");
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(reportPath)) ?? ".");
            File.WriteAllText(reportPath, report.ToString());
            UnityEngine.Debug.Log(summary + $" - report: {reportPath}");
            return summary;
        }

        /// <summary>Parsed document nodes, documents and per-import records: none of them should outlive a Sync.</summary>
        private static bool IsDocumentData(Type type) =>
            type == typeof(Node) || type == typeof(FigmaFile) || type == typeof(FigmaImportProcessData) ||
            type == typeof(FigmaImportScope) || type == typeof(FigmaImportScope.DocumentIndex) ||
            type == typeof(PrefabYaml);

        private sealed class Walk
        {
            public readonly Dictionary<Type, long> Counts = new();
            public readonly Dictionary<Type, List<object>> Hits = new();
            public long Visited, StringChars;
            public bool Truncated;

            private readonly ObjectIDGenerator m_Ids = new();
            private readonly Dictionary<long, (object parent, string via)> m_Parent = new();
            private readonly Queue<object> m_Pending = new();
            private readonly Dictionary<Type, FieldInfo[]> m_Fields = new();
            private object m_Current;

            public void AddStaticRoots()
            {
                foreach (var assembly in AppDomain.CurrentDomain.GetAssemblies())
                {
                    if (assembly.IsDynamic) continue;
                    Type[] types;
                    try { types = assembly.GetTypes(); }
                    catch (ReflectionTypeLoadException e) { types = e.Types.Where(t => t != null).ToArray(); }
                    foreach (var type in types.Where(t => !t.ContainsGenericParameters))
                    {
                        FieldInfo[] fields;
                        try { fields = type.GetFields(STATIC); }
                        catch { continue; }
                        foreach (var field in fields.Where(f => !f.IsLiteral && IsReference(f.FieldType)))
                        {
                            try { Push(field.GetValue(null), $"static {type.FullName}.{field.Name}"); }
                            catch { /* a static that throws on read holds nothing we can walk */ }
                        }
                    }
                }
            }

            public void AddUnityObjectRoots()
            {
                m_Current = null;
                foreach (var unityObject in UnityEngine.Resources.FindObjectsOfTypeAll<UnityEngine.MonoBehaviour>().Cast<Object>()
                             .Concat(UnityEngine.Resources.FindObjectsOfTypeAll<UnityEngine.ScriptableObject>()))
                    Push(unityObject, $"{unityObject.GetType().FullName} '{unityObject.name}'");
            }

            public void Run(long maxObjects)
            {
                while (m_Pending.Count > 0)
                {
                    if (Visited >= maxObjects) { Truncated = true; break; }
                    var item = m_Pending.Dequeue();
                    m_Current = item;
                    Visited++;
                    var type = item.GetType();
                    Counts[type] = Counts.TryGetValue(type, out var count) ? count + 1 : 1;
                    if (IsDocumentData(type))
                    {
                        if (!Hits.TryGetValue(type, out var list)) Hits[type] = list = new List<object>();
                        if (list.Count < PATHS_PER_TYPE) list.Add(item);
                    }
                    if (item is Array array) { WalkArray(array); continue; }
                    if (item is not Delegate callback) { WalkFields(item, type); continue; }
                    foreach (var single in callback.GetInvocationList())
                        Push(single.Target, $"delegate {single.Method.DeclaringType?.Name}.{single.Method.Name}");
                }
            }

            public string PathTo(object item)
            {
                var path = new StringBuilder();
                for (var step = 0; item != null && step < MAX_PATH_STEPS; step++)
                {
                    var (parent, via) = m_Parent[m_Ids.GetId(item, out _)];
                    path.Append("  <- ").Append(item.GetType().Name).Append(" via ").AppendLine(via);
                    item = parent;
                }
                return path.ToString();
            }

            private void WalkArray(Array array)
            {
                var element = array.GetType().GetElementType();
                if (element == null || !IsReference(element) && !IsStruct(element)) return;
                var index = 0;
                foreach (var value in array)
                {
                    if (IsStruct(element)) WalkFields(value, element, $"[{index}].");
                    else Push(value, $"[{index}]");
                    index++;
                }
            }

            private void WalkFields(object item, Type type, string prefix = "")
            {
                foreach (var field in FieldsOf(type))
                {
                    object value;
                    try { value = field.GetValue(item); }
                    catch { continue; }
                    if (value == null) continue;
                    if (IsStruct(field.FieldType)) WalkFields(value, field.FieldType, prefix + field.Name + ".");
                    else Push(value, prefix + field.Name);
                }
            }

            private void Push(object value, string via)
            {
                if (value is string text) { m_Ids.GetId(text, out var fresh); if (fresh) StringChars += text.Length; return; }
                if (value == null || value is MemberInfo || value is Assembly || value is Module) return;
                var type = value.GetType();
                if (type.IsPrimitive || type.IsPointer || type.IsEnum) return;
                var id = m_Ids.GetId(value, out var first);
                if (!first) return;
                m_Parent[id] = (m_Current, via);
                m_Pending.Enqueue(value);
            }

            private FieldInfo[] FieldsOf(Type type)
            {
                if (m_Fields.TryGetValue(type, out var fields)) return fields;
                var list = new List<FieldInfo>();
                for (var level = type; level != null && level != typeof(object); level = level.BaseType)
                    list.AddRange(level.GetFields(INSTANCE).Where(f => IsReference(f.FieldType) || IsStruct(f.FieldType)));
                return m_Fields[type] = list.ToArray();
            }

            private static bool IsReference(Type type) => !type.IsValueType && type != typeof(string) && !type.IsPointer;
            private static bool IsStruct(Type type) => type.IsValueType && !type.IsPrimitive && !type.IsEnum && !type.IsPointer;
        }
    }
}
