using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using UnityEngine.Events;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Drops the dead entries of the Editor's list of every UnityEvent ever deserialized.
    ///
    ///     In the Editor (Unity 6000.3) <c>UnityEventBase.OnAfterDeserialize</c> adds a
    ///     <c>WeakReference&lt;UnityEventBase&gt;</c> to the static <c>UnityEventBase.s_UnityEvents</c>, and only
    ///     a play mode change empties it. An import loads and saves every prefab it touches several times, and
    ///     each save deserializes again every Button / Toggle / ScrollRect event of that prefab and of every
    ///     prefab nesting it, so an Editor that imports without entering Play mode keeps millions of weak
    ///     references whose events are long gone (a memory walk after two groups of 15 screens: 5.9 then
    ///     more than 10 million, about 1 GB of managed heap per group, and every collection walks them all).
    ///     Removing an entry whose event is collected changes nothing Unity does with the list: on a play
    ///     mode change it only dirties the events still alive, then clears it. When the field is missing
    ///     (another Unity version) every call does nothing.
    /// </summary>
    public static class UnityEventRegistry
    {
        /// <summary>Entries added since the last prune above which <see cref="PruneIfGrown"/> prunes.</summary>
        private const int PRUNE_GROWTH = 200_000;

        private static readonly FieldInfo s_Field =
            typeof(UnityEventBase).GetField("s_UnityEvents", BindingFlags.Static | BindingFlags.NonPublic);

        private static int s_CountAfterPrune;

        /// <summary>Entries in Unity's list now, or -1 when this Unity version has no such list.</summary>
        public static int Count => List()?.Count ?? -1;

        /// <summary>
        ///     Removes the entries whose event was collected. Returns how many were removed (0 when the
        ///     list is missing or could not be read).
        /// </summary>
        public static int Prune()
        {
            var list = List();
            if (list == null) return 0;
            try
            {
                var removed = list.RemoveAll(entry => entry == null || !entry.TryGetTarget(out _));
                // A list that held millions keeps its backing array: give it back too
                if (list.Capacity > 4 * Math.Max(list.Count, 1024)) list.TrimExcess();
                s_CountAfterPrune = list.Count;
                return removed;
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[FigmaBridge] Could not prune the UnityEvent list: {e.Message}");
                return 0;
            }
        }

        /// <summary>
        ///     Cheap check for the loops that save prefab after prefab: prunes once the list has grown by
        ///     <see cref="PRUNE_GROWTH"/> entries since the last prune, so it never reaches millions mid-import.
        /// </summary>
        public static void PruneIfGrown()
        {
            var list = List();
            if (list != null && list.Count - s_CountAfterPrune > PRUNE_GROWTH) Prune();
        }

        private static List<WeakReference<UnityEventBase>> List() =>
            s_Field?.GetValue(null) as List<WeakReference<UnityEventBase>>;
    }
}
