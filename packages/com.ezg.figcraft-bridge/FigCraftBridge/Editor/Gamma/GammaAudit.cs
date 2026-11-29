using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using FigCraftBridge.Editor.Nodes;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using Object = UnityEngine.Object;

namespace FigCraftBridge.Editor.Gamma
{
    /// <summary>
    ///     The project-wide side of <see cref="GammaVertexColors" />: an import turns
    ///     <see cref="Canvas.vertexColorAlwaysGammaSpace" /> on for the screens it writes, but the game draws them under
    ///     its own canvases. In a Linear project this finds every canvas in the prefabs and scenes under the roots with
    ///     the flag off (and turns it on with <c>fix</c>), every script that makes a canvas at run time without setting it,
    ///     and every shader a UI graphic draws with that ignores <c>_UIVertexColorAlwaysGammaSpace</c> (it then draws its
    ///     vertex colour too bright under a flagged canvas). Batch: <see cref="Run" />; open Editor: <see cref="Audit" />.
    /// </summary>
    public static class GammaAudit
    {
        public const string RootsEnv = "FCB_GAMMA_ROOTS";
        public const string FixEnv = "FCB_GAMMA_FIX";
        public const string ReportEnv = "FCB_GAMMA_REPORT";
        public const string DefaultReport = "Library/FigCraftBridge/gamma-audit.json";
        private const string FlagProperty = "m_VertexColorAlwaysGammaSpace";
        private const string Log = "[FigCraftGamma]";
        private static readonly Regex s_MakesCanvas = new Regex(@"AddComponent\s*<\s*Canvas\s*>|typeof\s*\(\s*Canvas\s*\)");

        [Serializable]
        public class CanvasEntry
        {
            public string asset;
            public string path;
            public bool fixedNow;
        }

        [Serializable]
        public class ShaderEntry
        {
            public string shader;
            public List<string> materials = new List<string>();
            public List<string> users = new List<string>();
        }

        [Serializable]
        public class Report
        {
            public bool linear;
            public bool fix;
            public List<string> roots = new List<string>();
            public int prefabs, scenes, canvases;
            public List<CanvasEntry> canvasesOff = new List<CanvasEntry>();
            public List<string> runtimeCanvasScripts = new List<string>();
            public List<ShaderEntry> unawareShaders = new List<ShaderEntry>();
            public bool clean;
        }

        /// <summary>
        ///     Batch entry: <c>-executeMethod FigCraftBridge.Editor.Gamma.GammaAudit.Run</c> with
        ///     <c>FCB_GAMMA_ROOTS</c> (comma separated folders, default <c>Assets</c>), <c>FCB_GAMMA_FIX=1</c> to turn
        ///     the flag on, <c>FCB_GAMMA_REPORT</c> (JSON path). Exit 0 = nothing left to fix, 1 = findings, 2 = error.
        /// </summary>
        public static void Run()
        {
            var code = 2;
            try
            {
                var roots = (Environment.GetEnvironmentVariable(RootsEnv) ?? "Assets")
                    .Split(',').Select(r => r.Trim().TrimEnd('/')).Where(r => r.Length > 0).ToArray();
                var fix = Environment.GetEnvironmentVariable(FixEnv) == "1";
                var reportPath = Environment.GetEnvironmentVariable(ReportEnv);
                if (string.IsNullOrEmpty(reportPath)) reportPath = DefaultReport;
                var report = Audit(roots, fix);
                Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(reportPath)) ?? ".");
                File.WriteAllText(reportPath, JsonUtility.ToJson(report, true));
                Debug.Log($"{Log} report {reportPath}");
                code = report.clean ? 0 : 1;
            }
            catch (Exception e)
            {
                Debug.LogError($"{Log} {e}");
            }
            EditorApplication.Exit(code);
        }

        /// <summary>Audits (and with <paramref name="fix" /> repairs) the prefabs, scenes and scripts under the roots.</summary>
        public static Report Audit(string[] roots, bool fix)
        {
            var report = new Report { linear = PlayerSettings.colorSpace == ColorSpace.Linear, fix = fix, roots = roots.ToList() };
            if (!report.linear)
            {
                Debug.Log($"{Log} the project blends in Gamma colour space: nothing to check");
                report.clean = true;
                return report;
            }
            var shaders = new Dictionary<Shader, ShaderEntry>();

            foreach (var path in Find("t:Prefab", roots))
            {
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (prefab == null) continue;
                report.prefabs++;
                var changed = CheckCanvases(prefab.GetComponentsInChildren<Canvas>(true), path, prefab.transform, fix, report);
                CheckShaders(prefab.GetComponentsInChildren<Graphic>(true), path, prefab.transform, shaders);
                if (changed) PrefabUtility.SavePrefabAsset(prefab);
            }

            if (Application.isBatchMode)
            {
                foreach (var path in Find("t:Scene", roots))
                {
                    var scene = EditorSceneManager.OpenScene(path, OpenSceneMode.Single);
                    report.scenes++;
                    var changed = false;
                    foreach (var root in scene.GetRootGameObjects())
                    {
                        changed |= CheckCanvases(root.GetComponentsInChildren<Canvas>(true), path, null, fix, report);
                        CheckShaders(root.GetComponentsInChildren<Graphic>(true), path, null, shaders);
                    }
                    if (changed) EditorSceneManager.SaveScene(scene);
                }
            }
            else Debug.Log($"{Log} scenes are checked in batch mode only (opening them would close the Editor's scene)");

            foreach (var path in Find("t:MonoScript", roots).Where(p => p.EndsWith(".cs")))
            {
                var text = File.ReadAllText(path);
                if (!s_MakesCanvas.IsMatch(text) || text.Contains(nameof(Canvas.vertexColorAlwaysGammaSpace)) ||
                    text.Contains(nameof(GammaVertexColors))) continue;
                var lines = text.Split('\n');
                for (var i = 0; i < lines.Length; i++)
                    // [RequireComponent(typeof(Canvas))] names a canvas the prefab or scene holds, which is checked there
                    if (s_MakesCanvas.IsMatch(lines[i]) && !lines[i].Contains("RequireComponent"))
                        report.runtimeCanvasScripts.Add($"{path}:{i + 1}");
            }

            report.unawareShaders = shaders.Values.OrderBy(s => s.shader).ToList();
            if (fix) AssetDatabase.SaveAssets();
            report.clean = report.canvasesOff.All(c => c.fixedNow) && report.runtimeCanvasScripts.Count == 0 &&
                           report.unawareShaders.Count == 0;
            Debug.Log($"{Log} {report.prefabs} prefabs, {report.scenes} scenes, {report.canvases} canvases: " +
                      $"{report.canvasesOff.Count} with the flag off ({report.canvasesOff.Count(c => c.fixedNow)} turned on), " +
                      $"{report.runtimeCanvasScripts.Count} run-time canvas lines without it, " +
                      $"{report.unawareShaders.Count} UI shaders that ignore it");
            return report;
        }

        private static IEnumerable<string> Find(string filter, string[] roots) =>
            AssetDatabase.FindAssets(filter, roots.Where(AssetDatabase.IsValidFolder).ToArray())
                .Select(AssetDatabase.GUIDToAssetPath).Distinct().OrderBy(p => p, StringComparer.Ordinal);

        /// <summary>
        ///     A canvas inside a nested prefab instance is checked in its own prefab, unless the instance overrides the
        ///     flag. Returns true when a canvas was changed.
        /// </summary>
        private static bool CheckCanvases(IEnumerable<Canvas> canvases, string asset, Transform root, bool fix, Report report)
        {
            var changed = false;
            foreach (var canvas in canvases)
            {
                report.canvases++;
                if (canvas.vertexColorAlwaysGammaSpace) continue;
                if (PrefabUtility.GetCorrespondingObjectFromSource(canvas) is Canvas source && !source.vertexColorAlwaysGammaSpace)
                    continue;
                var entry = new CanvasEntry { asset = asset, path = PathOf(canvas.transform, root) };
                if (fix)
                {
                    var so = new SerializedObject(canvas);
                    so.FindProperty(FlagProperty).boolValue = true;
                    so.ApplyModifiedPropertiesWithoutUndo();
                    EditorUtility.SetDirty(canvas);
                    entry.fixedNow = changed = true;
                }
                report.canvasesOff.Add(entry);
            }
            return changed;
        }

        private static void CheckShaders(IEnumerable<Graphic> graphics, string asset, Transform root, Dictionary<Shader, ShaderEntry> shaders)
        {
            foreach (var graphic in graphics)
            {
                var material = graphic is TMP_Text text ? text.fontSharedMaterial : graphic.material;
                var shader = material != null ? material.shader : null;
                if (shader == null || GammaVertexColors.Aware(shader)) continue;
                if (!shaders.TryGetValue(shader, out var entry)) shaders[shader] = entry = new ShaderEntry { shader = shader.name };
                var materialPath = AssetDatabase.GetAssetPath(material);
                var name = string.IsNullOrEmpty(materialPath) ? material.name : materialPath;
                if (!entry.materials.Contains(name)) entry.materials.Add(name);
                if (entry.users.Count < 20) entry.users.Add($"{asset} {PathOf(graphic.transform, root)}");
            }
        }

        private static string PathOf(Transform t, Transform root)
        {
            var names = new List<string>();
            for (var c = t; c != null; c = c.parent)
            {
                names.Add(c.name);
                if (c == root) break;
            }
            names.Reverse();
            return string.Join("/", names);
        }
    }
}
