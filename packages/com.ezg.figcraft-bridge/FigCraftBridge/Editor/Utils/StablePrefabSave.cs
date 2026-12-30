using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace FigCraftBridge.Editor.Utils
{
    /// <summary>
    ///     Saves a freshly built node tree over the prefab the last import wrote, keeping the object ids
    ///     of that prefab on the same nodes.
    ///
    ///     When a prefab is replaced, Unity carries its object ids over by GameObject name across the
    ///     whole tree: the first new object called <c>Rectangle</c> takes the id of one old
    ///     <c>Rectangle</c> and every other one gets a new id. The nine cells of a slice plate, or the
    ///     <c>Text</c> under each repeated row, came back with ids moved between nodes, and an override
    ///     that another prefab held on one of those ids (an instance override an earlier import wrote,
    ///     or one set by hand) landed on a different node: the bottom-right cell's position moved the
    ///     top-left cell.
    ///
    ///     For the save only, every name that is not unique in the old or the new tree gets a suffix on
    ///     both sides - its path of <c>name#occurrence</c> from the root - so each node meets the node at
    ///     the same place in the old prefab, and then the Figma names are written back.
    /// </summary>
    public static class StablePrefabSave
    {
        /// <summary>Invisible separator before the path suffix: never part of a Figma layer name.</summary>
        private const string MARK = "⁣#";

        /// <summary>Prefabs saved with their suffixed names still on, see <see cref="SaveAsPrefabAssetDeferringNames"/>.</summary>
        private static readonly HashSet<string> s_DeferredRestores = new();

        /// <summary>
        ///     Takes the suffixes off <paramref name="contents"/>, loaded from <paramref name="assetPath"/>,
        ///     when its save deferred that. Returns true when it did; the caller then saves the contents.
        /// </summary>
        public static bool RestoreDeferredNames(GameObject contents, string assetPath)
        {
            if (!s_DeferredRestores.Remove(assetPath)) return false;
            foreach (var node in contents.GetComponentsInChildren<Transform>(true))
            {
                var markIndex = node.name.IndexOf(MARK, StringComparison.Ordinal);
                if (markIndex >= 0) node.name = node.name.Substring(0, markIndex);
            }
            return true;
        }

        /// <summary>Duplicate names of each tree whose replaced prefab <see cref="MarkExistingPrefabs"/> marked ahead.</summary>
        private static readonly Dictionary<string, HashSet<string>> s_PremarkedNames = new();

        /// <summary>
        ///     Marks the prefabs that the coming <see cref="SaveAsPrefabAssetAndConnect"/> calls for these
        ///     trees replace, all in one asset batch. Each tree must stay as it is until its save.
        /// </summary>
        public static void MarkExistingPrefabs(IReadOnlyList<(GameObject root, string assetPath)> saves)
        {
            s_PremarkedNames.Clear();
            AssetDatabase.StartAssetEditing();
            try
            {
                foreach (var (root, assetPath) in saves)
                {
                    if (string.IsNullOrEmpty(assetPath)) continue;
                    var duplicateNames = OwnDuplicateNames(root);
                    MarkExistingPrefab(assetPath, duplicateNames);
                    s_PremarkedNames[assetPath] = duplicateNames;
                }
            }
            finally
            {
                AssetDatabase.StopAssetEditing();
            }
        }

        /// <summary>Restores every deferred prefab no later pass opened. Called at the end of the build.</summary>
        public static void RestoreAllDeferred()
        {
            foreach (var assetPath in s_DeferredRestores) StripMarks(assetPath);
            s_DeferredRestores.Clear();
        }

        /// <summary>
        ///     <see cref="PrefabUtility.SaveAsPrefabAssetAndConnect(GameObject,string,InteractionMode)"/>
        ///     that keeps the object ids of an existing prefab at <paramref name="assetPath"/> on the
        ///     nodes at the same place in the tree.
        /// </summary>
        public static GameObject SaveAsPrefabAssetAndConnect(GameObject root, string assetPath, InteractionMode mode)
        {
            if (!s_PremarkedNames.Remove(assetPath, out var duplicateNames))
            {
                duplicateNames = OwnDuplicateNames(root);
                MarkExistingPrefab(assetPath, duplicateNames);
            }
            if (duplicateNames.Count == 0)
            {
                Prime(root, assetPath);
                var connected = PrefabUtility.SaveAsPrefabAssetAndConnect(root, assetPath, mode);
                StableSave.CheckPrimed(assetPath);
                return connected;
            }

            var renamed = Mark(root, duplicateNames);
            GameObject prefab = null;
            try
            {
                Prime(root, assetPath);
                prefab = PrefabUtility.SaveAsPrefabAssetAndConnect(root, assetPath, mode);
            }
            finally
            {
                foreach (var (node, name) in renamed) node.name = name;
                // Connected instance: the restored names are its only overrides, so applying writes
                // them to the prefab without touching an id
                if (prefab != null) PrefabUtility.ApplyPrefabInstance(root, InteractionMode.AutomatedAction);
                else StripMarks(assetPath);
            }
            StableSave.CheckPrimed(assetPath);
            return prefab;
        }

        /// <summary>
        ///     Saves the built tree to the prefab once without connecting it, through <see cref="StableSave"/>,
        ///     so the objects the tree adds are written and imported under the ids <see cref="StableSave"/>
        ///     gives them. The connecting save that follows meets the same tree in the prefab and keeps every
        ///     id. The file of the connecting save itself is never rewritten: Unity would rebuild the scene
        ///     instance against it, and a component drawn inside a screen would lose its children. A new
        ///     prefab (no file yet) is not primed.
        /// </summary>
        private static void Prime(GameObject root, string assetPath)
        {
            if (!StableSave.Enabled || !EditorPrefs.GetBool(StableSave.PREF_CONNECTED, true) || !File.Exists(assetPath)) return;
            StableSave.Run(assetPath, () => PrefabUtility.SaveAsPrefabAsset(root, assetPath));
            StableSave.NotePrimed(assetPath);
        }

        /// <summary>
        ///     <see cref="PrefabUtility.SaveAsPrefabAsset(GameObject,string,out bool)"/> with the object ids
        ///     kept as <see cref="SaveAsPrefabAssetAndConnect"/> keeps them; <paramref name="root"/> stays
        ///     unconnected. The suffixed names stay in the prefab until the caller's next
        ///     <see cref="PrefabUtility.LoadPrefabContents"/> of it takes them off with
        ///     <see cref="RestoreDeferredNames"/>, which saves a second prefab write and import.
        ///     Safe inside <see cref="AssetDatabase.StartAssetEditing"/>: returns null there, as the prefab
        ///     is imported only when the batch ends.
        /// </summary>
        public static GameObject SaveAsPrefabAssetDeferringNames(GameObject root, string assetPath)
        {
            if (!s_PremarkedNames.Remove(assetPath, out var duplicateNames))
            {
                duplicateNames = OwnDuplicateNames(root);
                MarkExistingPrefab(assetPath, duplicateNames);
            }
            GameObject prefab = null;
            var saved = false;
            void Save() => prefab = PrefabUtility.SaveAsPrefabAsset(root, assetPath, out saved);
            if (duplicateNames.Count == 0)
            {
                StableSave.Run(assetPath, Save);
                return prefab;
            }

            var renamed = Mark(root, duplicateNames);
            try
            {
                StableSave.Run(assetPath, Save);
                if (saved) s_DeferredRestores.Add(assetPath);
                else StripMarks(assetPath);
                return prefab;
            }
            finally
            {
                foreach (var (node, name) in renamed) node.name = name;
            }
        }

        /// <summary>
        ///     Adds the names repeated in the prefab already at <paramref name="assetPath"/> to
        ///     <paramref name="duplicateNames"/> and marks them there, so the new tree meets marked names
        ///     on both sides. A name repeated only in the old prefab is marked too: its single new node
        ///     then takes the id of the old node at its place, not of the first one in the file.
        /// </summary>
        private static void MarkExistingPrefab(string assetPath, HashSet<string> duplicateNames)
        {
            // Before anything writes the file: the instance ids it holds are put back after the import
            StableInstanceIds.Remember(assetPath);
            if (AssetDatabase.LoadAssetAtPath<GameObject>(assetPath) == null) return;

            GameObject contents;
            try
            {
                contents = PrefabUtility.LoadPrefabContents(assetPath);
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[FigCraftBridge] Could not open '{assetPath}' to keep its object ids; it is replaced as a new prefab - {e.Message}");
                return;
            }

            try
            {
                duplicateNames.UnionWith(OwnDuplicateNames(contents));
                if (duplicateNames.Count == 0) return;
                // Unity refuses to save a prefab holding a Missing Script, and then no mark reaches the
                // disk. The old tree is replaced right after, so its dead components can go first
                RemoveMissingScripts(contents);
                if (Mark(contents, duplicateNames).Count > 0)
                    PrefabUtility.SaveAsPrefabAsset(contents, assetPath);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(contents);
            }
        }

        /// <summary>
        ///     Removes the Missing Script components of every GameObject the tree owns (a nested prefab
        ///     instance keeps what its prefab has).
        /// </summary>
        private static void RemoveMissingScripts(GameObject root)
        {
            foreach (var node in root.GetComponentsInChildren<Transform>(true))
            {
                if (PrefabUtility.IsPartOfPrefabInstance(node.gameObject)) continue;
                if (GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject) > 0)
                    GameObjectUtility.RemoveMonoBehavioursWithMissingScript(node.gameObject);
            }
        }

        /// <summary>
        ///     Names used by more than one GameObject the tree owns. The root counts (a component
        ///     <c>PopUp</c> often holds a frame <c>PopUp</c>) but is never renamed. Objects of a nested
        ///     prefab instance belong to that prefab and are left out; the instance root itself counts.
        /// </summary>
        private static HashSet<string> OwnDuplicateNames(GameObject root)
        {
            var seen = new HashSet<string>();
            var duplicates = new HashSet<string>();
            foreach (var node in root.GetComponentsInChildren<Transform>(true))
            {
                if (node != root.transform && !Owned(node)) continue;
                if (!seen.Add(node.name)) duplicates.Add(node.name);
            }
            return duplicates;
        }

        /// <summary>
        ///     A node the tree saves itself: a plain GameObject, or the root of a component instance placed
        ///     in it (its name and its PrefabInstance id live in this prefab: two arrows, two badges called
        ///     the same under two buttons took each other's instance id on every save). Objects inside an
        ///     instance belong to that component.
        /// </summary>
        private static bool Owned(Transform node) =>
            !PrefabUtility.IsPartOfPrefabInstance(node.gameObject) || PrefabUtility.IsOutermostPrefabInstanceRoot(node.gameObject);

        /// <summary>
        ///     Suffixes every owned node whose name is in <paramref name="names"/> with its path from the
        ///     root. Paths are all taken before the first rename, from the Figma names.
        /// </summary>
        private static List<(Transform node, string name)> Mark(GameObject root, HashSet<string> names)
        {
            var targets = new List<(Transform node, string name, string path)>();
            foreach (var node in root.GetComponentsInChildren<Transform>(true))
            {
                if (node == root.transform || !Owned(node)) continue;
                if (names.Contains(node.name)) targets.Add((node, node.name, PathKey(node, root.transform)));
            }

            var renamed = new List<(Transform node, string name)>(targets.Count);
            foreach (var (node, name, path) in targets)
            {
                node.name = name + MARK + path;
                renamed.Add((node, name));
            }
            return renamed;
        }

        /// <summary>
        ///     <c>/Frame#0/Rectangle#3</c>: every level's name and how many earlier siblings share it.
        ///     Unique in the tree, and the same for a node that kept its place across two imports.
        /// </summary>
        private static string PathKey(Transform node, Transform root)
        {
            var path = "";
            for (var current = node; current != root && current != null; current = current.parent)
            {
                var occurrence = 0;
                var parent = current.parent;
                for (var i = 0; i < current.GetSiblingIndex(); i++)
                    if (parent.GetChild(i).name == current.name) occurrence++;
                path = $"/{current.name}#{occurrence}{path}";
            }
            return path;
        }

        /// <summary>The replacing save failed: take the marks off the prefab that stays on disk.</summary>
        private static void StripMarks(string assetPath)
        {
            if (AssetDatabase.LoadAssetAtPath<GameObject>(assetPath) == null) return;
            var contents = PrefabUtility.LoadPrefabContents(assetPath);
            try
            {
                var changed = false;
                foreach (var node in contents.GetComponentsInChildren<Transform>(true))
                {
                    var markIndex = node.name.IndexOf(MARK, StringComparison.Ordinal);
                    if (markIndex < 0) continue;
                    node.name = node.name.Substring(0, markIndex);
                    changed = true;
                }
                if (changed) PrefabUtility.SaveAsPrefabAsset(contents, assetPath);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(contents);
            }
        }
    }
}
