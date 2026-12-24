// =====================================================================================================
// ModelClipSync.cs  (Unity editor, menu command)
//
// What it does:
//   Copies every AnimationClip inside a model file (FBX or .blend) out to standalone .anim files.
//   A clip that already exists is overwritten IN PLACE (GUID kept), so Animator Controllers that point
//   at it stay wired — no state needs re-linking after you re-export the model from Blender.
//   Saves only the clip it wrote (AssetDatabase.SaveAssets() would also write every other dirty asset).
// Inputs:
//   Select one or more model assets, then Assets > Animation > Sync Clips From Model (.anim).
//   Target folder: if the model sits in a folder named "Model", clips go to the sibling "Animation"
//   folder (.../Model/x.fbx -> .../Animation/); otherwise to an "Animation" child of the model's folder.
//   Clips whose name starts with "__preview__" are skipped.
// Tool version:
//   Unity 6000.3.16f1 (2026-10).
// Redaction note:
//   Copied from a game project; the studio namespace and an example project path were removed;
//   comments translated. Logic unchanged.
// =====================================================================================================
#if UNITY_EDITOR
using System.IO;
using UnityEditor;
using UnityEngine;

namespace ArtTools.Editor
{
    public static class ModelClipSync
    {
        #region Fields

        private const string MENU_PATH = "Assets/Animation/Sync Clips From Model (.anim)";
        private const int MENU_PRIORITY = 2000;
        private const string MODEL_FOLDER = "Model";
        private const string ANIMATION_FOLDER = "Animation";
        private const string PREVIEW_CLIP_PREFIX = "__preview__";

        #endregion

        #region Public

        /// <summary>Syncs every clip of the model at <paramref name="modelPath" />. Returns the number of clips written.</summary>
        public static int Sync(string modelPath)
        {
            var targetFolder = ResolveTargetFolder(modelPath);
            EnsureFolder(targetFolder);

            var written = 0;
            foreach (var asset in AssetDatabase.LoadAllAssetsAtPath(modelPath))
            {
                if (asset is not AnimationClip clip || clip.name.StartsWith(PREVIEW_CLIP_PREFIX))
                    continue;

                var clipPath = $"{targetFolder}/{clip.name}.anim";
                var existing = AssetDatabase.LoadAssetAtPath<AnimationClip>(clipPath);
                if (existing == null)
                {
                    var copy = new AnimationClip();
                    EditorUtility.CopySerialized(clip, copy);
                    AssetDatabase.CreateAsset(copy, clipPath);
                }
                else
                {
                    EditorUtility.CopySerialized(clip, existing);
                    EditorUtility.SetDirty(existing);
                    // Save only this clip: SaveAssets() writes EVERY dirty asset in the project (including other people's).
                    AssetDatabase.SaveAssetIfDirty(existing);
                }

                written++;
            }

            Debug.Log($"[ModelClipSync] {modelPath} -> {targetFolder}: {written} clip(s).");
            return written;
        }

        #endregion

        #region Private

        [MenuItem(MENU_PATH, false, MENU_PRIORITY)]
        private static void SyncSelection()
        {
            foreach (var guid in Selection.assetGUIDs)
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                if (AssetImporter.GetAtPath(path) is ModelImporter)
                    Sync(path);
            }
        }

        [MenuItem(MENU_PATH, true)]
        private static bool ValidateSyncSelection()
        {
            foreach (var guid in Selection.assetGUIDs)
            {
                if (AssetImporter.GetAtPath(AssetDatabase.GUIDToAssetPath(guid)) is ModelImporter)
                    return true;
            }

            return false;
        }

        private static string ResolveTargetFolder(string modelPath)
        {
            var modelFolder = Path.GetDirectoryName(modelPath)?.Replace('\\', '/') ?? "Assets";
            if (Path.GetFileName(modelFolder) == MODEL_FOLDER)
            {
                var parent = Path.GetDirectoryName(modelFolder)?.Replace('\\', '/') ?? "Assets";
                return $"{parent}/{ANIMATION_FOLDER}";
            }

            return $"{modelFolder}/{ANIMATION_FOLDER}";
        }

        private static void EnsureFolder(string folder)
        {
            if (AssetDatabase.IsValidFolder(folder))
                return;
            var parent = Path.GetDirectoryName(folder)?.Replace('\\', '/');
            if (!string.IsNullOrEmpty(parent))
                EnsureFolder(parent);
            AssetDatabase.CreateFolder(parent, Path.GetFileName(folder));
        }

        #endregion
    }
}
#endif
