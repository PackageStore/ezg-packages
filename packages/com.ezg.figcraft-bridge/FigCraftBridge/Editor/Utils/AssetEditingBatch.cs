using System;
using UnityEditor;

namespace FigCraftBridge.Editor.Utils
{
    /// <summary>
    ///     <see cref="AssetDatabase.StartAssetEditing" /> that remembers it is open. Inside it an import is queued, so
    ///     a file written there loads as null: a step that must load what it wrote runs it through <see cref="Now" />.
    /// </summary>
    public static class AssetEditingBatch
    {
        private static int s_Depth;

        public static void Run(Action body)
        {
            AssetDatabase.StartAssetEditing();
            s_Depth++;
            try
            {
                body();
            }
            finally
            {
                s_Depth--;
                AssetDatabase.StopAssetEditing();
            }
        }

        /// <summary>Runs <paramref name="import" /> with the batch closed (its queued imports run first), then reopens it.</summary>
        public static void Now(Action import)
        {
            if (s_Depth == 0)
            {
                import();
                return;
            }
            AssetDatabase.StopAssetEditing();
            try
            {
                import();
            }
            finally
            {
                AssetDatabase.StartAssetEditing();
            }
        }
    }
}
