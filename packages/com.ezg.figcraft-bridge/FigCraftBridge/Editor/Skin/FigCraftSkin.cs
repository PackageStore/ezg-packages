using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using FigCraftBridge.Runtime.UI;
using TMPro;
using UnityEngine.TextCore;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Object = UnityEngine.Object;

namespace FigCraftBridge.Editor.Skin
{
    /// <summary>
    ///     Skin target mode: applies an imported FigCraft screen onto an existing game prefab (one a C# builder or a
    ///     person made) instead of replacing it. The frame names the game prefab in its plugin data (<c>unity</c> =
    ///     prefab path); each layer that should land on a game node names it (<c>unity</c> = path from the prefab root,
    ///     or a path relative to the nearest tagged ancestor). Rects, images, text styles, masks, canvas group alpha and
    ///     the layers no game node takes (copied as <c>fc_</c> decor) come from FigCraft; controllers, serialized
    ///     references, text content, localization and layout components of the game stay. Assets the game prefab takes
    ///     from the import folder are copied to a tracked art folder (named by content hash).
    /// </summary>
    /// <remarks>
    ///     Job JSON (built by <c>Tools~/figcraft_skin.py</c>): batch entry <see cref="Run" /> with <c>FCB_SKIN_JOB</c>,
    ///     or <see cref="SkinJson" /> in an open Editor. Per layer: <c>skin = "rect"</c> takes only the rect (game sprite and
    ///     rotation stay); the frame's <c>unityKeep</c> lists game nodes left as they are.
    /// </remarks>
    public static class FigCraftSkin
    {
        public const string JobEnv = "FCB_SKIN_JOB";
        public const string DecorPrefix = "fc_";
        private const float RectTolerance = 1f;
        private const float ImportTolerance = 2f;
        private const string BridgeNamespace = "FigCraftBridge";
        private const string Log = "[FigCraftSkin]";
        private static readonly Vector2 DefaultAnchor = new Vector2(0f, 1f);

        [Serializable]
        public class Job
        {
            public string output = "Library/FigCraftBridge/skin";
            public string artFolder;
            public string importRoot;
            public bool dryRun;
            public float designWidth = 1080f;
            public float designHeight = 2400f;

            /// <summary>Text box at least this many font sizes tall wraps in the game (0 = keep FigCraft's wrap mode).</summary>
            public float wrapMinLines;

            public ScreenJob[] screens;
        }

        [Serializable]
        public class ScreenJob
        {
            public string screen;
            public string imported;
            public string game;
            public string[] keep;
            public string[] keepNames;
            public NodeJob[] nodes;
        }

        [Serializable]
        public class NodeJob
        {
            public int id;
            public int parent;
            public string name;
            public string type;
            public int nth;
            public int depth;
            public string unity;
            public int anchor;
            public string skin;
            public string fontFamily;
            public string fontStyle;
            public float x, y, w, h;
            public bool rotated;
            public bool visible = true;
        }

        [Serializable]
        public class Counts
        {
            public int nodes, mapped, gameTargets, rects, layoutDriven, graphics, texts, decor, disabled, clearRaycast;
            public int assetsCopied, assetsReused;
            public float maxRectError;
        }

        [Serializable]
        public class Report
        {
            public string screen;
            public string game;
            public bool dryRun;
            public bool ok;
            public Counts counts = new Counts();
            public List<string> unresolved = new List<string>();
            public List<string> leftRefs = new List<string>();
            public List<string> warnings = new List<string>();
            public List<string> layout = new List<string>();
            public List<string> disabledList = new List<string>();
            public List<string> clearRaycastList = new List<string>();
        }

        [Serializable]
        private class Reports
        {
            public List<Report> screens = new List<Report>();
        }

        /// <summary>One entry in a game node's child order: a decor copy to make or a direct child of the game node.</summary>
        private struct Entry
        {
            public Transform Source;
            public bool Shallow;
            public Transform GameChild;
        }

        private class Ctx
        {
            public Job Job;
            public ScreenJob Screen;
            public Report Report;
            public RectTransform ImpCanvas, GameCanvas;
            public Transform ImpRoot, GameRoot;
            public readonly Dictionary<int, NodeJob> Nodes = new Dictionary<int, NodeJob>();
            public readonly Dictionary<int, List<int>> Children = new Dictionary<int, List<int>>();
            public readonly Dictionary<int, Transform> Imp = new Dictionary<int, Transform>();
            public readonly Dictionary<Transform, int> NodeOf = new Dictionary<Transform, int>();
            public readonly Dictionary<int, Transform> Game = new Dictionary<int, Transform>();
            public readonly Dictionary<Transform, int> Primary = new Dictionary<Transform, int>();
            public readonly Dictionary<int, HashSet<Transform>> SubTargets = new Dictionary<int, HashSet<Transform>>();
            public readonly HashSet<Transform> Kept = new HashSet<Transform>();
            public readonly HashSet<Transform> Decor = new HashSet<Transform>();
            public readonly HashSet<Transform> LayoutDriven = new HashSet<Transform>();
            public readonly HashSet<RectTransform> FitParents = new HashSet<RectTransform>();
            public readonly Dictionary<Object, Object> Copies = new Dictionary<Object, Object>();
            public readonly Dictionary<string, Dictionary<string, string>> ContentIndex = new Dictionary<string, Dictionary<string, string>>();
        }

        private static Dictionary<string, List<Font>> s_FontsByFamily;

        #region Public

        /// <summary>Batch entry: reads the job at <c>FCB_SKIN_JOB</c>, writes &lt;output&gt;/&lt;screen&gt;.report.json, exits 1 when a screen fails.</summary>
        public static void Run()
        {
            var code = 0;
            try
            {
                var jobPath = Environment.GetEnvironmentVariable(JobEnv);
                if (string.IsNullOrEmpty(jobPath) || !File.Exists(jobPath)) throw new Exception($"{JobEnv} names no job file: {jobPath}");
                if (SkinJob(File.ReadAllText(jobPath)).screens.Any(r => !r.ok)) code = 1;
            }
            catch (Exception e)
            {
                Debug.LogError($"{Log} {e}");
                code = 1;
            }

            Debug.Log($"{Log} exit {code}");
            if (Application.isBatchMode) EditorApplication.Exit(code);
        }

        /// <summary>Skins every screen of a job (JSON) in the open Editor; writes and returns the reports.</summary>
        public static string SkinJson(string jobJson) => JsonUtility.ToJson(SkinJob(jobJson), true);

        private static Reports SkinJob(string jobJson)
        {
            var job = JsonUtility.FromJson<Job>(jobJson);
            if (string.IsNullOrEmpty(job.artFolder)) throw new Exception("job has no artFolder");
            if (string.IsNullOrEmpty(job.importRoot)) throw new Exception("job has no importRoot");
            Directory.CreateDirectory(job.output);
            s_FontsByFamily = null;
            var reports = new Reports();
            foreach (var screen in job.screens ?? Array.Empty<ScreenJob>())
            {
                var report = SkinScreen(job, screen);
                reports.screens.Add(report);
                File.WriteAllText(System.IO.Path.Combine(job.output, screen.screen + ".report.json"), JsonUtility.ToJson(report, true));
                Debug.Log($"{Log} {screen.screen}: {(report.ok ? "OK" : "FAILED")} — {report.counts.mapped} mapped, " +
                          $"{report.counts.decor} decor, {report.counts.disabled} off, {report.unresolved.Count} unresolved");
            }
            return reports;
        }

        #endregion

        #region Screen

        private static Report SkinScreen(Job job, ScreenJob screen)
        {
            var ctx = new Ctx { Job = job, Screen = screen, Report = new Report { screen = screen.screen, game = screen.game, dryRun = job.dryRun } };
            var importedAsset = AssetDatabase.LoadAssetAtPath<GameObject>(screen.imported);
            if (importedAsset == null) throw new Exception("No imported prefab " + screen.imported);

            var frameNode = screen.nodes[0];
            ctx.ImpCanvas = MakeCanvas("FcbSkinImported", frameNode);
            var imp = (GameObject)PrefabUtility.InstantiatePrefab(importedAsset, ctx.ImpCanvas);
            PrefabUtility.UnpackPrefabInstance(imp, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
            ctx.ImpRoot = imp.transform;
            Stretch((RectTransform)ctx.ImpRoot);
            Settle((RectTransform)ctx.ImpRoot);

            var game = PrefabUtility.LoadPrefabContents(screen.game);
            var gameRt = (RectTransform)game.transform;
            var saved = new RectState(gameRt);
            try
            {
                ctx.GameCanvas = MakeCanvas("FcbSkinGame", frameNode);
                SceneManager.MoveGameObjectToScene(ctx.GameCanvas.gameObject, game.scene);
                gameRt.SetParent(ctx.GameCanvas, false);
                Stretch(gameRt);
                ctx.GameRoot = gameRt;
                RemoveOldDecor(ctx);
                Settle(gameRt);

                Index(ctx);
                ResolveImported(ctx);
                ResolveGame(ctx);
                ResolveKeep(ctx);

                foreach (var id in ctx.Primary.Values.Where(id => !ctx.Imp.ContainsKey(id)).ToList())
                {
                    ctx.Report.unresolved.Add($"import of tagged layer: {ctx.Nodes[id].name} (#{id})");
                    ctx.Primary.Remove(ctx.Game[id]);
                }
                var primaries = ctx.Primary.Values.OrderBy(id => Depth(ctx.Game[id], ctx.GameRoot)).ThenBy(id => Order(ctx, id)).ToList();
                ApplyRects(ctx, primaries);
                ApplyFrameFit(ctx);
                foreach (var id in primaries) ApplyGraphic(ctx, id);
                foreach (var id in primaries) ApplyDecor(ctx, id);
                foreach (var id in primaries) DisableLeftovers(ctx, id);
                Settle(gameRt);
                MeasureRects(ctx, primaries);

                // A screen with unresolved tags is not saved: copying its assets would only leave orphans in the art folder
                if (!job.dryRun && ctx.Report.unresolved.Count == 0)
                {
                    CopyAssets(ctx);
                    CheckRefs(ctx);
                }

                ctx.Report.ok = ctx.Report.unresolved.Count == 0 && ctx.Report.leftRefs.Count == 0;
                gameRt.SetParent(null, false);
                saved.Restore(gameRt);
                if (!job.dryRun && ctx.Report.ok)
                {
                    PrefabUtility.SaveAsPrefabAsset(game, screen.game, out var success);
                    if (!success)
                    {
                        ctx.Report.ok = false;
                        ctx.Report.warnings.Add("saving the prefab failed: " + screen.game);
                    }
                }
                else if (!job.dryRun) ctx.Report.warnings.Add("not passed, prefab NOT saved");
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(game);
                Object.DestroyImmediate(ctx.ImpCanvas.gameObject);
            }

            return ctx.Report;
        }

        private static void Index(Ctx ctx)
        {
            foreach (var node in ctx.Screen.nodes)
            {
                ctx.Nodes[node.id] = node;
                if (node.parent == 0) continue;
                if (!ctx.Children.TryGetValue(node.parent, out var list)) ctx.Children[node.parent] = list = new List<int>();
                list.Add(node.id);
            }
            ctx.Report.counts.nodes = ctx.Screen.nodes.Length;
        }

        /// <summary>The importer names GameObjects after layers in child order: the nth child of that name under the parent's GameObject.</summary>
        private static void ResolveImported(Ctx ctx)
        {
            var topLeft = TopLeft(ctx.ImpCanvas);
            foreach (var node in ctx.Screen.nodes)
            {
                Transform t;
                if (node.parent == 0) t = ctx.ImpRoot;
                else
                {
                    t = null;
                    if (ctx.Imp.TryGetValue(node.parent, out var parent))
                    {
                        t = NthChild(parent, node.name, node.nth);
                        // An instance rendered as one image (a vector icon) has no GameObject per inner layer: use the parent's
                        if (t == null && ctx.Nodes.TryGetValue(node.parent, out var pn) && !pn.rotated && Inside(node, pn))
                        {
                            t = parent;
                            ctx.Report.warnings.Add($"import {node.name} (#{node.id}) merged into {parent.name} by the import → using {parent.name}");
                        }
                    }
                }
                if (t == null)
                {
                    ctx.Report.unresolved.Add($"import: {node.name} (#{node.id})");
                    continue;
                }

                ctx.Imp[node.id] = t;
                // A child merged into its parent keeps the parent as owner (else the parent, tagged elsewhere, would count as decor: drawn twice)
                if (!ctx.NodeOf.ContainsKey(t)) ctx.NodeOf[t] = node.id;
                if (node.rotated || node.parent == 0) continue;

                var r = WorldRect((RectTransform)t);
                var err = Mathf.Max(Mathf.Abs(r.xMin - (topLeft.x + node.x)), Mathf.Abs(r.yMax - (topLeft.y - node.y)),
                    Mathf.Abs(r.width - node.w), Mathf.Abs(r.height - node.h));
                if (err > ImportTolerance) ctx.Report.warnings.Add($"import {Path(t, ctx.ImpRoot)} is {err:0.#} px off the FigCraft layer");
            }
        }

        private static void ResolveGame(Ctx ctx)
        {
            var rootName = ctx.GameRoot.name;
            foreach (var node in ctx.Screen.nodes)
            {
                Transform t;
                if (node.parent == 0) t = ctx.GameRoot;
                else if (string.IsNullOrEmpty(node.unity)) continue;
                else if (node.unity == rootName) t = ctx.GameRoot;
                else if (node.unity.StartsWith(rootName + "/", StringComparison.Ordinal)) t = ctx.GameRoot.Find(node.unity.Substring(rootName.Length + 1));
                else
                {
                    var anchor = node.anchor == 0 || node.anchor == ctx.Screen.nodes[0].id ? ctx.GameRoot :
                        ctx.Game.TryGetValue(node.anchor, out var a) ? a : null;
                    t = anchor == null ? null : FindBySuffix(anchor, node.unity);
                }

                if (t == null)
                {
                    ctx.Report.unresolved.Add($"game: {node.unity} (layer {node.name} #{node.id})");
                    continue;
                }

                ctx.Game[node.id] = t;
                ctx.Report.counts.mapped++;
                if (!ctx.Primary.TryGetValue(t, out var owner)) ctx.Primary[t] = node.id;
                // The frame owns the prefab root; a layer naming the root too (a full-frame container) only anchors its children
                else if (t == ctx.GameRoot) { }
                else if (!ctx.Nodes[owner].visible && node.visible)
                {
                    // Two layers name one game node: the visible one wins (a hidden winner turns the visible one into fixed decor text over the game label)
                    ctx.Primary[t] = node.id;
                    ctx.Report.warnings.Add($"{Path(t, ctx.GameRoot)}: hidden layer {ctx.Nodes[owner].name} and visible layer {node.name} both name it — using the visible one");
                }
                // A frame and a layer inside it may both name one node (a container and its Bg); two unrelated layers are a tagging slip
                else if (ctx.Nodes[owner].visible && node.visible && !IsAncestor(ctx, owner, node.id))
                    ctx.Report.warnings.Add($"{Path(t, ctx.GameRoot)}: {ctx.Nodes[owner].name} (#{owner}) and {node.name} (#{node.id}) both name it — using {ctx.Nodes[owner].name}");
                // A Graphic an earlier skin turned off (no layer named it then) is turned back on: a visible tagged layer means the game uses it
                if (node.visible && t.TryGetComponent(out Graphic was) && !was.enabled)
                {
                    was.enabled = true;
                    ctx.Report.warnings.Add($"{Path(t, ctx.GameRoot)}: {was.GetType().Name} turned off by an earlier skin is back on");
                }
                if (!node.visible) ctx.Report.warnings.Add($"hidden layer {node.name} names {Path(t, ctx.GameRoot)} (the game keeps its on / off state)");
            }
            ctx.Report.counts.gameTargets = ctx.Primary.Count;

            // Game targets (game nodes of primaries) inside each FigCraft branch, leaves first
            for (var i = ctx.Screen.nodes.Length - 1; i >= 0; i--)
            {
                var node = ctx.Screen.nodes[i];
                var set = new HashSet<Transform>();
                if (IsPrimary(ctx, node.id)) set.Add(ctx.Game[node.id]);
                if (ctx.Children.TryGetValue(node.id, out var kids))
                    foreach (var k in kids)
                        set.UnionWith(ctx.SubTargets[k]);
                ctx.SubTargets[node.id] = set;
            }
        }

        private static void ResolveKeep(Ctx ctx)
        {
            var rootName = ctx.GameRoot.name;
            foreach (var raw in ctx.Screen.keep ?? Array.Empty<string>())
            {
                var path = raw.StartsWith(rootName + "/", StringComparison.Ordinal) ? raw.Substring(rootName.Length + 1) : raw;
                var t = path == rootName ? ctx.GameRoot : ctx.GameRoot.Find(path);
                if (t == null) ctx.Report.unresolved.Add("unityKeep: " + raw);
                else ctx.Kept.Add(t);
            }
            var names = new HashSet<string>(ctx.Screen.keepNames ?? Array.Empty<string>());
            foreach (var t in ctx.GameRoot.GetComponentsInChildren<Transform>(true))
                if (names.Contains(t.name)) ctx.Kept.Add(t);
        }

        #endregion

        #region Rect, graphic, text

        private static void ApplyRects(Ctx ctx, List<int> primaries)
        {
            var depth = -1;
            foreach (var id in primaries)
            {
                var g = ctx.Game[id];
                if (g == ctx.GameRoot) continue;

                var d = Depth(g, ctx.GameRoot);
                if (d != depth)
                {
                    // A resized parent: rebuild the layout of the level below before measuring it
                    Settle((RectTransform)ctx.GameRoot);
                    depth = d;
                }

                var src = (RectTransform)ctx.Imp[id];
                var dst = (RectTransform)g;
                var target = WorldRect(src);
                var group = dst.parent != null ? dst.parent.GetComponent<LayoutGroup>() : null;
                var ignore = dst.TryGetComponent(out LayoutElement el) && el.ignoreLayout;
                if (group != null && group.enabled && !ignore)
                {
                    if (el == null) el = dst.gameObject.AddComponent<LayoutElement>();
                    el.minWidth = el.preferredWidth = target.width;
                    el.minHeight = el.preferredHeight = target.height;
                    ctx.LayoutDriven.Add(dst);
                    ctx.Report.counts.layoutDriven++;
                    ctx.Report.layout.Add($"{Path(dst, ctx.GameRoot)}: {group.GetType().Name} on the parent places it → LayoutElement {target.width:0}×{target.height:0}");
                }
                else
                {
                    // skin "rect" keeps the game sprite and the game rotation (a Back chevron turned 180°); a turn about the centre keeps the rect
                    var keepTurn = ctx.Nodes[id].skin == "rect" && dst.localRotation != Quaternion.identity;
                    // An AspectRatioFitter (a full-screen backdrop) drives the rect at run time over FigCraft's: off unless skin "rect"
                    if (ctx.Nodes[id].skin != "rect" && dst.TryGetComponent(out AspectRatioFitter fitterAr) && fitterAr.enabled)
                    {
                        fitterAr.enabled = false;
                        ctx.Report.layout.Add($"{Path(dst, ctx.GameRoot)}: AspectRatioFitter off — the FigCraft rect wins");
                    }
                    dst.localScale = src.localScale;
                    if (!keepTurn) dst.localRotation = src.localRotation;
                    ScreenAnchors(ctx, dst, src, target, out var anchorMin, out var anchorMax);
                    var pivot = keepTurn ? new Vector2(0.5f, 0.5f) : src.pivot;
                    // Bottom-anchored: bottom pivot, so a panel the game grows at run time (a list) grows upward and the CTA row keeps its place
                    if (!keepTurn && anchorMin.y == 0f && anchorMax.y == 0f) pivot.y = 0f;
                    // An ancestor is placed by a game layout group: its skin-time position is not its run-time one (a list
                    // whose rows the game shows / hides, a centre-pivot content sized by a fitter). Keep the offset from that
                    // ancestor's top-left, not the world position, or every layer under it carries the drift into every row.
                    PlaceLike(dst, anchorMin, anchorMax, pivot, src, LayoutShift(ctx, dst.parent));
                }

                if (dst.TryGetComponent(out ContentSizeFitter fitter) && fitter.enabled)
                    ctx.Report.layout.Add($"{Path(dst, ctx.GameRoot)}: ContentSizeFitter drives the size (kept)");
                ctx.Report.counts.rects++;
            }
        }

        /// <summary>
        ///     A game canvas scales with the screen: the design frame (e.g. 1080 × 2400) is wider on 9:16 and taller on long
        ///     phones. A layer left on the default constraint (left / top → a top-left point anchor) inside a parent that spans
        ///     the frame on that axis would stick to the corner: the screen shifts left and a strip has no dim or tap-out. Per
        ///     axis: spans the frame → stretch; else centred horizontally, and anchored to the bottom when its centre is in the
        ///     lower half (the CTA row stays in thumb reach), to the top otherwise. A constraint set in FigCraft (an anchor other
        ///     than the top-left point) wins. Applies only on screens of the job's design size.
        /// </summary>
        private static void ScreenAnchors(Ctx ctx, RectTransform dst, RectTransform src, Rect target, out Vector2 anchorMin, out Vector2 anchorMax)
        {
            anchorMin = src.anchorMin;
            anchorMax = src.anchorMax;
            if (anchorMin != DefaultAnchor || anchorMax != DefaultAnchor || !(dst.parent is RectTransform parent)) return;
            // A small frame (an item cell, a card) is not a screen: its parent or a layout sets its size at run time
            if (!IsScreen(ctx)) return;

            var frame = WorldRect((RectTransform)ctx.GameRoot);
            var p = WorldRect(parent);
            if (Spans(p.xMin, p.xMax, frame.xMin, frame.xMax))
            {
                var full = Spans(target.xMin, target.xMax, frame.xMin, frame.xMax);
                anchorMin.x = full ? 0f : 0.5f;
                anchorMax.x = full ? 1f : 0.5f;
            }
            if (Spans(p.yMin, p.yMax, frame.yMin, frame.yMax))
            {
                var full = Spans(target.yMin, target.yMax, frame.yMin, frame.yMax);
                var edge = target.center.y < frame.center.y ? 0f : 1f;
                anchorMin.y = full ? 0f : edge;
                anchorMax.y = full ? 1f : edge;
                if (!full && parent != ctx.GameRoot) ctx.FitParents.Add(parent);
            }
        }

        private static bool IsScreen(Ctx ctx)
        {
            var frameNode = ctx.Screen.nodes[0];
            return Mathf.Abs(frameNode.w - ctx.Job.designWidth) <= ImportTolerance && Mathf.Abs(frameNode.h - ctx.Job.designHeight) <= ImportTolerance;
        }

        /// <summary>
        ///     Top and bottom blocks (<see cref="ScreenAnchors" />) overlap when a safe area makes the page shorter than the design
        ///     height (notch phones): <see cref="FrameFit" /> on the highest layer holding them scales the page evenly instead.
        /// </summary>
        private static void ApplyFrameFit(Ctx ctx)
        {
            foreach (var page in ctx.FitParents)
            {
                var nested = false;
                for (var t = page.parent; t != null && t != ctx.GameRoot; t = t.parent)
                    if (t is RectTransform rt && ctx.FitParents.Contains(rt)) nested = true;
                if (nested) continue;

                if (!page.TryGetComponent(out FrameFit fit)) fit = page.gameObject.AddComponent<FrameFit>();
                fit.designHeight = ctx.Job.designHeight;
                ctx.Report.layout.Add($"{Path(page, ctx.GameRoot)}: FrameFit — scales evenly when the parent is shorter than {ctx.Job.designHeight:0}");
            }
        }

        private static bool Spans(float min, float max, float frameMin, float frameMax) =>
            Mathf.Abs(min - frameMin) <= ImportTolerance && Mathf.Abs(max - frameMax) <= ImportTolerance;

        private static void ApplyGraphic(Ctx ctx, int id)
        {
            var g = ctx.Game[id];
            if (g == ctx.GameRoot || ctx.Nodes[id].skin == "rect") return;

            var src = ctx.Imp[id];
            var srcImage = src.GetComponent<Image>();
            var srcRaw = src.GetComponent<RawImage>();
            var srcText = src.GetComponent<TMP_Text>();
            var dstGraphic = g.GetComponent<Graphic>();
            var path = Path(g, ctx.GameRoot);

            if (src.TryGetComponent(out CanvasGroup srcGroup))
            {
                if (!g.TryGetComponent(out CanvasGroup dstGroup)) dstGroup = g.gameObject.AddComponent<CanvasGroup>();
                dstGroup.alpha = srcGroup.alpha;
            }

            if (srcImage != null)
            {
                if (dstGraphic == null) dstGraphic = g.gameObject.AddComponent<Image>();
                if (dstGraphic is Image dstImage)
                {
                    CopyImage(srcImage, dstImage);
                    CopyMask(src, g);
                    ctx.Report.counts.graphics++;
                }
                else
                {
                    // One GameObject holds one Graphic: the FigCraft image becomes decor under the game's text / image
                    var copy = CopyDecor(ctx, src, g, true);
                    copy.SetAsFirstSibling();
                    ctx.Report.warnings.Add($"{path}: has a {dstGraphic.GetType().Name}, the FigCraft image becomes decor {copy.name}");
                }
            }
            else if (srcRaw != null)
            {
                if (dstGraphic is RawImage dstRaw)
                {
                    dstRaw.texture = srcRaw.texture;
                    dstRaw.uvRect = srcRaw.uvRect;
                    dstRaw.color = srcRaw.color;
                    dstRaw.material = srcRaw.material;
                    dstRaw.enabled = true;
                    ctx.Report.counts.graphics++;
                }
                else ctx.Report.warnings.Add($"{path}: FigCraft has a RawImage, the game {(dstGraphic ? "a " + dstGraphic.GetType().Name : "no Graphic")} — skipped");
            }
            else if (srcText == null && dstGraphic is Image keepImage)
            {
                Quiet(ctx, keepImage);
            }

            if (srcText != null)
            {
                if (dstGraphic is TMP_Text dstText)
                {
                    CopyText(ctx, srcText, dstText);
                    ctx.Report.counts.texts++;
                }
                else if (dstGraphic is Text dstLegacy)
                {
                    CopyLegacyText(srcText, dstLegacy, ctx.Nodes[id]);
                    ctx.Report.counts.texts++;
                }
                else ctx.Report.warnings.Add($"{path}: FigCraft has a text, the game {(dstGraphic ? "a " + dstGraphic.GetType().Name : "no Graphic")} — text style not applied");
            }
        }

        /// <summary>A FigCraft clip frame is an Image plus a Mask that hides it: without the Mask the (white) frame image covers the area.</summary>
        private static void CopyMask(Transform src, Transform dst)
        {
            if (!src.TryGetComponent(out Mask srcMask)) return;
            if (!dst.TryGetComponent(out Mask dstMask)) dstMask = dst.gameObject.AddComponent<Mask>();
            dstMask.showMaskGraphic = srcMask.showMaskGraphic;
            dstMask.enabled = srcMask.enabled;
        }

        private static void CopyImage(Image src, Image dst)
        {
            // A Filled game image (a timer, a progress bar) keeps how it fills: only the sprite and colour change
            var keepFill = dst.type == Image.Type.Filled && src.type != Image.Type.Filled;
            dst.sprite = src.sprite;
            dst.overrideSprite = null;
            dst.color = src.color;
            dst.material = src.material == src.defaultMaterial ? null : src.material;
            dst.pixelsPerUnitMultiplier = src.pixelsPerUnitMultiplier;
            dst.preserveAspect = src.preserveAspect;
            dst.useSpriteMesh = src.useSpriteMesh;
            dst.enabled = true;
            if (keepFill) return;

            dst.type = src.type;
            dst.fillCenter = src.fillCenter;
            dst.fillMethod = src.fillMethod;
            dst.fillAmount = src.fillAmount;
            dst.fillOrigin = src.fillOrigin;
            dst.fillClockwise = src.fillClockwise;
        }

        /// <summary>FigCraft's text style; the game's content and localization components stay.</summary>
        private static void CopyText(Ctx ctx, TMP_Text src, TMP_Text dst)
        {
            dst.font = src.font;
            dst.fontSharedMaterial = src.fontSharedMaterial;
            dst.fontSize = src.fontSize;
            dst.enableAutoSizing = src.enableAutoSizing;
            dst.fontSizeMin = src.fontSizeMin;
            dst.fontSizeMax = src.fontSizeMax;
            dst.color = src.color;
            dst.enableVertexGradient = src.enableVertexGradient;
            dst.colorGradient = src.colorGradient;
            // A text case style imports as UpperCase and holds for the game's strings; a sample typed in capitals
            // without one would not, so it gets UpperCase too (the game's localized strings are mixed case)
            dst.fontStyle = src.fontStyle;
            var sample = src.text ?? string.Empty;
            if (sample != sample.ToLowerInvariant() && sample == sample.ToUpperInvariant() && (dst.fontStyle & FontStyles.SmallCaps) == 0)
                dst.fontStyle |= FontStyles.UpperCase;
            dst.alignment = src.alignment;
            dst.characterSpacing = src.characterSpacing;
            dst.fontFeatures = new List<OTL_FeatureTag>(src.fontFeatures);
            dst.wordSpacing = src.wordSpacing;
            dst.lineSpacing = src.lineSpacing;
            dst.paragraphSpacing = src.paragraphSpacing;
            var tall = ctx.Job.wrapMinLines > 0f && src.rectTransform.rect.height >= ctx.Job.wrapMinLines * src.fontSize;
            dst.textWrappingMode = tall ? TextWrappingModes.Normal : src.textWrappingMode;
            dst.overflowMode = src.overflowMode;
            dst.margin = src.margin;
        }

        /// <summary>
        ///     FigCraft's text style on a legacy Text: the font is the project's TTF of the design family (e.g. a family
        ///     extended for one language), else the source TTF of the TMP font; size, colour, alignment. Content stays.
        /// </summary>
        private static void CopyLegacyText(TMP_Text src, Text dst, NodeJob node)
        {
            var font = FamilyFont(node.fontFamily, node.fontStyle) ?? SourceFont(src.font);
            if (font != null) dst.font = font;
            dst.fontStyle = FontStyle.Normal;
            dst.fontSize = Mathf.RoundToInt(src.fontSize);
            dst.resizeTextForBestFit = src.enableAutoSizing;
            dst.resizeTextMinSize = Mathf.RoundToInt(src.fontSizeMin);
            dst.resizeTextMaxSize = Mathf.RoundToInt(src.fontSize);
            dst.color = src.color;
            dst.alignment = LegacyAnchor(src.alignment);
            dst.horizontalOverflow = src.textWrappingMode == TextWrappingModes.NoWrap ? HorizontalWrapMode.Overflow : HorizontalWrapMode.Wrap;
            dst.verticalOverflow = VerticalWrapMode.Overflow;
            dst.lineSpacing = 1f;
            dst.enabled = true;
            // Shadow / outline / gradient effects of an older kit would draw over the FigCraft style (doubled text)
            foreach (var effect in dst.GetComponents<BaseMeshEffect>()) effect.enabled = false;
        }

        /// <summary>A TTF in the project whose name table family is <paramref name="family" />; with several, the one named for the style.</summary>
        private static Font FamilyFont(string family, string style)
        {
            if (string.IsNullOrEmpty(family)) return null;
            if (s_FontsByFamily == null)
            {
                s_FontsByFamily = new Dictionary<string, List<Font>>(StringComparer.OrdinalIgnoreCase);
                foreach (var guid in AssetDatabase.FindAssets("t:Font"))
                {
                    var path = AssetDatabase.GUIDToAssetPath(guid);
                    if (!(AssetImporter.GetAtPath(path) is TrueTypeFontImporter importer) || string.IsNullOrEmpty(importer.fontTTFName)) continue;
                    var font = AssetDatabase.LoadAssetAtPath<Font>(path);
                    if (font == null) continue;
                    if (!s_FontsByFamily.TryGetValue(importer.fontTTFName, out var list)) s_FontsByFamily[importer.fontTTFName] = list = new List<Font>();
                    list.Add(font);
                }
            }
            if (!s_FontsByFamily.TryGetValue(family, out var fonts) || fonts.Count == 0) return null;
            if (fonts.Count == 1 || string.IsNullOrEmpty(style)) return fonts[0];
            var compact = style.Replace(" ", string.Empty);
            return fonts.FirstOrDefault(f => f.name.Replace(" ", string.Empty).IndexOf(compact, StringComparison.OrdinalIgnoreCase) >= 0) ?? fonts[0];
        }

        /// <summary>The TTF behind a TMP font. Font assets often keep only its GUID (m_SourceFontFileGUID).</summary>
        private static Font SourceFont(TMP_FontAsset asset)
        {
            if (asset == null) return null;

            var so = new SerializedObject(asset);
            if (so.FindProperty("m_SourceFontFile")?.objectReferenceValue is Font direct) return direct;

            var guid = so.FindProperty("m_SourceFontFileGUID")?.stringValue;
            return string.IsNullOrEmpty(guid) ? null : AssetDatabase.LoadAssetAtPath<Font>(AssetDatabase.GUIDToAssetPath(guid));
        }

        private static TextAnchor LegacyAnchor(TextAlignmentOptions a)
        {
            var h = (HorizontalAlignmentOptions)((int)a & 0xFF);
            var v = (VerticalAlignmentOptions)((int)a & 0xFF00);
            var col = h == HorizontalAlignmentOptions.Right ? 2 : h == HorizontalAlignmentOptions.Center || h == HorizontalAlignmentOptions.Geometry ? 1 : 0;
            var row = v == VerticalAlignmentOptions.Bottom ? 2 : v == VerticalAlignmentOptions.Top ? 0 : 1;
            return (TextAnchor)(row * 3 + col);
        }

        /// <summary>A game image the design no longer has: kept as a clear touch area when it takes touches (raycastTarget / Selectable), else off.</summary>
        private static void Quiet(Ctx ctx, Graphic graphic)
        {
            if (graphic is Image image && (image.raycastTarget || image.GetComponent<Selectable>() != null))
            {
                image.sprite = null;
                image.overrideSprite = null;
                var c = image.color;
                c.a = 0f;
                image.color = c;
                image.raycastTarget = true;
                image.enabled = true;
                ctx.Report.counts.clearRaycast++;
                ctx.Report.clearRaycastList.Add(Path(image.transform, ctx.GameRoot));
                return;
            }
            if (!graphic.enabled) return;

            graphic.enabled = false;
            ctx.Report.counts.disabled++;
            ctx.Report.disabledList.Add($"{Path(graphic.transform, ctx.GameRoot)} ({graphic.GetType().Name})");
        }

        #endregion

        #region Decor, leftovers

        private static void ApplyDecor(Ctx ctx, int id)
        {
            var g = ctx.Game[id];
            if (ctx.Nodes[id].skin == "rect") return;

            var entries = new List<Entry>();
            Collect(ctx, ctx.Imp[id], g, entries);

            var order = new List<Transform>();
            foreach (var e in entries)
            {
                var t = e.GameChild != null ? e.GameChild : CopyDecor(ctx, e.Source, g, e.Shallow);
                if (!order.Contains(t)) order.Add(t);
            }
            if (order.Count == 0) return;

            var rest = g.Cast<Transform>().Where(c => !order.Contains(c)).ToList();
            // Decor of an image that met a Graphic (ApplyGraphic) goes to the bottom. A game child the design lacks (a run-time
            // scene blur) keeps its side of the first designed game child: before it stays under, after it stays over.
            // A node with only decor under it in the design (a button face from a kit instance) keeps the game children on top.
            var firstDesigned = order.Where(t => !ctx.Decor.Contains(t)).Select(t => t.GetSiblingIndex()).DefaultIfEmpty(-1).Min();
            var extra = rest.Where(c => !ctx.Decor.Contains(c)).ToList();
            order.InsertRange(0, extra.Where(c => c.GetSiblingIndex() < firstDesigned));
            order.InsertRange(0, rest.Where(c => ctx.Decor.Contains(c)));
            order.AddRange(extra.Where(c => c.GetSiblingIndex() >= firstDesigned));
            Reorder(ctx, g, order);
        }

        /// <summary>Children of a FigCraft layer under game node <paramref name="g" />, in FigCraft order: decor to copy, or a direct child of g that leads to another node.</summary>
        private static void Collect(Ctx ctx, Transform src, Transform g, List<Entry> entries)
        {
            foreach (Transform child in src)
            {
                if (!ctx.NodeOf.TryGetValue(child, out var cid))
                {
                    entries.Add(new Entry { Source = child });
                    continue;
                }

                if (IsPrimary(ctx, cid) && ctx.Game[cid] != g)
                {
                    var direct = DirectChild(g, ctx.Game[cid]);
                    if (direct != null) entries.Add(new Entry { GameChild = direct });
                    continue;
                }

                var targets = new HashSet<Transform>(ctx.SubTargets[cid]);
                targets.Remove(g);
                if (targets.Count == 0)
                {
                    entries.Add(new Entry { Source = child });
                    continue;
                }

                // An untagged FigCraft frame holding tagged layers: its own image becomes decor, its children are taken at g's level
                if (child.GetComponent<Graphic>() != null) entries.Add(new Entry { Source = child, Shallow = true });
                Collect(ctx, child, g, entries);
            }
        }

        /// <summary>Removes the decor of an earlier skin (the prefab was not rebuilt): else this run adds new copies and the old ones stay, turned off.</summary>
        private static void RemoveOldDecor(Ctx ctx)
        {
            var old = ctx.GameRoot.GetComponentsInChildren<Transform>(true)
                .Where(t => t != ctx.GameRoot && t.name.StartsWith(DecorPrefix, StringComparison.Ordinal) && Movable(t)
                            && (t.parent == null || !t.parent.name.StartsWith(DecorPrefix, StringComparison.Ordinal)))
                .ToList();
            foreach (var t in old) Object.DestroyImmediate(t.gameObject);
            if (old.Count > 0) ctx.Report.warnings.Add($"removed {old.Count} old decor");
        }

        private static Transform CopyDecor(Ctx ctx, Transform src, Transform g, bool shallow)
        {
            var copy = Object.Instantiate(src.gameObject, g);
            copy.name = DecorPrefix + src.name;
            if (shallow)
                for (var i = copy.transform.childCount - 1; i >= 0; i--)
                    Object.DestroyImmediate(copy.transform.GetChild(i).gameObject);

            foreach (var c in copy.GetComponentsInChildren<Component>(true)
                         .Where(c => c is MonoBehaviour && (c is Selectable || IsBridge(c))).ToList())
                Object.DestroyImmediate(c);
            foreach (var graphic in copy.GetComponentsInChildren<Graphic>(true)) graphic.raycastTarget = false;

            var rt = (RectTransform)copy.transform;
            var srcRt = (RectTransform)src;
            rt.localScale = srcRt.localScale;
            rt.localRotation = srcRt.localRotation;
            var shift = LayoutShift(ctx, g);
            PlaceLike(rt, srcRt.anchorMin, srcRt.anchorMax, srcRt.pivot, srcRt, shift);
            // Decor inside a sibling game block anchors to that block, not to the parent's top-left: a block anchored to the
            // bottom or centre moves with the aspect ratio and a corner-anchored decor would drift off it
            var host = srcRt.anchorMin == DefaultAnchor && srcRt.anchorMax == DefaultAnchor ? HostSibling(ctx, g, rt) : null;
            if (host != null) PlaceLike(rt, host.anchorMin, host.anchorMax, srcRt.pivot, srcRt, shift);
            else if (srcRt.anchorMin == DefaultAnchor && srcRt.anchorMax == DefaultAnchor && g is RectTransform gRt
                     && Mathf.Abs(WorldRect(srcRt).center.x - WorldRect(gRt).center.x) <= ImportTolerance)
                // Decor centred on its parent: centre anchor, or a page narrowed on 9:16 shifts it off the centred blocks
                PlaceLike(rt, new Vector2(0.5f, 1f), new Vector2(0.5f, 1f), srcRt.pivot, srcRt, shift);
            if (g.GetComponent<LayoutGroup>() != null)
            {
                if (!copy.TryGetComponent(out LayoutElement el)) el = copy.AddComponent<LayoutElement>();
                el.ignoreLayout = true;
            }

            ctx.Decor.Add(copy.transform);
            ctx.Report.counts.decor++;
            return copy.transform;
        }

        /// <summary>The smallest game child of <paramref name="g" /> (point anchor other than top-left) holding the decor's centre; null = none.</summary>
        private static RectTransform HostSibling(Ctx ctx, Transform g, RectTransform decor)
        {
            var center = WorldRect(decor).center;
            RectTransform best = null;
            var bestArea = float.MaxValue;
            foreach (Transform child in g)
            {
                if (child == decor || ctx.Decor.Contains(child) || !(child is RectTransform c) || !c.gameObject.activeSelf) continue;
                if (c.anchorMin != c.anchorMax || c.anchorMin == DefaultAnchor) continue;

                var r = WorldRect(c);
                var area = r.width * r.height;
                if (!r.Contains(center) || area >= bestArea) continue;

                best = c;
                bestArea = area;
            }
            return best;
        }

        /// <summary>
        ///     Orders children as FigCraft does. Children inherited from a base prefab or variant cannot move (Unity forbids
        ///     reordering inside a prefab instance); only added children (decor, builder nodes) move, right after the entry before them.
        /// </summary>
        private static void Reorder(Ctx ctx, Transform g, List<Transform> order)
        {
            for (var i = 0; i < order.Count; i++)
            {
                var t = order[i];
                if (!Movable(t)) continue;
                t.SetSiblingIndex(i == 0 ? 0 : Mathf.Min(order[i - 1].GetSiblingIndex() + (order[i - 1].GetSiblingIndex() < t.GetSiblingIndex() ? 1 : 0), g.childCount - 1));
            }

            for (var i = 1; i < order.Count; i++)
            {
                if (order[i].GetSiblingIndex() > order[i - 1].GetSiblingIndex()) continue;
                ctx.Report.warnings.Add($"{Path(g, ctx.GameRoot)}: could not put {order[i].name} after {order[i - 1].name} (inherited from a base prefab)");
                break;
            }
        }

        private static void DisableLeftovers(Ctx ctx, int id)
        {
            if (ctx.Nodes[id].skin == "rect") return;

            var mapped = new HashSet<Transform>(ctx.Primary.Keys);
            foreach (Transform child in ctx.Game[id]) Leftover(ctx, child, mapped);
        }

        private static void Leftover(Ctx ctx, Transform t, HashSet<Transform> mapped)
        {
            if (ctx.Decor.Contains(t) || ctx.Kept.Contains(t) || mapped.Contains(t)) return;

            var ancestor = mapped.Any(m => m.IsChildOf(t));
            if (!ancestor)
                foreach (var graphic in t.GetComponents<Graphic>())
                    Quiet(ctx, graphic);
            foreach (Transform child in t) Leftover(ctx, child, mapped);
        }

        #endregion

        #region Assets

        /// <summary>Every reference into the import folder (sprite, texture, material) moves to a copy in the tracked art folder.</summary>
        private static void CopyAssets(Ctx ctx)
        {
            foreach (var c in ctx.GameRoot.GetComponentsInChildren<Component>(true))
            {
                if (c == null || c is Transform) continue;

                var so = new SerializedObject(c);
                var p = so.GetIterator();
                var changed = false;
                while (p.Next(true))
                {
                    if (p.propertyType != SerializedPropertyType.ObjectReference || p.objectReferenceValue == null) continue;

                    var copy = CopyAsset(ctx, p.objectReferenceValue);
                    if (copy == null || copy == p.objectReferenceValue) continue;

                    p.objectReferenceValue = copy;
                    changed = true;
                }
                if (changed) so.ApplyModifiedPropertiesWithoutUndo();
            }
        }

        private static Object CopyAsset(Ctx ctx, Object asset)
        {
            var path = AssetDatabase.GetAssetPath(asset);
            if (!InImportRoot(ctx, path)) return asset;
            if (ctx.Copies.TryGetValue(asset, out var done)) return done;

            Object result;
            if (asset is Sprite sprite)
            {
                var dest = CopyFile(ctx, AssetDatabase.GetAssetPath(sprite.texture), ctx.Job.artFolder);
                var sprites = AssetDatabase.LoadAllAssetsAtPath(dest).OfType<Sprite>().ToArray();
                result = sprites.Length == 1 ? sprites[0] : sprites.FirstOrDefault(s => s.name == sprite.name);
            }
            else if (asset is Material material)
            {
                var dest = CopyFile(ctx, path, ctx.Job.artFolder + "/Materials", material.name + "_");
                var copy = AssetDatabase.LoadAssetAtPath<Material>(dest);
                var so = new SerializedObject(copy);
                var p = so.GetIterator();
                var changed = false;
                while (p.Next(true))
                {
                    if (p.propertyType != SerializedPropertyType.ObjectReference || p.objectReferenceValue == null) continue;

                    var inner = CopyAsset(ctx, p.objectReferenceValue);
                    if (inner == null || inner == p.objectReferenceValue) continue;

                    p.objectReferenceValue = inner;
                    changed = true;
                }
                if (changed)
                {
                    so.ApplyModifiedPropertiesWithoutUndo();
                    AssetDatabase.SaveAssetIfDirty(copy);
                }
                result = copy;
            }
            else
            {
                var dest = CopyFile(ctx, path, ctx.Job.artFolder);
                result = AssetDatabase.LoadAllAssetsAtPath(dest).FirstOrDefault(o => o.GetType() == asset.GetType() && o.name == asset.name) ??
                         AssetDatabase.LoadAssetAtPath(dest, asset.GetType());
            }

            if (result == null) ctx.Report.leftRefs.Add($"could not copy {path} ({asset.GetType().Name} {asset.name})");
            ctx.Copies[asset] = result;
            return result;
        }

        /// <summary>
        ///     Copies a file (with its import settings, 9-slice border included) to <paramref name="folder" />, named by a hash of
        ///     content and settings; reused when that file is there, or when a file of the same bytes and settings is (the name
        ///     hash holds the source's sprite names, which differ between imports of one image).
        /// </summary>
        private static string CopyFile(Ctx ctx, string src, string folder, string prefix = "")
        {
            EnsureFolder(folder);
            var dest = $"{folder}/{prefix}{Hash(src, true)}{System.IO.Path.GetExtension(src)}";
            var same = AssetDatabase.LoadMainAssetAtPath(dest) != null ? dest : prefix.Length == 0 ? SameContent(ctx, src, folder) : null;
            if (same != null)
            {
                ctx.Report.counts.assetsReused++;
                return same;
            }
            if (!AssetDatabase.CopyAsset(src, dest)) throw new Exception($"CopyAsset {src} → {dest} failed");

            ctx.ContentIndex.Remove(folder);
            ctx.Report.counts.assetsCopied++;
            return dest;
        }

        /// <summary>A file directly in <paramref name="folder" /> with the bytes and settings of <paramref name="src" /> (single-sprite textures only).</summary>
        private static string SameContent(Ctx ctx, string src, string folder)
        {
            if (AssetDatabase.LoadAllAssetsAtPath(src).OfType<Sprite>().Count() > 1) return null;
            if (!ctx.ContentIndex.TryGetValue(folder, out var index))
            {
                index = new Dictionary<string, string>();
                foreach (var guid in AssetDatabase.FindAssets("t:Texture2D", new[] { folder }))
                {
                    var path = AssetDatabase.GUIDToAssetPath(guid);
                    if (System.IO.Path.GetDirectoryName(path)?.Replace('\\', '/') != folder) continue;
                    index[Hash(path, false) + System.IO.Path.GetExtension(path)] = path;
                }
                ctx.ContentIndex[folder] = index;
            }
            return index.TryGetValue(Hash(src, false) + System.IO.Path.GetExtension(src), out var same) ? same : null;
        }

        private static string Hash(string path, bool spriteNames)
        {
            var sb = new StringBuilder();
            if (AssetImporter.GetAtPath(path) is TextureImporter ti)
            {
                var settings = new TextureImporterSettings();
                ti.ReadTextureSettings(settings);
                sb.Append(JsonUtility.ToJson(settings)).Append(ti.spriteBorder).Append(ti.spritePixelsPerUnit).Append(ti.textureCompression)
                    .Append(ti.maxTextureSize).Append(ti.spriteImportMode);
                foreach (var sprite in AssetDatabase.LoadAllAssetsAtPath(path).OfType<Sprite>())
                    sb.Append(spriteNames ? sprite.name : string.Empty).Append(sprite.rect).Append(sprite.border).Append(sprite.pivot);
            }
            using var sha = SHA1.Create();
            var bytes = File.ReadAllBytes(path).Concat(Encoding.UTF8.GetBytes(sb.ToString())).ToArray();
            return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "").Substring(0, 16).ToLowerInvariant();
        }

        private static void CheckRefs(Ctx ctx)
        {
            foreach (var dep in EditorUtility.CollectDependencies(new Object[] { ctx.GameRoot.gameObject }))
            {
                var path = dep != null ? AssetDatabase.GetAssetPath(dep) : null;
                if (InImportRoot(ctx, path)) ctx.Report.leftRefs.Add($"{path} ({dep.GetType().Name} {dep.name})");
            }
        }

        private static void EnsureFolder(string folder)
        {
            if (AssetDatabase.IsValidFolder(folder)) return;

            var parent = System.IO.Path.GetDirectoryName(folder)?.Replace('\\', '/');
            EnsureFolder(parent);
            AssetDatabase.CreateFolder(parent, System.IO.Path.GetFileName(folder));
        }

        private static bool InImportRoot(Ctx ctx, string path) =>
            !string.IsNullOrEmpty(path) && path.StartsWith(ctx.Job.importRoot.TrimEnd('/') + "/", StringComparison.Ordinal);

        #endregion

        #region Utilities

        private static RectTransform MakeCanvas(string name, NodeJob frame)
        {
            var go = new GameObject(name, typeof(RectTransform), typeof(Canvas));
            go.GetComponent<Canvas>().renderMode = RenderMode.WorldSpace;
            var rt = (RectTransform)go.transform;
            rt.sizeDelta = new Vector2(frame.w, frame.h);
            rt.position = Vector3.zero;
            return rt;
        }

        /// <summary>Rebuilds layout deepest first, updates canvases and text meshes, so rects and ink boxes are final.</summary>
        private static void Settle(RectTransform root)
        {
            Canvas.ForceUpdateCanvases();
            var groups = root.GetComponentsInChildren<LayoutGroup>(false);
            for (var pass = 0; pass < 2; pass++)
            {
                for (var i = groups.Length - 1; i >= 0; i--) LayoutRebuilder.ForceRebuildLayoutImmediate((RectTransform)groups[i].transform);
                Canvas.ForceUpdateCanvases();
            }
            foreach (var text in root.GetComponentsInChildren<TMP_Text>(false)) text.ForceMeshUpdate(true, true);
        }

        private static void Stretch(RectTransform root)
        {
            root.anchorMin = Vector2.zero;
            root.anchorMax = Vector2.one;
            root.offsetMin = Vector2.zero;
            root.offsetMax = Vector2.zero;
            root.localScale = Vector3.one;
            root.localRotation = Quaternion.identity;
        }

        private static Vector2 TopLeft(RectTransform canvas)
        {
            var corners = new Vector3[4];
            canvas.GetWorldCorners(corners);
            return new Vector2(corners[0].x, corners[2].y);
        }

        /// <summary>World box around the rect's four corners (a turned rect: the box around it).</summary>
        private static Rect WorldRect(RectTransform rt)
        {
            var corners = new Vector3[4];
            rt.GetWorldCorners(corners);
            float xMin = float.MaxValue, yMin = float.MaxValue, xMax = float.MinValue, yMax = float.MinValue;
            foreach (var c in corners)
            {
                xMin = Mathf.Min(xMin, c.x);
                yMin = Mathf.Min(yMin, c.y);
                xMax = Mathf.Max(xMax, c.x);
                yMax = Mathf.Max(yMax, c.y);
            }
            return Rect.MinMaxRect(xMin, yMin, xMax, yMax);
        }

        /// <summary>
        ///     Sets anchors and pivot, then puts <paramref name="rt" /> where <paramref name="src" /> is: the point at
        ///     <paramref name="pivot" /> in <paramref name="src" />'s rect lands on the same world point, and the rect has
        ///     <paramref name="src" />'s size in world units. Holds for turned layers, whose world box is not their rect
        ///     (the world box is wider): set <paramref name="rt" />'s rotation and scale first.
        /// </summary>
        /// <summary>
        ///     World offset that keeps a layer under a layout-driven node where FigCraft has it relative to that node: the nearest
        ///     layout-driven ancestor of <paramref name="g" /> (itself included), its top-left now minus its FigCraft layer's.
        ///     Zero when no ancestor is layout-driven.
        /// </summary>
        private static Vector3 LayoutShift(Ctx ctx, Transform g)
        {
            for (var t = g; t != null && t != ctx.GameRoot; t = t.parent)
            {
                if (!ctx.LayoutDriven.Contains(t)) continue;

                foreach (var pair in ctx.Game)
                {
                    if (pair.Value != t || !ctx.Imp.TryGetValue(pair.Key, out var src)) continue;

                    var now = WorldRect((RectTransform)t);
                    var fig = WorldRect((RectTransform)src);
                    return new Vector3(now.xMin - fig.xMin, now.yMax - fig.yMax, 0f);
                }
                return Vector3.zero;
            }
            return Vector3.zero;
        }

        /// <summary>A layer under a layout-driven node: placed from that node's corner, its world rect follows the game layout.</summary>
        private static bool UnderLayout(Ctx ctx, Transform g)
        {
            for (var t = g.parent; t != null && t != ctx.GameRoot; t = t.parent)
                if (ctx.LayoutDriven.Contains(t)) return true;
            return false;
        }

        private static void PlaceLike(RectTransform rt, Vector2 anchorMin, Vector2 anchorMax, Vector2 pivot, RectTransform src,
            Vector3 shift = default)
        {
            rt.anchorMin = anchorMin;
            rt.anchorMax = anchorMax;
            rt.pivot = pivot;
            var parent = (RectTransform)rt.parent;
            var sr = src.rect;
            var at = src.TransformPoint(new Vector3(sr.xMin + pivot.x * sr.width, sr.yMin + pivot.y * sr.height, 0f)) + shift;
            var p = parent.InverseTransformPoint(at);
            float Ratio(float a, float b) => Mathf.Abs(b) > 1e-6f ? Mathf.Abs(a / b) : 1f;
            var size = new Vector2(sr.width * Ratio(src.lossyScale.x, rt.lossyScale.x), sr.height * Ratio(src.lossyScale.y, rt.lossyScale.y));
            var pr = parent.rect;
            var reference = new Vector2(pr.xMin + Mathf.Lerp(anchorMin.x, anchorMax.x, pivot.x) * pr.width,
                pr.yMin + Mathf.Lerp(anchorMin.y, anchorMax.y, pivot.y) * pr.height);
            rt.sizeDelta = size - Vector2.Scale(anchorMax - anchorMin, pr.size);
            rt.anchoredPosition = (Vector2)p - reference;
            var local = rt.localPosition;
            rt.localPosition = new Vector3(local.x, local.y, 0f);
        }

        private static void MeasureRects(Ctx ctx, List<int> primaries)
        {
            foreach (var id in primaries)
            {
                var g = ctx.Game[id];
                if (g == ctx.GameRoot || ctx.LayoutDriven.Contains(g)) continue;
                // placed from its layout-driven ancestor's corner: its world rect follows the game layout, not FigCraft's
                if (UnderLayout(ctx, g)) continue;

                var a = WorldRect((RectTransform)ctx.Imp[id]);
                var b = WorldRect((RectTransform)g);
                var err = Mathf.Max(Mathf.Abs(a.xMin - b.xMin), Mathf.Abs(a.yMin - b.yMin), Mathf.Abs(a.xMax - b.xMax), Mathf.Abs(a.yMax - b.yMax));
                ctx.Report.counts.maxRectError = Mathf.Max(ctx.Report.counts.maxRectError, err);
                if (err > RectTolerance) ctx.Report.warnings.Add($"{Path(g, ctx.GameRoot)}: final rect {err:0.#} px off (a game layout / fitter?)");
            }
        }

        private static Transform NthChild(Transform parent, string name, int nth)
        {
            var seen = 0;
            foreach (Transform child in parent)
            {
                if (child.name != name) continue;
                if (seen++ == nth) return child;
            }
            return null;
        }

        /// <summary>The nearest descendant (BFS) whose name path ends with <paramref name="relative" /> (relative to the nearest tagged layer).</summary>
        private static Transform FindBySuffix(Transform anchor, string relative)
        {
            var segments = relative.Split('/');
            var queue = new Queue<Transform>();
            foreach (Transform c in anchor) queue.Enqueue(c);
            while (queue.Count > 0)
            {
                var t = queue.Dequeue();
                if (EndsWith(t, anchor, segments)) return t;
                foreach (Transform c in t) queue.Enqueue(c);
            }
            return null;
        }

        private static bool EndsWith(Transform t, Transform anchor, string[] segments)
        {
            var cur = t;
            for (var i = segments.Length - 1; i >= 0; i--)
            {
                if (cur == null || cur == anchor || cur.name != segments[i]) return false;
                cur = cur.parent;
            }
            return true;
        }

        private static Transform DirectChild(Transform g, Transform descendant)
        {
            for (var t = descendant; t != null; t = t.parent)
                if (t.parent == g) return t;
            return null;
        }

        private static bool Inside(NodeJob a, NodeJob b) =>
            a.x >= b.x - ImportTolerance && a.y >= b.y - ImportTolerance &&
            a.x + a.w <= b.x + b.w + ImportTolerance && a.y + a.h <= b.y + b.h + ImportTolerance;

        private static bool Movable(Transform t) =>
            !PrefabUtility.IsPartOfPrefabInstance(t.gameObject) || PrefabUtility.IsAddedGameObjectOverride(t.gameObject);

        private static bool IsAncestor(Ctx ctx, int ancestor, int id)
        {
            for (var cur = id; ctx.Nodes.TryGetValue(cur, out var n) && n.parent != 0; cur = n.parent)
                if (n.parent == ancestor) return true;
            return false;
        }

        private static bool IsPrimary(Ctx ctx, int id) => ctx.Game.TryGetValue(id, out var t) && ctx.Primary.TryGetValue(t, out var p) && p == id;

        private static bool IsBridge(Component c) => c.GetType().Namespace?.StartsWith(BridgeNamespace, StringComparison.Ordinal) == true;

        private static int Depth(Transform t, Transform root)
        {
            var d = 0;
            for (; t != null && t != root; t = t.parent) d++;
            return d;
        }

        private static int Order(Ctx ctx, int id) => Array.FindIndex(ctx.Screen.nodes, n => n.id == id);

        private static string Path(Transform t, Transform root)
        {
            var parts = new List<string>();
            for (; t != null && t != root.parent; t = t.parent) parts.Insert(0, t.name);
            return string.Join("/", parts);
        }

        private readonly struct RectState
        {
            private readonly Vector2 m_AnchorMin, m_AnchorMax, m_Pivot, m_OffsetMin, m_OffsetMax;
            private readonly Vector3 m_Scale;
            private readonly Quaternion m_Rotation;

            public RectState(RectTransform rt)
            {
                m_AnchorMin = rt.anchorMin;
                m_AnchorMax = rt.anchorMax;
                m_Pivot = rt.pivot;
                m_OffsetMin = rt.offsetMin;
                m_OffsetMax = rt.offsetMax;
                m_Scale = rt.localScale;
                m_Rotation = rt.localRotation;
            }

            public void Restore(RectTransform rt)
            {
                rt.anchorMin = m_AnchorMin;
                rt.anchorMax = m_AnchorMax;
                rt.pivot = m_Pivot;
                rt.offsetMin = m_OffsetMin;
                rt.offsetMax = m_OffsetMax;
                rt.localScale = m_Scale;
                rt.localRotation = m_Rotation;
            }
        }

        #endregion
    }
}
