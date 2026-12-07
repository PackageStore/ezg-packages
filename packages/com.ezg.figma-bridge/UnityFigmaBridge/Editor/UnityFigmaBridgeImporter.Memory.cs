using System;
using UnityEditor;
using UnityEngine;
using UnityFigmaBridge.Editor.Components;
using UnityFigmaBridge.Editor.Nodes;
using UnityFigmaBridge.Editor.Utils;

namespace UnityFigmaBridge.Editor
{
    /// <summary>What a Sync gives back when it ends: component instance ids, static tables, memory.</summary>
    public static partial class UnityFigmaBridgeImporter
    {
        /// <summary>
        ///     Writes back the PrefabInstance ids the components placed in the prefabs of this import had
        ///     before it (<see cref="StableInstanceIds"/>), so prefabs not imported this time keep their overrides.
        /// </summary>
        private static void KeepInstanceIds()
        {
            FigmaImportTimer.Begin("Keep component instance ids");
            try
            {
                StableInstanceIds.Restore();
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[FigmaBridge] Component instance ids not kept, the prefabs keep the ids of this save: {e}");
            }
            finally
            {
                StableInstanceIds.End();
            }
        }

        /// <summary>
        ///     Forgets the per-import tables that hold nodes of the document and collects the heap, so the
        ///     next Sync in the same Editor starts from the size of an Editor that has not imported.
        /// </summary>
        private static void ReleaseImportState()
        {
            StableInstanceIds.End();
            HugRowLayout.End();
            ComponentManager.ResetProcessedSets();
            s_SceneCanvas = null;
            s_PrototypeFlowController = null;
            try
            {
                FigmaImportTimer.Begin("Free memory");
                LastMemoryReport = ImportMemory.Collect("after import");
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[FigmaBridge] Could not free memory after the import: {e.Message}");
            }
            // The collection above runs inside the import's frames, where the conservative collector
            // still sees their stack words; collect again once the Editor is idle, and walk the heap
            // for leftover document data when FIGMA_BRIDGE_MEMWALK=1.
            EditorApplication.delayCall += CollectWhenIdle;
        }

        private static void CollectWhenIdle()
        {
            if (ImportInProgress) return;
            try
            {
                LastMemoryReport = ImportMemory.Collect("after import, Editor idle", unloadAssets: false);
                if (ImportMemoryWalk.EnabledAfterSync) LastMemoryWalk = ImportMemoryWalk.Run();
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[FigmaBridge] Could not free memory after the import: {e.Message}");
            }
        }

        /// <summary>Summary of the last <see cref="ImportMemoryWalk"/> run after a Sync (FIGMA_BRIDGE_MEMWALK=1); null when none ran.</summary>
        public static string LastMemoryWalk { get; private set; }

        /// <summary>The memory line logged at the end of the last Sync (managed used / heap, native reserved). Automation reads it.</summary>
        public static string LastMemoryReport { get; private set; }
    }
}
