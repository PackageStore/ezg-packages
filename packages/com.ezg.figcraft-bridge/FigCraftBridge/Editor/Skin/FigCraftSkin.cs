using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using FigCraftBridge.Editor.Nodes;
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
    ///     references, text content, localization and layout components of the game stay. A tagged layer whose game node
    ///     is missing makes it; <c>component</c> adds components, <c>bind</c> fills serialized fields; every skinned node
    ///     keeps its layer id (<see cref="FigCraftNodeId" />) so the next skin matches by id first. Assets the game prefab
    ///     takes from the import folder are copied to a tracked art folder (named by content hash).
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

            /// <summary>A tagged layer whose game node is missing makes that node (else it is unresolved).</summary>
            public bool create = true;

            /// <summary>Game nodes skinned from a layer that is gone: "" = report only, "off" = deactivate, "delete" = destroy.</summary>
            public string prune = "";

            /// <summary>Report each layer's game node and every game field that references a node of the prefab (for writing bind tags).</summary>
            public bool listFields;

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
            public long id;
            public long parent;
            public string name;
            public string type;
            public int nth;
            public int depth;
            public string unity;
            public long anchor;
            public string skin;

            /// <summary>Components the game node must have (comma separated type names), added when missing.</summary>
            public string component;

            /// <summary>Serialized fields this node fills: <c>field</c>, <c>field[i]</c>, <c>field[]</c>, <c>Type.field</c>; comma separated.</summary>
            public string bind;

            /// <summary><c>design</c>: the layer's visibility turns the game node on / off (else the game keeps its state).</summary>
            public string active;

            /// <summary>A text whose width hugs its characters in FigCraft (auto width, or hug in an auto layout).</summary>
            public bool hugW;

            /// <summary>An auto layout frame that hugs its children on that axis (its padding is the hug margin).</summary>
            public bool hugFrameW, hugFrameH;

            /// <summary>The auto layout frame's padding (top, right, bottom, left); empty for other layers.</summary>
            public float[] padding;

            /// <summary>The auto layout frame's direction (<c>horizontal</c> / <c>vertical</c>), empty for other layers; with gap and alignment.</summary>
            public string line;

            public float gap;
            public string mainAlign, crossAlign;
            public bool reverseZ;

            public string fontFamily;
            public string fontStyle;
            public float x, y, w, h;
            public bool rotated;
            public bool visible = true;
        }

        [Serializable]
        public class Counts
        {
            public int nodes, mapped, gameTargets, rects, layoutDriven, graphics, texts, decor, decorInherited, disabled, clearRaycast;
            public int assetsCopied, assetsReused;
            public int matchedById, created, componentsAdded, bound, orphans, pruned;

            /// <summary>Repeated cells (a grid's 2nd … nth slot) left out of the decor: their layers name nodes another cell owns.</summary>
            public int repeats;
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
            public List<string> bindErrors = new List<string>();
            public List<string> leftRefs = new List<string>();
            public List<string> created = new List<string>();
            public List<string> bindings = new List<string>();
            public List<string> unbound = new List<string>();
            public List<string> orphans = new List<string>();
            /// <summary><c>layer id \t game path</c> per layer that landed on a game node (with <see cref="Job.listFields" />).</summary>
            public List<string> layerMap = new List<string>();
            /// <summary><c>owner path \t owner type \t field \t index (-1 = not an array) \t target path \t target type</c>, read before the skin.</summary>
            public List<string> fieldRefs = new List<string>();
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
            public readonly Dictionary<long, NodeJob> Nodes = new Dictionary<long, NodeJob>();
            public readonly Dictionary<long, List<long>> Children = new Dictionary<long, List<long>>();
            public readonly Dictionary<long, Transform> Imp = new Dictionary<long, Transform>();
            public readonly Dictionary<Transform, long> NodeOf = new Dictionary<Transform, long>();
            public readonly Dictionary<long, Transform> Game = new Dictionary<long, Transform>();
            public readonly Dictionary<long, Transform> ById = new Dictionary<long, Transform>();
            public readonly HashSet<Transform> Created = new HashSet<Transform>();
            public readonly Dictionary<long, bool> RepeatOf = new Dictionary<long, bool>();
            public readonly HashSet<(Component, string)> Bound = new HashSet<(Component, string)>();
            public long FrameId;
            public readonly Dictionary<Transform, long> Primary = new Dictionary<Transform, long>();
            public readonly Dictionary<long, HashSet<Transform>> SubTargets = new Dictionary<long, HashSet<Transform>>();
            public readonly HashSet<Transform> Kept = new HashSet<Transform>();
            public readonly HashSet<Transform> Decor = new HashSet<Transform>();

            /// <summary>Decor of an earlier skin: reused in place by name (stable object ids), the rest removed after the decor pass.</summary>
            public readonly HashSet<Transform> OldDecor = new HashSet<Transform>();
            public readonly HashSet<Transform> LayoutDriven = new HashSet<Transform>();
            public readonly HashSet<RectTransform> FitParents = new HashSet<RectTransform>();
            public readonly HashSet<LayoutGroup> LinesFromLayer = new HashSet<LayoutGroup>();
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
                          $"{report.counts.decor} decor, {report.counts.disabled} off, {report.counts.created} made, {report.counts.bound} bound, " +
                          $"{report.unresolved.Count} unresolved, {report.bindErrors.Count} bind errors");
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
                ctx.FrameId = frameNode.id;
                IndexIds(ctx);
                ResolveImported(ctx);
                ResolveGame(ctx);
                ResolveKeep(ctx);
                if (job.listFields) ListFields(ctx);
                Orphans(ctx);

                foreach (var id in ctx.Primary.Values.Where(id => !ctx.Imp.ContainsKey(id)).ToList())
                {
                    ctx.Report.unresolved.Add($"import of tagged layer: {ctx.Nodes[id].name} (#{id})");
                    ctx.Primary.Remove(ctx.Game[id]);
                }
                StampIds(ctx);
                AddComponents(ctx);
                var primaries = ctx.Primary.Values.OrderBy(id => Depth(ctx.Game[id], ctx.GameRoot)).ThenBy(id => Order(ctx, id)).ToList();
                ApplyRects(ctx, primaries);
                ApplyFrameFit(ctx);
                foreach (var id in primaries) ApplyGraphic(ctx, id);
                foreach (var id in primaries) ApplyDecor(ctx, id);
                DropOldDecor(ctx);
                foreach (var id in primaries) DisableLeftovers(ctx, id);
                WireSelectables(ctx);
                Settle(gameRt);
                MeasureRects(ctx, primaries);
                ApplyBinds(ctx);
                FindUnbound(ctx);

                // A screen with unresolved tags is not saved: copying its assets would only leave orphans in the art folder
                if (!job.dryRun && ctx.Report.unresolved.Count == 0 && ctx.Report.bindErrors.Count == 0)
                {
                    CopyAssets(ctx);
                    CheckRefs(ctx);
                }

                ctx.Report.ok = ctx.Report.unresolved.Count == 0 && ctx.Report.bindErrors.Count == 0 && ctx.Report.leftRefs.Count == 0;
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
                if (!ctx.Children.TryGetValue(node.parent, out var list)) ctx.Children[node.parent] = list = new List<long>();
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
            foreach (var node in ctx.Screen.nodes)
            {
                Transform t;
                if (node.parent == 0) t = ctx.GameRoot;
                else if (string.IsNullOrEmpty(node.unity)) continue;
                else
                {
                    var byPath = FindByTag(ctx, node);
                    // The id the last skin left wins over the path: a layer renamed or moved in FigCraft keeps its game node
                    if (ctx.ById.TryGetValue(node.id, out t))
                    {
                        ctx.Report.counts.matchedById++;
                        if (byPath != null && byPath != t)
                            ctx.Report.warnings.Add($"layer {node.name} (#{node.id}): tag {node.unity} names {Path(byPath, ctx.GameRoot)}, its id names {Path(t, ctx.GameRoot)} — using the id");
                    }
                    else t = byPath;
                    if (t == null && ctx.Job.create) t = Create(ctx, node);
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
                // `active: design` (a part a template turns on or off per screen: a popup's close button, well, second button):
                // the layer's visibility sets the node's on / off state; without it the game keeps its own
                if (node.active == "design" && ctx.Primary.TryGetValue(t, out var winner) && winner == node.id)
                {
                    if (t.gameObject.activeSelf != node.visible) t.gameObject.SetActive(node.visible);
                }
                else if (!node.visible) ctx.Report.warnings.Add($"hidden layer {node.name} names {Path(t, ctx.GameRoot)} (the game keeps its on / off state)");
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

        /// <summary>The game node a layer's <c>unity</c> tag names: a path from the prefab root, or a path suffix under the nearest tagged ancestor.</summary>
        private static Transform FindByTag(Ctx ctx, NodeJob node)
        {
            var rootName = ctx.GameRoot.name;
            if (node.unity == rootName) return ctx.GameRoot;
            if (node.unity.StartsWith(rootName + "/", StringComparison.Ordinal)) return ctx.GameRoot.Find(node.unity.Substring(rootName.Length + 1));
            var anchor = Anchor(ctx, node);
            return anchor == null ? null : FindBySuffix(anchor, node.unity);
        }

        private static Transform Anchor(Ctx ctx, NodeJob node) =>
            node.anchor == 0 || node.anchor == ctx.FrameId ? ctx.GameRoot : ctx.Game.TryGetValue(node.anchor, out var a) ? a : null;

        /// <summary>
        ///     Makes the game node a tagged layer names when the prefab lacks it: a RectTransform child named by the tag's last
        ///     segment under the node the rest of the tag names (which must exist, or have been made earlier in this run).
        /// </summary>
        private static Transform Create(Ctx ctx, NodeJob node)
        {
            var rootName = ctx.GameRoot.name;
            var path = node.unity.TrimEnd('/');
            var absolute = path.StartsWith(rootName + "/", StringComparison.Ordinal);
            var segments = (absolute ? path.Substring(rootName.Length + 1) : path).Split('/');
            if (segments.Any(s => s.Length == 0)) return null;
            var anchor = absolute ? ctx.GameRoot : Anchor(ctx, node);
            if (anchor == null) return null;

            // The deepest part of the tag that exists already; the segments after it are made (a row's Content/Label)
            var parent = anchor;
            var first = 0;
            for (var k = segments.Length - 1; k > 0; k--)
            {
                var prefix = string.Join("/", segments, 0, k);
                var found = absolute ? ctx.GameRoot.Find(prefix) : FindBySuffix(anchor, prefix);
                if (found == null) continue;
                parent = found;
                first = k;
                break;
            }

            for (var i = first; i < segments.Length; i++)
            {
                var go = new GameObject(segments[i], typeof(RectTransform)) { layer = parent.gameObject.layer };
                go.transform.SetParent(parent, false);
                parent = go.transform;
                ctx.Report.counts.created++;
                ctx.Report.created.Add($"{Path(parent, ctx.GameRoot)}{(i == segments.Length - 1 ? $" (layer {node.name} #{node.id})" : " (path)")}");
            }
            ctx.Created.Add(parent);
            return parent;
        }

        /// <summary>Game nodes an earlier skin of this frame marked with their layer id.</summary>
        private static void IndexIds(Ctx ctx)
        {
            foreach (var mark in ctx.GameRoot.GetComponentsInChildren<FigCraftNodeId>(true))
            {
                if (FigCraftNodeId.Current(mark.frame) != ctx.FrameId) continue;
                var id = FigCraftNodeId.Current(mark.id);
                if (ctx.ById.TryGetValue(id, out var other))
                {
                    ctx.Report.warnings.Add($"layer id #{id} marks {Path(other, ctx.GameRoot)} and {Path(mark.transform, ctx.GameRoot)} — using the first");
                    continue;
                }
                ctx.ById[id] = mark.transform;
            }
        }

        /// <summary>
        ///     Marked game nodes no layer took this run. A node whose layer is gone is turned off or deleted with
        ///     <see cref="Job.prune" />; never a node without a mark, a kept node, or one holding a node the design still uses.
        /// </summary>
        private static void Orphans(Ctx ctx)
        {
            var matched = new HashSet<Transform>(ctx.Game.Values);
            foreach (var pair in ctx.ById.OrderBy(p => p.Key))
            {
                var t = pair.Value;
                if (t == null || matched.Contains(t)) continue;

                ctx.Report.counts.orphans++;
                var path = Path(t, ctx.GameRoot);
                var gone = !ctx.Nodes.ContainsKey(pair.Key);
                var why = gone ? "its layer is gone" : "its layer has no unity tag now";
                string action;
                if (!gone || string.IsNullOrEmpty(ctx.Job.prune)) action = "kept";
                else if (ctx.Kept.Any(k => k.IsChildOf(t)) || matched.Any(m => m != null && m.IsChildOf(t))) action = "kept (holds a node the design or the game keeps)";
                else if (ctx.Job.prune == "delete" && Movable(t))
                {
                    Object.DestroyImmediate(t.gameObject);
                    ctx.Report.counts.pruned++;
                    action = "deleted";
                }
                else
                {
                    t.gameObject.SetActive(false);
                    ctx.Report.counts.pruned++;
                    action = "turned off";
                }
                ctx.Report.orphans.Add($"{path} (#{pair.Key}): {why} — {action}");
            }
        }

        /// <summary>Object references of the game's own components that point into the prefab, as the builder or a person left them.</summary>
        private static void ListFields(Ctx ctx)
        {
            foreach (var mb in ctx.GameRoot.GetComponentsInChildren<MonoBehaviour>(true))
            {
                if (mb == null) continue;
                var ns = mb.GetType().Namespace ?? string.Empty;
                if (ns.StartsWith("UnityEngine", StringComparison.Ordinal) || ns.StartsWith("TMPro", StringComparison.Ordinal) ||
                    ns.StartsWith(BridgeNamespace, StringComparison.Ordinal)) continue;

                var p = new SerializedObject(mb).GetIterator();
                while (p.NextVisible(true))
                {
                    if (p.propertyType != SerializedPropertyType.ObjectReference || p.objectReferenceValue == null) continue;
                    var target = p.objectReferenceValue is GameObject go ? go.transform : (p.objectReferenceValue as Component)?.transform;
                    if (target == null || !target.IsChildOf(ctx.GameRoot)) continue;

                    var path = p.propertyPath;
                    var index = -1;
                    var cut = path.IndexOf(".Array.data[", StringComparison.Ordinal);
                    if (cut >= 0)
                    {
                        index = int.Parse(path.Substring(cut + 12, path.IndexOf(']', cut) - cut - 12));
                        path = path.Substring(0, cut);
                    }
                    if (path.Contains(".")) continue;
                    ctx.Report.fieldRefs.Add(string.Join("\t", Path(mb.transform, ctx.GameRoot), mb.GetType().Name, path, index.ToString(),
                        Path(target, ctx.GameRoot), p.objectReferenceValue.GetType().Name));
                }
            }
            foreach (var pair in ctx.Game.OrderBy(pair => Order(ctx, pair.Key)))
                ctx.Report.layerMap.Add(pair.Key + "\t" + Path(pair.Value, ctx.GameRoot));
        }

        private static void StampIds(Ctx ctx)
        {
            foreach (var pair in ctx.Primary)
            {
                if (pair.Key == ctx.GameRoot) continue;
                if (!pair.Key.TryGetComponent(out FigCraftNodeId mark)) mark = pair.Key.gameObject.AddComponent<FigCraftNodeId>();
                mark.frame = ctx.FrameId;
                mark.id = pair.Value;
                mark.created |= ctx.Created.Contains(pair.Key);
            }
        }

        #endregion

        #region Components, bindings

        /// <summary>
        ///     Adds the components a layer's <c>component</c> tag lists. A made node whose layer is a text gets a TextMeshProUGUI
        ///     (FigCraft's sample text as its content); its image comes from <see cref="ApplyGraphic" />.
        /// </summary>
        private static void AddComponents(Ctx ctx)
        {
            foreach (var pair in ctx.Game)
            {
                var node = ctx.Nodes[pair.Key];
                var g = pair.Value;
                if (g == ctx.GameRoot && !string.IsNullOrEmpty(node.component))
                {
                    ctx.Report.warnings.Add($"layer {node.name}: component tag on the frame — ignored");
                    continue;
                }
                ctx.Imp.TryGetValue(pair.Key, out var src);
                var srcText = src != null ? src.GetComponent<TMP_Text>() : null;
                var types = new List<Type>();
                foreach (var name in SplitTag(node.component))
                {
                    var type = FindComponentType(name, out var error);
                    if (type == null) ctx.Report.bindErrors.Add($"{Path(g, ctx.GameRoot)}: component {name}: {error} (layer {node.name} #{node.id})");
                    else types.Add(type);
                }
                if (ctx.Created.Contains(g) && srcText != null && g.GetComponent<Graphic>() == null && !types.Any(t => typeof(Graphic).IsAssignableFrom(t)))
                    types.Insert(0, typeof(TextMeshProUGUI));

                foreach (var type in types)
                {
                    if (g.GetComponent(type) is HorizontalOrVerticalLayoutGroup kept)
                    {
                        SetLine(ctx, kept, node);
                        continue;
                    }
                    if (g.GetComponent(type) != null) continue;
                    if (typeof(Graphic).IsAssignableFrom(type) && g.GetComponent<Graphic>() is Graphic other)
                    {
                        ctx.Report.bindErrors.Add($"{Path(g, ctx.GameRoot)}: component {type.Name}: the node has a {other.GetType().Name} (one Graphic per GameObject)");
                        continue;
                    }
                    var added = g.gameObject.AddComponent(type);
                    if (added == null)
                    {
                        ctx.Report.bindErrors.Add($"{Path(g, ctx.GameRoot)}: component {type.Name} could not be added");
                        continue;
                    }
                    if (added is TMP_Text text && srcText != null) text.text = srcText.text;
                    if (added is HorizontalOrVerticalLayoutGroup line) SetLine(ctx, line, node);
                    ctx.Report.counts.componentsAdded++;
                    ctx.Report.created.Add($"{Path(g, ctx.GameRoot)}: + {type.Name}");
                }
            }
        }

        /// <summary>
        ///     A line group the <c>component</c> tag names takes the layer's auto layout on every skin: direction must match,
        ///     gap, padding and alignment are FigCraft's, and the group sizes its children (their LayoutElement, or a text's
        ///     and a hugging frame's preferred size) so a row of icon + hugging value stays centred on what the game writes.
        /// </summary>
        private static void SetLine(Ctx ctx, HorizontalOrVerticalLayoutGroup group, NodeJob node)
        {
            var path = Path(group.transform, ctx.GameRoot);
            if (string.IsNullOrEmpty(node.line))
            {
                ctx.Report.warnings.Add($"{path}: {group.GetType().Name} from the component tag, but layer {node.name} has no auto layout; left as is");
                return;
            }
            var horizontal = node.line == "horizontal";
            if (horizontal != group is HorizontalLayoutGroup)
            {
                ctx.Report.bindErrors.Add($"{path}: component {group.GetType().Name}, but layer {node.name} lays out {node.line}ly (#{node.id})");
                return;
            }
            int Align(string a) => a == "center" ? 1 : a == "max" ? 2 : 0;
            int main = Align(node.mainAlign), cross = Align(node.crossAlign);
            group.childAlignment = (TextAnchor)((horizontal ? cross : main) * 3 + (horizontal ? main : cross));
            group.childControlWidth = group.childControlHeight = true;
            group.childForceExpandWidth = group.childForceExpandHeight = false;
            group.childScaleWidth = group.childScaleHeight = false;
            group.reverseArrangement = node.reverseZ;
            group.spacing = node.gap;
            var p = node.padding != null && node.padding.Length == 4 ? node.padding : new float[4];
            group.padding = new RectOffset(Mathf.RoundToInt(p[3]), Mathf.RoundToInt(p[1]), Mathf.RoundToInt(p[0]), Mathf.RoundToInt(p[2]));
            ctx.LinesFromLayer.Add(group);
            if (node.mainAlign == "space_between" || node.mainAlign == "spaceBetween")
                ctx.Report.warnings.Add($"{path}: space-between has no line group equivalent; spacing = the gap");
            ctx.Report.layout.Add($"{path}: {group.GetType().Name} from layer {node.name} — {GroupValues(group)}");
        }

        /// <summary>A Selectable on a made or component-tagged node gets its own Graphic as target, or a clear touch area when it has none.</summary>
        private static void WireSelectables(Ctx ctx)
        {
            foreach (var pair in ctx.Game)
            {
                var g = pair.Value;
                if (!ctx.Created.Contains(g) && string.IsNullOrEmpty(ctx.Nodes[pair.Key].component)) continue;
                if (!g.TryGetComponent(out Selectable selectable) || selectable.targetGraphic != null) continue;

                if (!g.TryGetComponent(out Graphic graphic))
                {
                    var image = g.gameObject.AddComponent<Image>();
                    image.color = new Color(1f, 1f, 1f, 0f);
                    graphic = image;
                    ctx.Report.counts.clearRaycast++;
                    ctx.Report.clearRaycastList.Add(Path(g, ctx.GameRoot));
                }
                graphic.raycastTarget = true;
                selectable.targetGraphic = graphic;
            }
        }

        private static Type FindComponentType(string name, out string error)
        {
            error = null;
            var direct = Type.GetType(name, false);
            if (direct != null && typeof(Component).IsAssignableFrom(direct)) return direct;

            var matches = TypeCache.GetTypesDerivedFrom<Component>()
                .Where(t => !t.IsAbstract && !t.IsGenericTypeDefinition && (t.FullName == name || t.Name == name)).ToList();
            if (matches.Count == 1) return matches[0];
            if (matches.Count == 0)
            {
                error = "no Component type of that name";
                return null;
            }
            var exact = matches.Where(t => t.FullName == name).ToList();
            if (exact.Count == 1) return exact[0];
            var engine = matches.Where(t => t.Namespace == "UnityEngine.UI" || t.Namespace == "TMPro" || t.Namespace == "UnityEngine").ToList();
            if (engine.Count == 1) return engine[0];
            error = "several types: " + string.Join(", ", matches.Select(t => t.FullName)) + " — use the full name";
            return null;
        }

        private sealed class Binding
        {
            public Component Owner;
            public SerializedObject Object;
            public string Property;
            public string Label;
            public bool IsArray;
            public int Index;
            public Object Value;
            public string Source;
        }

        private static readonly System.Text.RegularExpressions.Regex BindPattern =
            new System.Text.RegularExpressions.Regex(@"^(?:(?<owner>.+)\.)?(?<field>[A-Za-z_]\w*)(?:\[(?<index>\d*)\])?$");

        /// <summary>
        ///     Fills the serialized fields the layers' <c>bind</c> tags name with their game nodes (the field's type taken from
        ///     the node: GameObject, or the component of that type). <c>field</c> belongs to a component on the prefab root,
        ///     else on the node's nearest ancestor that has it; <c>Type.field</c> to the nearest component of that type.
        ///     <c>field[i]</c> sets one element; <c>field[]</c> entries become the whole array, in layer order.
        /// </summary>
        private static void ApplyBinds(Ctx ctx)
        {
            var objects = new Dictionary<Component, SerializedObject>();
            var all = new List<Binding>();
            foreach (var node in ctx.Screen.nodes)
            {
                var entries = SplitTag(node.bind).ToList();
                if (entries.Count == 0) continue;
                if (!ctx.Game.TryGetValue(node.id, out var g) || g == null)
                {
                    ctx.Report.bindErrors.Add($"layer {node.name} (#{node.id}) binds {node.bind} but names no game node (unity tag)");
                    continue;
                }

                foreach (var entry in entries)
                {
                    var b = Bind(ctx, g, entry, objects, out var error);
                    if (b == null) ctx.Report.bindErrors.Add($"{Path(g, ctx.GameRoot)}: bind {entry}: {error} (layer {node.name} #{node.id})");
                    else all.Add(b);
                }
            }

            foreach (var group in all.GroupBy(b => (b.Object, b.Property)))
            {
                var list = group.ToList();
                var prop = group.Key.Object.FindProperty(group.Key.Property);
                if (!list[0].IsArray)
                {
                    if (list.Count > 1)
                        ctx.Report.bindErrors.Add($"{list[0].Label}: bound by {list.Count} layers ({string.Join(", ", list.Select(b => b.Source))})");
                    prop.objectReferenceValue = list[0].Value;
                }
                else if (list.All(b => b.Index < 0))
                {
                    prop.arraySize = list.Count;
                    for (var i = 0; i < list.Count; i++) prop.GetArrayElementAtIndex(i).objectReferenceValue = list[i].Value;
                }
                else if (list.Any(b => b.Index < 0))
                {
                    ctx.Report.bindErrors.Add($"{list[0].Label}: mixes field[] and field[i]");
                    continue;
                }
                else
                {
                    foreach (var dup in list.GroupBy(b => b.Index).Where(d => d.Count() > 1))
                        ctx.Report.bindErrors.Add($"{list[0].Label}[{dup.Key}]: bound by {dup.Count()} layers");
                    var size = list.Max(b => b.Index) + 1;
                    if (prop.arraySize < size) prop.arraySize = size;
                    foreach (var b in list) prop.GetArrayElementAtIndex(b.Index).objectReferenceValue = b.Value;
                }
                foreach (var b in list)
                {
                    ctx.Report.counts.bound++;
                    ctx.Report.bindings.Add($"{b.Source} → {b.Label}{(b.IsArray ? b.Index < 0 ? "[]" : $"[{b.Index}]" : "")}");
                    ctx.Bound.Add((b.Owner, b.Property));
                }
            }
            foreach (var so in objects.Values) so.ApplyModifiedPropertiesWithoutUndo();
        }

        private static Binding Bind(Ctx ctx, Transform g, string entry, Dictionary<Component, SerializedObject> objects, out string error)
        {
            error = null;
            var m = BindPattern.Match(entry);
            if (!m.Success)
            {
                error = "not field, field[i], field[] or Type.field";
                return null;
            }
            var ownerName = m.Groups["owner"].Value;
            var field = m.Groups["field"].Value;
            var indexed = m.Groups["index"].Success;
            var index = indexed && m.Groups["index"].Value.Length > 0 ? int.Parse(m.Groups["index"].Value) : -1;

            var owner = BindOwner(ctx, g, ownerName, field, objects, out var property, out error);
            if (owner == null) return null;

            var so = objects[owner];
            var prop = so.FindProperty(property);
            var info = FieldOf(owner.GetType(), property);
            var isArray = prop.isArray && prop.propertyType != SerializedPropertyType.String;
            var type = info == null ? null : isArray ? ElementType(info.FieldType) : info.FieldType;
            var label = $"{owner.GetType().Name}.{field}";
            if (type == null || !typeof(Object).IsAssignableFrom(type))
            {
                error = $"{label} is not a reference to a GameObject or Component";
                return null;
            }
            if (isArray != indexed)
            {
                error = isArray ? $"{label} is an array: bind {field}[i] or {field}[]" : $"{label} is not an array";
                return null;
            }

            Object value = type == typeof(GameObject) ? g.gameObject : typeof(Component).IsAssignableFrom(type) ? g.GetComponent(type) : null;
            if (value == null)
            {
                error = $"{label} takes a {type.Name}: the node has none (add it with the component tag)";
                return null;
            }
            return new Binding
            {
                Owner = owner, Object = so, Property = property, Label = label, IsArray = isArray, Index = index, Value = value,
                Source = Path(g, ctx.GameRoot)
            };
        }

        /// <summary>The component that holds <paramref name="field" /> (or its Unity <c>m_Field</c> form) for a node.</summary>
        private static Component BindOwner(Ctx ctx, Transform g, string ownerName, string field, Dictionary<Component, SerializedObject> objects,
            out string property, out string error)
        {
            property = null;
            error = null;
            var chain = new List<Transform>();
            for (var t = g; t != null; t = t.parent)
            {
                chain.Add(t);
                if (t == ctx.GameRoot) break;
            }

            string Has(Component c)
            {
                if (c == null || c is Transform) return null;
                if (!objects.TryGetValue(c, out var so)) objects[c] = so = new SerializedObject(c);
                if (so.FindProperty(field) != null) return field;
                var unity = "m_" + char.ToUpperInvariant(field[0]) + field.Substring(1);
                return so.FindProperty(unity) != null ? unity : null;
            }

            if (ownerName.Length == 0)
            {
                var levels = new List<Transform> { ctx.GameRoot };
                levels.AddRange(chain.Where(t => t != ctx.GameRoot));
                foreach (var t in levels)
                {
                    var hits = t.GetComponents<MonoBehaviour>().Where(c => Has(c) != null).ToList();
                    if (hits.Count == 1)
                    {
                        property = Has(hits[0]);
                        return hits[0];
                    }
                    if (hits.Count > 1)
                    {
                        error = $"several components on {Path(t, ctx.GameRoot)} have '{field}': {string.Join(", ", hits.Select(h => h.GetType().Name))} — use Type.{field}";
                        return null;
                    }
                }
                error = $"no component on the prefab root or the node's ancestors has a serialized field '{field}'";
                return null;
            }

            bool Named(Component c) => c != null && (c.GetType().Name == ownerName || c.GetType().FullName == ownerName);
            var found = chain.Select(t => t.GetComponents<Component>().Where(Named).ToList()).FirstOrDefault(l => l.Count > 0)
                        ?? ctx.GameRoot.GetComponentsInChildren<Component>(true).Where(Named).ToList();
            if (found.Count != 1)
            {
                error = found.Count == 0 ? $"no {ownerName} on the node, its ancestors or the prefab" : $"{found.Count} {ownerName} components, none on the node's ancestors";
                return null;
            }
            property = Has(found[0]);
            if (property == null)
            {
                error = $"{ownerName} has no serialized field '{field}'";
                return null;
            }
            return found[0];
        }

        private static System.Reflection.FieldInfo FieldOf(Type type, string name)
        {
            const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public |
                                                         System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.DeclaredOnly;
            for (var t = type; t != null; t = t.BaseType)
            {
                var f = t.GetField(name, flags);
                if (f != null) return f;
            }
            return null;
        }

        private static Type ElementType(Type type) =>
            type.IsArray ? type.GetElementType() :
            type.IsGenericType && type.GetGenericTypeDefinition() == typeof(List<>) ? type.GetGenericArguments()[0] : null;

        /// <summary>Fields marked [FigBind] (any attribute class of that name) that no layer filled and that are still empty.</summary>
        private static void FindUnbound(Ctx ctx)
        {
            const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.Public |
                                                         System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.DeclaredOnly;
            foreach (var mb in ctx.GameRoot.GetComponentsInChildren<MonoBehaviour>(true))
            {
                if (mb == null) continue;
                for (var type = mb.GetType(); type != null && type != typeof(MonoBehaviour); type = type.BaseType)
                {
                    foreach (var f in type.GetFields(flags))
                    {
                        var attr = f.GetCustomAttributes(false).FirstOrDefault(a => a.GetType().Name == "FigBindAttribute");
                        if (attr == null || ctx.Bound.Contains((mb, f.Name))) continue;

                        var v = f.GetValue(mb);
                        var empty = v == null || v is Object o && o == null ||
                                    v is System.Collections.IList l && (l.Count == 0 || l.Cast<object>().Any(x => x == null || x is Object xo && xo == null));
                        if (!empty) continue;
                        var hint = attr.GetType().GetProperty("Path")?.GetValue(attr) as string;
                        ctx.Report.unbound.Add($"{Path(mb.transform, ctx.GameRoot)}: {type.Name}.{f.Name}{(string.IsNullOrEmpty(hint) ? "" : " (expects " + hint + ")")}");
                    }
                }
            }
        }

        private static IEnumerable<string> SplitTag(string value) =>
            (value ?? string.Empty).Split(new[] { ',', ';' }, StringSplitOptions.RemoveEmptyEntries).Select(s => s.Trim()).Where(s => s.Length > 0);

        #endregion

        #region Rect, graphic, text

        private static void ApplyRects(Ctx ctx, List<long> primaries)
        {
            var depth = -1;
            var cells = new Dictionary<LayoutGroup, List<long>>();
            foreach (var id in primaries)
            {
                var g = ctx.Game[id];
                if (g == ctx.GameRoot) continue;

                var d = Depth(g, ctx.GameRoot);
                if (d != depth)
                {
                    FitGroups(ctx, cells);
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
                    // A hugging text keeps the width of the game's text: its pill or row hugs what the game writes
                    var hugText = ctx.Nodes[id].hugW && dst.GetComponent<TMP_Text>() != null;
                    // A frame that hugs on an axis takes that size from the line group its component tag names (what the game writes inside it)
                    var ownLine = dst.GetComponent<HorizontalOrVerticalLayoutGroup>() is HorizontalOrVerticalLayoutGroup own && own.enabled &&
                                  SplitTag(ctx.Nodes[id].component).Any(t => t == own.GetType().Name || t == own.GetType().FullName);
                    var hugW = hugText || (ownLine && ctx.Nodes[id].hugFrameW);
                    var hugH = ownLine && ctx.Nodes[id].hugFrameH;
                    el.minWidth = el.preferredWidth = hugW ? -1f : target.width;
                    el.minHeight = el.preferredHeight = hugH ? -1f : target.height;
                    // A line group that does not control a child's size on an axis reads the rect, not the LayoutElement
                    if (group is HorizontalOrVerticalLayoutGroup hv)
                    {
                        float Ratio(float a, float b) => Mathf.Abs(b) > 1e-6f ? Mathf.Abs(a / b) : 1f;
                        if (!hv.childControlWidth)
                            dst.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal, src.rect.width * Ratio(src.lossyScale.x, dst.lossyScale.x));
                        if (!hv.childControlHeight)
                            dst.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical, src.rect.height * Ratio(src.lossyScale.y, dst.lossyScale.y));
                    }
                    ctx.LayoutDriven.Add(dst);
                    ctx.Report.counts.layoutDriven++;
                    ctx.Report.layout.Add($"{Path(dst, ctx.GameRoot)}: {group.GetType().Name} on the parent places it → LayoutElement " +
                                          $"{(hugText ? "text width" : hugW ? "hug" : target.width.ToString("0"))}×{(hugH ? "hug" : target.height.ToString("0"))}");
                    if (!cells.TryGetValue(group, out var list)) cells[group] = list = new List<long>();
                    list.Add(id);
                }
                else
                {
                    // skin "rect" keeps the game sprite and the game rotation (a Back chevron turned 180°); a turn about the centre keeps the rect
                    var keepTurn = RectOnly(ctx, id) && dst.localRotation != Quaternion.identity;
                    // An AspectRatioFitter (a full-screen backdrop) drives the rect at run time over FigCraft's: off unless skin "rect"
                    if (!RectOnly(ctx, id) && dst.TryGetComponent(out AspectRatioFitter fitterAr) && fitterAr.enabled)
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
                    // A ScrollRect's content, or a node a vertical ContentSizeFitter sizes, grows from its anchored edge: a centre
                    // pivot grows it both ways and the list opens scrolled to its middle
                    if (!keepTurn && anchorMin.y == anchorMax.y && (anchorMin.y == 0f || anchorMin.y == 1f) && GrowsVertically(dst))
                        pivot.y = anchorMin.y;
                    // An ancestor is placed by a game layout group: its skin-time position is not its run-time one (a list
                    // whose rows the game shows / hides, a centre-pivot content sized by a fitter). Keep the offset from that
                    // ancestor's top-left, not the world position, or every layer under it carries the drift into every row.
                    PlaceLike(dst, anchorMin, anchorMax, pivot, src, LayoutShift(ctx, dst.parent));
                }

                if (dst.TryGetComponent(out ContentSizeFitter fitter) && fitter.enabled)
                    ctx.Report.layout.Add($"{Path(dst, ctx.GameRoot)}: ContentSizeFitter drives the size (kept)");
                ctx.Report.counts.rects++;
            }
            FitGroups(ctx, cells);
        }

        /// <summary>
        ///     A game layout group places the skinned cells, so their FigCraft gaps reach the game only through the group:
        ///     cell size, spacing, start corner, column count and padding are read off the FigCraft cells. Only groups with
        ///     a skinned cell change.
        /// </summary>
        private static void FitGroups(Ctx ctx, Dictionary<LayoutGroup, List<long>> cells)
        {
            foreach (var pair in cells)
            {
                var group = pair.Key;
                var items = pair.Value.Select(id => (id, dst: (RectTransform)ctx.Game[id], src: (RectTransform)ctx.Imp[id]))
                    .Where(i => i.dst.gameObject.activeSelf && i.src.localRotation == Quaternion.identity)
                    .OrderBy(i => i.dst.GetSiblingIndex()).ToList();
                // A hidden FigCraft layer (a state the frame does not show) imports inactive and is never laid out: its cells say nothing
                if (items.Count == 0 || items.Any(i => !i.src.gameObject.activeInHierarchy)) continue;
                // A line set from its layer's auto layout already has FigCraft's gap and padding; its cells hug what the game writes,
                // so their skin-time place is not FigCraft's (a 2-digit game value in a box FigCraft drew around "25" read as −6 padding)
                if (ctx.LinesFromLayer.Contains(group)) continue;

                var g = (RectTransform)group.transform;
                var path = Path(g, ctx.GameRoot);
                var before = GroupValues(group);
                // The repeated cells of a template measure the group too (one game cell the game clones at run time, every
                // clone drawn in FigCraft): they give the spacing and the column count, each right after its template
                var cellsAll = items.SelectMany(i => new[] { (i.dst, i.src) }.Concat(Twins(ctx, i.id).Select(t => (i.dst, src: t)))).ToList();
                if (cellsAll.Count > items.Count)
                    ctx.Report.layout.Add($"{path}: {cellsAll.Count - items.Count} repeated FigCraft cell(s) measure the {group.GetType().Name}");
                var rects = cellsAll.Select(i => LocalRect(g, i.src)).ToList();
                if (group is GridLayoutGroup grid) FitGrid(ctx, grid, rects, path);
                else if (group is HorizontalOrVerticalLayoutGroup line) FitLine(ctx, line, cellsAll.Select(i => i.dst).ToList(), rects, path);
                // A game child no layer names takes its run-time size in the line, so the cells' skin-time place says nothing
                // about the padding (an icon + game text row: −158 / +158 put the pair 158 px left once the text was written)
                var unnamed = group is HorizontalOrVerticalLayoutGroup ? UnnamedLaidChild(ctx, g) : null;
                if (unnamed != null)
                    ctx.Report.warnings.Add($"{path}: lays out {unnamed.name}, which no FigCraft layer names; padding kept");
                else
                {
                    FitPadding(ctx, group, items.Select(i => i.dst).ToList(), items.Select(i => i.src).ToList());
                    FitHugPadding(ctx, group);
                }

                var after = GroupValues(group);
                if (after != before) ctx.Report.layout.Add($"{path}: {group.GetType().Name} {before} → {after} (from the FigCraft cells)");
                var err = items.Max(i =>
                {
                    Rect a = WorldRect(i.src), b = WorldRect(i.dst);
                    return Mathf.Max(Mathf.Abs(a.xMin - b.xMin), Mathf.Abs(a.yMax - b.yMax));
                });
                if (err > RectTolerance) ctx.Report.warnings.Add($"{path}: cells land {err:0.#} px off FigCraft (the cells are not on one {group.GetType().Name} grid)");
            }
            cells.Clear();
        }

        private static void FitGrid(Ctx ctx, GridLayoutGroup grid, List<Rect> rects, string path)
        {
            var size = rects[0].size;
            if (rects.Any(r => Mathf.Abs(r.width - size.x) > RectTolerance || Mathf.Abs(r.height - size.y) > RectTolerance))
            {
                ctx.Report.warnings.Add($"{path}: FigCraft cells differ in size; GridLayoutGroup cell size and spacing kept");
                return;
            }
            grid.cellSize = new Vector2(Snap(size.x), Snap(size.y));

            var cols = Clusters(rects.Select(r => r.xMin));
            var rows = Clusters(rects.Select(r => r.yMax));
            var spacing = grid.spacing;
            if (cols.Count > 1) spacing.x = Snap(MinStep(cols) - size.x);
            if (rows.Count > 1) spacing.y = Snap(MinStep(rows) - size.y);
            grid.spacing = spacing;

            // The first cell in the game's child order sits in the start corner; the second one says which axis fills first
            var first = rects[0];
            var corner = (int)grid.startCorner;
            var right = (corner & 1) != 0;
            var lower = (corner & 2) != 0;
            if (cols.Count > 1)
            {
                if (Mathf.Abs(first.xMin - cols[0]) <= RectTolerance) right = false;
                else if (Mathf.Abs(first.xMin - cols[cols.Count - 1]) <= RectTolerance) right = true;
            }
            if (rows.Count > 1)
            {
                if (Mathf.Abs(first.yMax - rows[rows.Count - 1]) <= RectTolerance) lower = false;
                else if (Mathf.Abs(first.yMax - rows[0]) <= RectTolerance) lower = true;
            }
            grid.startCorner = (GridLayoutGroup.Corner)((lower ? 2 : 0) + (right ? 1 : 0));
            if (rects.Count > 1)
            {
                if (Mathf.Abs(rects[1].yMax - first.yMax) <= RectTolerance) grid.startAxis = GridLayoutGroup.Axis.Horizontal;
                else if (Mathf.Abs(rects[1].xMin - first.xMin) <= RectTolerance) grid.startAxis = GridLayoutGroup.Axis.Vertical;
            }
            // A single FigCraft row or column does not say how many the game fits: the count is kept then
            if (grid.constraint == GridLayoutGroup.Constraint.FixedColumnCount && rows.Count > 1) grid.constraintCount = cols.Count;
            else if (grid.constraint == GridLayoutGroup.Constraint.FixedRowCount && cols.Count > 1) grid.constraintCount = rows.Count;
        }

        private static void FitLine(Ctx ctx, HorizontalOrVerticalLayoutGroup line, List<RectTransform> dsts, List<Rect> rects, string path)
        {
            var horizontal = line is HorizontalLayoutGroup;
            if (horizontal ? line.childForceExpandWidth : line.childForceExpandHeight)
            {
                ctx.Report.layout.Add($"{path}: child force expand spreads the cells, spacing kept");
                return;
            }

            // Only neighbours in the laid-out order: a game child between two cells (not in FigCraft) widens their gap
            var laid = line.transform.Cast<Transform>()
                .Where(t => t.gameObject.activeSelf && !(t.TryGetComponent(out LayoutElement e) && e.ignoreLayout)).ToList();
            var gaps = new List<float>();
            for (var i = 0; i + 1 < dsts.Count; i++)
            {
                // Two cells of one game node are a template and its repeat: neighbours as the game's clones will be
                if (dsts[i] != dsts[i + 1] && laid.IndexOf(dsts[i]) + 1 != laid.IndexOf(dsts[i + 1])) continue;
                Rect a = rects[i], b = rects[i + 1];
                gaps.Add(horizontal
                    ? line.reverseArrangement ? a.xMin - b.xMax : b.xMin - a.xMax
                    : line.reverseArrangement ? b.yMin - a.yMax : a.yMin - b.yMax);
            }
            if (gaps.Count == 0) return;
            if (gaps.Any(gap => gap < -RectTolerance))
            {
                ctx.Report.warnings.Add($"{path}: FigCraft cells are not in the game's child order; spacing kept");
                return;
            }

            gaps.Sort();
            if (gaps[gaps.Count - 1] - gaps[0] > RectTolerance)
                ctx.Report.warnings.Add($"{path}: FigCraft gaps differ ({gaps[0]:0.#}…{gaps[gaps.Count - 1]:0.#}); spacing = the middle one");
            line.spacing = Snap(gaps[gaps.Count / 2]);
        }

        /// <summary>An active child the line lays out that is no layer's game node and no decor.</summary>
        private static Transform UnnamedLaidChild(Ctx ctx, RectTransform group)
        {
            foreach (Transform child in group)
            {
                if (!child.gameObject.activeSelf || (child.TryGetComponent(out LayoutElement e) && e.ignoreLayout)) continue;
                if (ctx.Primary.ContainsKey(child) || ctx.OldDecor.Contains(child) || ctx.Decor.Contains(child)) continue;
                return child;
            }
            return null;
        }

        /// <summary>
        ///     Moves the first cell onto its FigCraft place through the padding on the side the group aligns to. On the
        ///     main axis of a centred line the run's centre is matched instead: a text cell that hugs the game's text is not
        ///     FigCraft's width, so the first cell's start edge does not say where the run sits.
        /// </summary>
        private static void FitPadding(Ctx ctx, LayoutGroup group, List<RectTransform> dsts, List<RectTransform> srcs)
        {
            var g = (RectTransform)group.transform;
            var col = (int)group.childAlignment % 3;
            var row = (int)group.childAlignment / 3;
            // A group whose size follows its padding (a fitter, a parent layout) moves again: a second round settles it
            for (var round = 0; round < 2; round++)
            {
                Settle((RectTransform)ctx.GameRoot);
                Rect now = LocalRect(g, dsts[0]), fig = LocalRect(g, srcs[0]);
                Rect runNow = Union(g, dsts), runFig = Union(g, srcs);
                var dx = Mathf.RoundToInt(col == 1 && group is HorizontalLayoutGroup ? runFig.center.x - runNow.center.x : fig.xMin - now.xMin);
                var dy = Mathf.RoundToInt(row == 1 && group is VerticalLayoutGroup ? runFig.center.y - runNow.center.y : fig.yMax - now.yMax);
                if (dx == 0 && dy == 0) return;

                var p = group.padding;
                p = new RectOffset(p.left, p.right, p.top, p.bottom);
                if (col == 0) p.left += dx;
                else if (col == 2) p.right -= dx;
                else
                {
                    p.left += dx;
                    p.right -= dx;
                }
                if (row == 0) p.top -= dy;
                else if (row == 2) p.bottom += dy;
                else
                {
                    p.top -= dy;
                    p.bottom += dy;
                }
                group.padding = p;
            }
            Settle((RectTransform)ctx.GameRoot);
        }

        /// <summary>
        ///     A line group a ContentSizeFitter sizes to its preferred size on an axis, skinned from an auto layout frame that
        ///     hugs on that axis too: the frame's padding on that axis is the margin, copied as is. <see cref="FitPadding" />
        ///     only moves the cells, so a pill that hugs a game text kept the game's old margin whatever FigCraft drew. A
        ///     frame of fixed size says nothing about the margin (its content sits centred in spare room).
        /// </summary>
        private static void FitHugPadding(Ctx ctx, LayoutGroup group)
        {
            if (!(group is HorizontalOrVerticalLayoutGroup) || !group.TryGetComponent(out ContentSizeFitter fitter) || !fitter.enabled) return;
            if (!ctx.Primary.TryGetValue(group.transform, out var id) || !ctx.Nodes.TryGetValue(id, out var node)) return;
            if (node.padding == null || node.padding.Length != 4 || !ctx.Imp.TryGetValue(id, out var imp)) return;

            var hugX = node.hugFrameW && fitter.horizontalFit == ContentSizeFitter.FitMode.PreferredSize;
            var hugY = node.hugFrameH && fitter.verticalFit == ContentSizeFitter.FitMode.PreferredSize;
            if (!hugX && !hugY) return;

            // FigCraft px → the group's local units
            var box = LocalRect((RectTransform)group.transform, (RectTransform)imp);
            float kx = node.w > 0f ? box.width / node.w : 1f, ky = node.h > 0f ? box.height / node.h : 1f;
            var p = group.padding;
            p = new RectOffset(p.left, p.right, p.top, p.bottom);
            if (hugX)
            {
                p.left = Mathf.RoundToInt(node.padding[3] * kx);
                p.right = Mathf.RoundToInt(node.padding[1] * kx);
            }
            if (hugY)
            {
                p.top = Mathf.RoundToInt(node.padding[0] * ky);
                p.bottom = Mathf.RoundToInt(node.padding[2] * ky);
            }
            group.padding = p;
            Settle((RectTransform)ctx.GameRoot);
        }

        private static Rect Union(RectTransform space, List<RectTransform> cells)
        {
            var r = LocalRect(space, cells[0]);
            for (var i = 1; i < cells.Count; i++)
            {
                var c = LocalRect(space, cells[i]);
                r = Rect.MinMaxRect(Mathf.Min(r.xMin, c.xMin), Mathf.Min(r.yMin, c.yMin), Mathf.Max(r.xMax, c.xMax), Mathf.Max(r.yMax, c.yMax));
            }
            return r;
        }

        private static string GroupValues(LayoutGroup group)
        {
            var p = group.padding;
            var pad = $"padding {p.left},{p.right},{p.top},{p.bottom}";
            switch (group)
            {
                case GridLayoutGroup grid:
                    return $"cell {grid.cellSize.x:0.##}×{grid.cellSize.y:0.##}, spacing {grid.spacing.x:0.##},{grid.spacing.y:0.##}, " +
                           $"{grid.startCorner} {grid.startAxis}, {grid.constraint} {grid.constraintCount}, {pad}";
                case HorizontalOrVerticalLayoutGroup line:
                    return $"spacing {line.spacing:0.##}, {pad}";
                default:
                    return pad;
            }
        }

        /// <summary>The rect's box in <paramref name="space" />'s local units (y up).</summary>
        private static Rect LocalRect(RectTransform space, RectTransform rt)
        {
            var corners = new Vector3[4];
            rt.GetWorldCorners(corners);
            float xMin = float.MaxValue, yMin = float.MaxValue, xMax = float.MinValue, yMax = float.MinValue;
            foreach (var c in corners)
            {
                var p = space.InverseTransformPoint(c);
                xMin = Mathf.Min(xMin, p.x);
                yMin = Mathf.Min(yMin, p.y);
                xMax = Mathf.Max(xMax, p.x);
                yMax = Mathf.Max(yMax, p.y);
            }
            return Rect.MinMaxRect(xMin, yMin, xMax, yMax);
        }

        /// <summary>Distinct values, ascending; values within <see cref="RectTolerance" /> of the previous one count as it.</summary>
        private static List<float> Clusters(IEnumerable<float> values)
        {
            var result = new List<float>();
            foreach (var v in values.OrderBy(v => v))
                if (result.Count == 0 || v - result[result.Count - 1] > RectTolerance) result.Add(v);
            return result;
        }

        private static float MinStep(List<float> sorted)
        {
            var step = float.MaxValue;
            for (var i = 1; i < sorted.Count; i++) step = Mathf.Min(step, sorted[i] - sorted[i - 1]);
            return step;
        }

        private static float Snap(float v) => Mathf.Round(v * 100f) / 100f;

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

        private static bool GrowsVertically(RectTransform rt)
        {
            if (rt.TryGetComponent(out ContentSizeFitter fitter) && fitter.enabled && fitter.verticalFit != ContentSizeFitter.FitMode.Unconstrained)
                return true;
            var scroll = rt.GetComponentInParent<ScrollRect>(true);
            return scroll != null && scroll.content == rt && scroll.vertical;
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
                var box = FrameFit.HasAnchorOwner(page.gameObject) ? "the safe area its SafeArea anchors span" : "the parent";
                ctx.Report.layout.Add($"{Path(page, ctx.GameRoot)}: FrameFit — scales evenly when {box} is shorter than {ctx.Job.designHeight:0}");
            }
        }

        private static bool Spans(float min, float max, float frameMin, float frameMax) =>
            Mathf.Abs(min - frameMin) <= ImportTolerance && Mathf.Abs(max - frameMax) <= ImportTolerance;

        private static void ApplyGraphic(Ctx ctx, long id)
        {
            var g = ctx.Game[id];
            if (g == ctx.GameRoot || RectOnly(ctx, id)) return;
            if (ctx.Nodes[id].skin == "rect")
                ctx.Report.warnings.Add($"{Path(g, ctx.GameRoot)}: skin rect on a node the skin made (no game art to keep) — " +
                                        $"layer {ctx.Nodes[id].name} gives its art");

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
                    if (Movable(copy)) copy.SetAsFirstSibling();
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
            // A layer with no image (a sample the game fills at run time: a hero art, an icon) says nothing about the
            // aspect of the game's sprite: the game node keeps its Preserve Aspect
            if (src.sprite != null) dst.preserveAspect = src.preserveAspect;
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
            var sample = TextRuns.WithoutTags(src.text ?? string.Empty);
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

        private static void ApplyDecor(Ctx ctx, long id)
        {
            var g = ctx.Game[id];
            // `skin: rect` takes no decor, but its tagged children still stack in FigCraft's order (a slot well behind a list)
            var rectOnly = RectOnly(ctx, id);

            var entries = new List<Entry>();
            var repeats = ctx.Report.counts.repeats;
            Collect(ctx, ctx.Imp[id], g, entries);
            if (ctx.Report.counts.repeats > repeats)
                ctx.Report.layout.Add($"{Path(g, ctx.GameRoot)}: {ctx.Report.counts.repeats - repeats} repeated cell(s) of a template " +
                                      "(their layers name nodes another cell owns) — not copied as decor");

            var order = new List<Transform>();
            foreach (var e in entries)
            {
                if (rectOnly && e.GameChild == null) continue;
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

        /// <summary>
        ///     Children of a FigCraft layer under game node <paramref name="g" />, in FigCraft order: decor to copy, or a direct
        ///     child of g that leads to another node. A repeated cell (<see cref="IsRepeat" />) adds no decor, only the game
        ///     children its own primaries lead to (<paramref name="repeat" /> = inside one).
        /// </summary>
        private static void Collect(Ctx ctx, Transform src, Transform g, List<Entry> entries, bool repeat = false)
        {
            foreach (Transform child in src)
            {
                if (!ctx.NodeOf.TryGetValue(child, out var cid))
                {
                    if (!repeat) entries.Add(new Entry { Source = child });
                    continue;
                }

                if (IsPrimary(ctx, cid) && ctx.Game[cid] != g)
                {
                    var direct = DirectChild(g, ctx.Game[cid]);
                    if (direct != null) entries.Add(new Entry { GameChild = direct });
                    continue;
                }

                var twin = repeat || IsRepeat(ctx, cid);
                var targets = new HashSet<Transform>(ctx.SubTargets[cid]);
                targets.Remove(g);
                if (targets.Count == 0)
                {
                    if (!twin) entries.Add(new Entry { Source = child });
                    else if (!repeat) ctx.Report.counts.repeats++;
                    continue;
                }

                // An untagged FigCraft frame holding tagged layers: its own image becomes decor, its children are taken at g's level
                if (!twin && child.GetComponent<Graphic>() != null) entries.Add(new Entry { Source = child, Shallow = true });
                else if (twin && !repeat) ctx.Report.counts.repeats++;
                Collect(ctx, child, g, entries, twin);
            }
        }

        /// <summary>
        ///     A repeated cell of a template: a layer of the branch names a game node that a layer outside the branch owns (not
        ///     an ancestor of it: a container and its Bg may name one node). The 2nd … nth slot of a grid whose game side is
        ///     one template cloned at run time, a hidden state twin of a shown layer, or two layers tagged alike by mistake:
        ///     a copy would draw over the game's own node (the grid's clones). Its rect still measures the layout group
        ///     (<see cref="Twins" />).
        /// </summary>
        private static bool IsRepeat(Ctx ctx, long branch)
        {
            if (ctx.RepeatOf.TryGetValue(branch, out var known)) return known;
            var result = false;
            var open = new Stack<long>();
            open.Push(branch);
            while (open.Count > 0 && !result)
            {
                var id = open.Pop();
                if (ctx.Game.TryGetValue(id, out var t) && t != null && t != ctx.GameRoot && ctx.Primary.TryGetValue(t, out var owner) && owner != id
                    && owner != branch && !IsAncestor(ctx, branch, owner) && !IsAncestor(ctx, owner, branch))
                    result = true;
                if (ctx.Children.TryGetValue(id, out var kids))
                    foreach (var k in kids)
                        open.Push(k);
            }
            ctx.RepeatOf[branch] = result;
            return result;
        }

        /// <summary>
        ///     Other layers naming the same game node as <paramref name="id" /> (not its ancestors or descendants), shown and
        ///     not turned, in FigCraft order: the repeated cells of a template, whose places say how a layout group spaces the clones.
        /// </summary>
        private static List<RectTransform> Twins(Ctx ctx, long id)
        {
            var g = ctx.Game[id];
            return ctx.Game.Where(p => p.Key != id && p.Value == g && !IsAncestor(ctx, id, p.Key) && !IsAncestor(ctx, p.Key, id)
                                       && ctx.Imp.ContainsKey(p.Key))
                .Select(p => p.Key).OrderBy(k => Order(ctx, k))
                .Select(k => (RectTransform)ctx.Imp[k])
                .Where(rt => rt.gameObject.activeInHierarchy && rt.localRotation == Quaternion.identity).ToList();
        }

        /// <summary>
        ///     Marks the decor of an earlier skin (the prefab was not rebuilt). This run writes onto it in place by name, so its object
        ///     ids stay (a Prefab Variant's overrides on a base's decor keep their target); what this run does not reuse is removed by
        ///     <see cref="DropOldDecor"/>.
        /// </summary>
        private static void RemoveOldDecor(Ctx ctx)
        {
            var old = ctx.GameRoot.GetComponentsInChildren<Transform>(true)
                .Where(t => t != ctx.GameRoot && t.name.StartsWith(DecorPrefix, StringComparison.Ordinal) && Movable(t)
                            && (t.parent == null || !t.parent.name.StartsWith(DecorPrefix, StringComparison.Ordinal)))
                .ToList();
            ctx.OldDecor.UnionWith(old);
        }

        /// <summary>Removes the earlier decor no layer took again.</summary>
        private static void DropOldDecor(Ctx ctx)
        {
            // A tagged layer can name a node with the decor prefix (a skin layer the game toggles by name): that node, and
            // decor holding one, is a target of this run, not leftover decor; its own decor children are still old decor
            var targets = ctx.Primary.Keys.Where(k => k != null).ToList();
            var mapped = new HashSet<Transform>(targets);
            var gone = new List<Transform>();
            var open = new Queue<Transform>(ctx.OldDecor.Where(t => t != null));
            while (open.Count > 0)
            {
                var t = open.Dequeue();
                if (ctx.Decor.Contains(t)) continue;
                if (!targets.Any(k => k.IsChildOf(t)))
                {
                    // Another frame skinning the same prefab (a second state, a sibling page) owns decor under the nodes this
                    // frame does not map or keeps: only decor of a node this run maps is this run's to drop
                    var owner = t.parent;
                    while (owner != null && owner.name.StartsWith(DecorPrefix, StringComparison.Ordinal)) owner = owner.parent;
                    if (owner != null && (!mapped.Contains(owner) || ctx.Kept.Any(k => k != null && owner.IsChildOf(k)))) continue;
                    gone.Add(t);
                    continue;
                }
                foreach (Transform c in t)
                    if (c.name.StartsWith(DecorPrefix, StringComparison.Ordinal) && Movable(c)) open.Enqueue(c);
            }
            foreach (var t in gone) Object.DestroyImmediate(t.gameObject);
            if (gone.Count > 0) ctx.Report.warnings.Add($"removed {gone.Count} old decor");
            ctx.OldDecor.Clear();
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

            ctx.Report.counts.decor++;
            var inherited = InheritedDecor(ctx, g, copy.name);
            if (inherited != null)
            {
                SyncInto(copy.transform, inherited);
                Object.DestroyImmediate(copy);
                ctx.Decor.Add(inherited);
                ctx.Report.counts.decorInherited++;
                return inherited;
            }

            ctx.Decor.Add(copy.transform);
            return copy.transform;
        }

        /// <summary>
        ///     Decor of the same name already under <paramref name="g"/>: from a base prefab (a Prefab Variant skinned from an
        ///     instance of the base's design; it cannot be removed, so a new copy would stack on top) or from an earlier skin (reused to keep its ids).
        /// </summary>
        private static Transform InheritedDecor(Ctx ctx, Transform g, string name)
        {
            foreach (Transform child in g)
                if (child.name == name && (!Movable(child) || ctx.OldDecor.Contains(child)) && !ctx.Decor.Contains(child)) return child;
            return null;
        }

        /// <summary>
        ///     Writes the fresh decor copy onto the inherited decor as overrides: rect, active state, component values
        ///     (missing components added, extra Behaviours turned off), children paired by name and order (new ones moved
        ///     in, inherited ones the copy lacks turned off). Only values that differ from the base stay as overrides.
        /// </summary>
        private static void SyncInto(Transform fresh, Transform old)
        {
            if (fresh is RectTransform f && old is RectTransform o)
            {
                o.anchorMin = f.anchorMin;
                o.anchorMax = f.anchorMax;
                o.pivot = f.pivot;
                o.sizeDelta = f.sizeDelta;
                o.anchoredPosition = f.anchoredPosition;
            }
            old.localScale = fresh.localScale;
            old.localRotation = fresh.localRotation;
            if (old.gameObject.activeSelf != fresh.gameObject.activeSelf) old.gameObject.SetActive(fresh.gameObject.activeSelf);

            var used = new HashSet<Component>();
            foreach (var c in fresh.GetComponents<Component>())
            {
                if (c == null || c is Transform) continue;
                var target = old.GetComponents(c.GetType()).FirstOrDefault(x => !used.Contains(x));
                UnityEditorInternal.ComponentUtility.CopyComponent(c);
                if (target != null) UnityEditorInternal.ComponentUtility.PasteComponentValues(target);
                else
                {
                    UnityEditorInternal.ComponentUtility.PasteComponentAsNew(old.gameObject);
                    target = old.GetComponents(c.GetType()).Last();
                }
                used.Add(target);
            }
            foreach (var c in old.GetComponents<Component>())
            {
                if (c == null || c is Transform || used.Contains(c)) continue;
                if (Movable(old) && !(c is CanvasRenderer)) Object.DestroyImmediate(c);
                else if (c is Behaviour b && b.enabled) b.enabled = false;
            }

            var oldChildren = old.Cast<Transform>().ToList();
            var taken = new HashSet<Transform>();
            foreach (var child in fresh.Cast<Transform>().ToList())
            {
                var match = oldChildren.FirstOrDefault(x => x.name == child.name && !taken.Contains(x));
                if (match != null)
                {
                    taken.Add(match);
                    SyncInto(child, match);
                }
                else child.SetParent(old, false);
            }
            foreach (var child in oldChildren)
            {
                if (taken.Contains(child)) continue;
                if (Movable(child)) Object.DestroyImmediate(child.gameObject);
                else if (child.gameObject.activeSelf) child.gameObject.SetActive(false);
            }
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

        private static void DisableLeftovers(Ctx ctx, long id)
        {
            if (RectOnly(ctx, id)) return;

            var mapped = new HashSet<Transform>(ctx.Primary.Keys.Where(k => k != null));
            foreach (Transform child in ctx.Game[id]) Leftover(ctx, child, mapped);
        }

        private static void Leftover(Ctx ctx, Transform t, HashSet<Transform> mapped)
        {
            // TMP's own sub-mesh objects (fallback-font glyphs) belong to their text, not to the design
            if (ctx.Decor.Contains(t) || ctx.Kept.Contains(t) || mapped.Contains(t) || t.GetComponent<TMP_SubMeshUI>() != null) return;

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

        private static void MeasureRects(Ctx ctx, List<long> primaries)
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

        private static bool IsAncestor(Ctx ctx, long ancestor, long id)
        {
            for (var cur = id; ctx.Nodes.TryGetValue(cur, out var n) && n.parent != 0; cur = n.parent)
                if (n.parent == ancestor) return true;
            return false;
        }

        /// <summary>
        ///     <c>skin: rect</c> sets the rect and keeps the game's look. A node the skin made (this run, or an earlier one:
        ///     <see cref="FigCraftNodeId.created" />) has no game look to keep, so it takes the layer's art like any other
        ///     node (an art instance tagged onto a node the prefab lacked got an empty RectTransform).
        /// </summary>
        private static bool RectOnly(Ctx ctx, long id) => ctx.Nodes[id].skin == "rect" && !MadeBySkin(ctx, id);

        private static bool MadeBySkin(Ctx ctx, long id) =>
            ctx.Game.TryGetValue(id, out var g) && g != null && (ctx.Created.Contains(g) || g.TryGetComponent(out FigCraftNodeId mark) && mark.created);

        private static bool IsPrimary(Ctx ctx, long id) => ctx.Game.TryGetValue(id, out var t) && ctx.Primary.TryGetValue(t, out var p) && p == id;

        private static bool IsBridge(Component c) => c.GetType().Namespace?.StartsWith(BridgeNamespace, StringComparison.Ordinal) == true;

        private static int Depth(Transform t, Transform root)
        {
            var d = 0;
            for (; t != null && t != root; t = t.parent) d++;
            return d;
        }

        private static int Order(Ctx ctx, long id) => Array.FindIndex(ctx.Screen.nodes, n => n.id == id);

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
