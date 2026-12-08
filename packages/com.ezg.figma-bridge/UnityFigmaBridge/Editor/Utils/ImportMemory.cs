using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using UnityEngine.Profiling;
using UnityFigmaBridge.Editor.FigmaApi;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Gives back the memory a document read held, so an Editor that imports many times in a row
    ///     stays at the size of one import.
    ///
    ///     The parsed document of a large file is gigabytes of small objects. Anything still pointing at
    ///     one node (a dictionary of a pass, the context a post-processor kept, a stale word the
    ///     conservative collector takes for a pointer) kept the whole tree alive through the node's
    ///     children, and each read of the document added another tree: an Editor that read it for the
    ///     plan, the download import, the import and the visual checks grew to 10-19 GB while one batch
    ///     process doing the same import peaked at 7 GB. <see cref="ReleaseDocument"/> cuts every
    ///     parent-child link once the document is no longer needed, so a leftover reference holds one
    ///     node, and <see cref="Collect"/> lets the collector return the freed heap.
    /// </summary>
    public static class ImportMemory
    {
        /// <summary>Process memory above which the log asks to restart the Editor before the next import.</summary>
        public const long WarnBytes = 12L * 1024 * 1024 * 1024;

        private const int COLLECT_PASSES = 7;

        /// <summary>
        ///     Unlinks every node of <paramref name="file"/> from its children and drops its tables.
        ///     The subtrees of <paramref name="keep"/>, when given, stay whole (the frames a visual check
        ///     still reads); they are cut out of the document.
        /// </summary>
        public static void ReleaseDocument(FigmaFile file, params Node[] keep)
        {
            if (file == null) return;
            ReleaseTree(file.document, keep);
            file.document = null;
            file.components = null;
            file.componentSets = null;
            file.styles = null;
        }

        /// <summary>Unlinks <paramref name="root"/> and every node below it, except below the nodes of <paramref name="keep"/>.</summary>
        public static void ReleaseTree(Node root, params Node[] keep)
        {
            var kept = keep is { Length: > 0 } ? new HashSet<Node>(keep) : null;
            if (root == null || kept != null && kept.Contains(root)) return;
            var pending = new Stack<Node>();
            pending.Push(root);
            while (pending.Count > 0)
            {
                var node = pending.Pop();
                if (node.children == null) continue;
                foreach (var child in node.children)
                    if (child != null && (kept == null || !kept.Contains(child))) pending.Push(child);
                node.children = null;
            }
        }

        /// <summary>
        ///     Collects the managed heap several times (the collector hands empty heap sections back to
        ///     the system only after they stay empty across collections), unloads unused assets when
        ///     <paramref name="unloadAssets"/>, and logs what the process holds. Returns that line.
        /// </summary>
        public static string Collect(string when, bool unloadAssets = true)
        {
            var monoBefore = Profiler.GetMonoUsedSizeLong();
            GC.Collect();
            GC.WaitForPendingFinalizers();
            if (unloadAssets) EditorUtility.UnloadUnusedAssetsImmediate(true);
            // The events of the unloaded prefabs are collected now: drop their entries from Unity's list,
            // then let the finalizers of those weak references free their handles
            GC.Collect();
            var pruned = UnityEventRegistry.Prune();
            GC.WaitForPendingFinalizers();
            for (var i = 0; i < COLLECT_PASSES; i++) GC.Collect();

            var mono = Profiler.GetMonoUsedSizeLong();
            var monoHeap = Profiler.GetMonoHeapSizeLong();
            var native = Profiler.GetTotalReservedMemoryLong();
            var line = $"[FigmaBridge] Memory {when}: managed used {Mb(mono)} MB (was {Mb(monoBefore)}), " +
                       $"managed heap {Mb(monoHeap)} MB, native reserved {Mb(native)} MB, " +
                       $"UnityEvent list {UnityEventRegistry.Count} (pruned {pruned}), stable saves rewritten {StableSave.Rewritten}";
            if (monoHeap + native > WarnBytes)
                Debug.LogWarning(line + $" - over {Mb(WarnBytes) / 1024} GB: save and restart the Editor before the next import, " +
                                 "or import in a batch process");
            else Debug.Log(line);
            return line;
        }

        private static long Mb(long bytes) => bytes / (1024 * 1024);
    }
}
