using System.Collections.Generic;
using System.IO;
using System.Linq;
using FigCraftBridge.Editor.Skin;
using FigCraftBridge.Runtime.UI;
using NUnit.Framework;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;

namespace FigCraftBridge.Tests
{
    /// <summary>Skin target mode: making missing nodes, component and bind tags, matching by layer id, prune.</summary>
    public class FigCraftSkinTests
    {
        private const string Root = "Assets/FcbSkinTests";
        private const string ImportRoot = Root + "/Import";
        private const string Imported = ImportRoot + "/Screen-Test.prefab";
        private const string Game = Root + "/screen_test.prefab";
        private const string Output = "Library/FigCraftBridge/skin-tests";

        private struct Layer
        {
            public int Id, Parent;
            public string Name, Unity, Component, Bind;
            public float X, Y, W, H;
            public bool Text;
            public string Line, MainAlign, CrossAlign;
            public float Gap;
            public bool HugW, HugFrameW;
        }

        [SetUp]
        public void SetUp()
        {
            AssetDatabase.DeleteAsset(Root);
            AssetDatabase.CreateFolder("Assets", "FcbSkinTests");
            AssetDatabase.CreateFolder(Root, "Import");
            MakeGamePrefab();
        }

        [TearDown]
        public void TearDown()
        {
            AssetDatabase.DeleteAsset(Root);
        }

        [Test]
        public void MakesMissingNodeWithComponentsAndBindsFields()
        {
            var report = Skin(Layers());
            Assert.IsTrue(report.ok, Describe(report));
            Assert.AreEqual(3, report.counts.created, Describe(report));

            var go = PrefabUtility.LoadPrefabContents(Game);
            try
            {
                var c = go.GetComponent<SkinTestController>();
                var made = go.transform.Find("Panel/New");
                Assert.NotNull(made, "Panel/New made");
                Assert.NotNull(made.GetComponent<Button>());
                Assert.AreSame(made.GetComponent<Button>(), c.NewButton);
                Assert.AreSame(go.transform.Find("Panel/Close").GetComponent<Button>(), c.Close);
                Assert.AreSame(go.transform.Find("Panel").gameObject, c.Panel);
                var label = made.Find("Content/Label");
                Assert.NotNull(label, "Panel/New/Content/Label made, Content on the way");
                Assert.AreEqual("NEW", label.GetComponent<TextMeshProUGUI>().text);
                var mark = made.GetComponent<FigCraftNodeId>();
                Assert.AreEqual(4, mark.id);
                Assert.AreEqual(1, mark.frame);
                Assert.IsTrue(mark.created);
                Assert.That(report.unbound.Any(u => u.Contains("_missing")), Describe(report));
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(go);
            }
        }

        [Test]
        public void BindsArraysInLayerOrderAndByIndex()
        {
            var layers = Layers();
            Set(layers, 3, (ref Layer l) => l.Bind = "_close, _tabs[]");
            Set(layers, 4, (ref Layer l) => l.Bind = "SkinTestController._newButton; _tabs[]");
            var report = Skin(layers);
            Assert.IsTrue(report.ok, Describe(report));

            var go = PrefabUtility.LoadPrefabContents(Game);
            try
            {
                var c = go.GetComponent<SkinTestController>();
                Assert.AreEqual(2, c.Tabs.Length);
                Assert.AreSame(c.Close, c.Tabs[0]);
                Assert.AreSame(c.NewButton, c.Tabs[1]);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(go);
            }

            Set(layers, 3, (ref Layer l) => l.Bind = "_close, _tabs[1]");
            Set(layers, 4, (ref Layer l) => l.Bind = "_newButton, _tabs[0]");
            report = Skin(layers);
            Assert.IsTrue(report.ok, Describe(report));
            go = PrefabUtility.LoadPrefabContents(Game);
            try
            {
                var c = go.GetComponent<SkinTestController>();
                Assert.AreSame(c.NewButton, c.Tabs[0]);
                Assert.AreSame(c.Close, c.Tabs[1]);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(go);
            }
        }

        [Test]
        public void RetaggedLayerKeepsItsNodeById()
        {
            var layers = Layers();
            Assert.IsTrue(Skin(layers).ok);
            // The layer moved in FigCraft: its path tag no longer names the node the first skin made
            Set(layers, 4, (ref Layer l) => l.Unity = "screen_test/Panel/Renamed");
            var report = Skin(layers);
            Assert.IsTrue(report.ok, Describe(report));
            Assert.AreEqual(0, report.counts.created, Describe(report));
            Assert.GreaterOrEqual(report.counts.matchedById, 1);

            var go = PrefabUtility.LoadPrefabContents(Game);
            try
            {
                Assert.IsNull(go.transform.Find("Panel/Renamed"));
                Assert.AreSame(go.transform.Find("Panel/New").GetComponent<Button>(), go.GetComponent<SkinTestController>().NewButton);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(go);
            }
        }

        [Test]
        public void PruneTouchesOnlyNodesWhoseLayerIsGone()
        {
            Assert.IsTrue(Skin(Layers()).ok);
            var without = Layers().Where(l => l.Id != 4 && l.Id != 5).ToList();

            var report = Skin(without);
            Assert.IsTrue(report.ok, Describe(report));
            Assert.AreEqual(2, report.counts.orphans, Describe(report));
            Assert.AreEqual(0, report.counts.pruned);
            Assert.NotNull(Find("Panel/New"), "no --prune: kept");

            report = Skin(without, "off");
            Assert.AreEqual(2, report.counts.pruned, Describe(report));
            Assert.AreEqual(false, Find("Panel/New"), "--prune off");

            report = Skin(without, "delete");
            Assert.IsTrue(report.ok, Describe(report));
            Assert.IsNull(Find("Panel/New"), "--prune delete");
            Assert.NotNull(Find("Panel/Extra"), "a node no layer ever marked stays");
        }

        [Test]
        public void BindErrorFailsAndSavesNothing()
        {
            var before = File.ReadAllText(Game);
            var layers = Layers();
            Set(layers, 3, (ref Layer l) => l.Bind = "_nope");
            var report = Skin(layers);
            Assert.IsFalse(report.ok);
            Assert.That(report.bindErrors.Any(e => e.Contains("_nope")), Describe(report));
            Assert.AreEqual(before, File.ReadAllText(Game), "prefab not saved");

            Set(layers, 3, (ref Layer l) => l.Bind = "_close");
            Set(layers, 6, (ref Layer l) => l.Bind = "_newButton");
            Set(layers, 6, (ref Layer l) => l.Unity = "screen_test/Panel/Extra");
            report = Skin(layers);
            Assert.IsFalse(report.ok, "wrong type: Extra has no Button");
            Assert.That(report.bindErrors.Any(e => e.Contains("Button")), Describe(report));
        }

        [Test]
        public void TaggedNodeWithDecorPrefixSurvivesReskin()
        {
            // 0.1.28: a node whose name starts with fc_ was collected as old decor and destroyed even when a layer tags it
            // (a tab skin the game toggles by name, or a node under such a holder); the next pass then hit the destroyed target
            var go = PrefabUtility.LoadPrefabContents(Game);
            try
            {
                var panel = go.transform.Find("Panel");
                Child(panel, "fc_Tab-On").gameObject.AddComponent<Image>();
                Child(Child(panel, "fc_Holder"), "Mark").gameObject.AddComponent<Image>();
                PrefabUtility.SaveAsPrefabAsset(go, Game);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(go);
            }

            var layers = Layers();
            layers.Add(new Layer { Id = 7, Parent = 2, Name = "fc_Tab-On", Unity = "fc_Tab-On", X = 160, Y = 700, W = 300, H = 120 });
            layers.Add(new Layer { Id = 8, Parent = 2, Name = "Mark", Unity = "fc_Holder/Mark", X = 500, Y = 700, W = 120, H = 120 });
            // 0.1.30: decor inside a tagged fc_ node was never collected as old decor, so each pass stacked one more copy
            layers.Add(new Layer { Id = 9, Parent = 7, Name = "Face", X = 170, Y = 710, W = 280, H = 100 });
            for (var pass = 1; pass <= 3; pass++)
            {
                var report = Skin(layers);
                Assert.IsTrue(report.ok, $"pass {pass}: {Describe(report)}");
                Assert.AreEqual(0, report.counts.created - (pass == 1 ? 3 : 0), $"pass {pass}: no tagged fc_ node made again; {Describe(report)}");
                Assert.NotNull(Find("Panel/fc_Tab-On"), $"pass {pass}: tagged fc_ node kept");
                Assert.NotNull(Find("Panel/fc_Holder/Mark"), $"pass {pass}: tagged node under an fc_ holder kept");
                Assert.AreEqual(1, CountChildren("Panel/fc_Tab-On", "fc_Face"), $"pass {pass}: one decor copy in the tagged fc_ node; {Describe(report)}");
            }
        }

        [Test]
        public void GridTakesCellSizeGapsAndPaddingFromFigCraftCells()
        {
            // 0.1.34: cells under a GridLayoutGroup only got a LayoutElement, so a gap changed in FigCraft never reached the game
            EditGame(panel =>
            {
                var grid = Child(panel, "Grid").gameObject.AddComponent<GridLayoutGroup>();
                grid.cellSize = new Vector2(100f, 100f);
                grid.spacing = new Vector2(10f, 10f);
                grid.childAlignment = TextAnchor.UpperCenter;
                grid.constraint = GridLayoutGroup.Constraint.FixedColumnCount;
                grid.constraintCount = 2;
                for (var i = 0; i < 5; i++) Child(grid.transform, "Cell" + i).gameObject.AddComponent<Image>();
            });

            // 3 columns of 180 × 160, gaps 30 × 44, centred in a 720 wide grid (60 each side), 20 from its top
            var layers = Layers();
            layers.Add(new Layer { Id = 10, Parent = 2, Name = "Grid", Unity = "Grid", X = 180, Y = 700, W = 720, H = 600 });
            for (var i = 0; i < 5; i++)
                layers.Add(new Layer { Id = 11 + i, Parent = 10, Name = "Cell" + i, Unity = "Cell" + i, X = 240 + i % 3 * 210, Y = 720 + i / 3 * 204, W = 180, H = 160 });

            for (var pass = 1; pass <= 2; pass++)
            {
                var report = Skin(layers);
                Assert.IsTrue(report.ok, $"pass {pass}: {Describe(report)}");
                Assert.IsFalse(report.warnings.Any(w => w.Contains("cells land")), $"pass {pass}: {Describe(report)}");
                Assert.AreEqual(pass == 1, report.layout.Any(l => l.Contains("from the FigCraft cells")), $"pass {pass}: changes once, then holds");
                ReadGame(go =>
                {
                    var grid = go.transform.Find("Panel/Grid").GetComponent<GridLayoutGroup>();
                    Assert.AreEqual(new Vector2(180f, 160f), grid.cellSize);
                    Assert.AreEqual(new Vector2(30f, 44f), grid.spacing);
                    Assert.AreEqual(3, grid.constraintCount);
                    Assert.AreEqual(GridLayoutGroup.Corner.UpperLeft, grid.startCorner);
                    Assert.AreEqual(GridLayoutGroup.Axis.Horizontal, grid.startAxis);
                    Assert.AreEqual(20, grid.padding.top);
                    Assert.AreEqual(0, grid.padding.left - grid.padding.right, "centred: the sides stay even");
                });
            }
        }

        [Test]
        public void RowTakesSpacingAndPaddingFromFigCraftCells()
        {
            EditGame(panel =>
            {
                var row = Child(panel, "Row").gameObject.AddComponent<HorizontalLayoutGroup>();
                row.spacing = 5f;
                row.childAlignment = TextAnchor.UpperLeft;
                row.childControlWidth = row.childControlHeight = false;
                row.childForceExpandWidth = row.childForceExpandHeight = false;
                foreach (var name in new[] { "A", "B", "C" }) Child(row.transform, name).gameObject.AddComponent<Image>();
            });

            var layers = Layers();
            layers.Add(new Layer { Id = 20, Parent = 2, Name = "Row", Unity = "Row", X = 160, Y = 1100, W = 760, H = 100 });
            var names = new[] { "A", "B", "C" };
            for (var i = 0; i < 3; i++)
                layers.Add(new Layer { Id = 21 + i, Parent = 20, Name = names[i], Unity = names[i], X = 200 + i * 130, Y = 1110, W = 100, H = 80 });

            var report = Skin(layers);
            Assert.IsTrue(report.ok, Describe(report));
            Assert.IsFalse(report.warnings.Any(w => w.Contains("cells land")), Describe(report));
            ReadGame(go =>
            {
                var row = go.transform.Find("Panel/Row").GetComponent<HorizontalLayoutGroup>();
                Assert.AreEqual(30f, row.spacing);
                Assert.AreEqual(40, row.padding.left);
                Assert.AreEqual(10, row.padding.top);
                // the row does not control its children's size: the rect takes the FigCraft size, not only the LayoutElement
                Assert.AreEqual(new Vector2(100f, 80f), ((RectTransform)go.transform.Find("Panel/Row/B")).sizeDelta);
            });
        }

        [Test]
        public void ComponentTagLineCentresIconAndHuggingValue()
        {
            // 0.1.48: a game cost line (icon + value box, no layout group) kept FigCraft's fixed boxes: the value sat left in an
            // 80 px box, so the line's ink missed the face centre by ~24 px. The component tag now adds the frame's auto layout.
            EditGame(panel =>
            {
                var cost = Child(panel, "Cost");
                Child(cost, "Icon").gameObject.AddComponent<Image>();
                Child(Child(cost, "ValueBox"), "Value").gameObject.AddComponent<TextMeshProUGUI>().text = "25";
            });

            var layers = Layers();
            layers.Add(new Layer
            {
                Id = 30, Parent = 2, Name = "Cost", Unity = "Cost", Component = "HorizontalLayoutGroup", X = 140, Y = 1100, W = 800, H = 48,
                Line = "horizontal", Gap = 8, MainAlign = "center", CrossAlign = "center"
            });
            layers.Add(new Layer { Id = 31, Parent = 30, Name = "Icon", Unity = "Icon", X = 492, Y = 1104, W = 40, H = 40 });
            layers.Add(new Layer
            {
                Id = 32, Parent = 30, Name = "ValueBox", Unity = "ValueBox", Component = "HorizontalLayoutGroup", X = 540, Y = 1100, W = 48, H = 48,
                Line = "horizontal", CrossAlign = "center", HugFrameW = true
            });
            layers.Add(new Layer { Id = 33, Parent = 32, Name = "Value", Unity = "Value", X = 540, Y = 1103, W = 48, H = 42, Text = true, HugW = true });

            for (var pass = 1; pass <= 2; pass++)
            {
                var report = Skin(layers);
                Assert.IsTrue(report.ok, $"pass {pass}: {Describe(report)}");
                Assert.AreEqual(pass == 1 ? 2 : 0, report.created.Count(c => c.EndsWith("+ HorizontalLayoutGroup")), $"pass {pass}: two line groups once; {Describe(report)}");
                Assert.AreEqual(2, report.layout.Count(c => c.Contains("HorizontalLayoutGroup from layer")), $"pass {pass}: set from FigCraft every pass");
            }
            ReadGame(go =>
            {
                var cost = (RectTransform)go.transform.Find("Panel/Cost");
                var row = cost.GetComponent<HorizontalLayoutGroup>();
                Assert.AreEqual(TextAnchor.MiddleCenter, row.childAlignment);
                Assert.AreEqual(8f, row.spacing);
                Assert.IsTrue(row.childControlWidth && !row.childForceExpandWidth);
                Assert.NotNull(cost.Find("ValueBox").GetComponent<HorizontalLayoutGroup>());
                Assert.AreEqual(-1f, cost.Find("ValueBox").GetComponent<LayoutElement>().preferredWidth, "the box hugs its value");

                var value = cost.Find("ValueBox/Value").GetComponent<TextMeshProUGUI>();
                foreach (var text in new[] { "10", "75", "1.2K", "12345" })
                {
                    value.text = text;
                    value.ForceMeshUpdate();
                    LayoutRebuilder.ForceRebuildLayoutImmediate(cost);
                    var icon = (RectTransform)cost.Find("Icon");
                    var box = (RectTransform)cost.Find("ValueBox");
                    var mid = (icon.offsetMin.x + box.offsetMax.x) * 0.5f;
                    var centre = cost.rect.width * 0.5f;
                    Assert.AreEqual(centre, mid, 1f, $"'{text}': icon + value centred on the line");
                    Assert.AreEqual(value.preferredWidth, box.rect.width, 1f, $"'{text}': the box is the value's width");
                }
            });
        }

        #region Fixtures

        private static void EditGame(System.Action<Transform> edit)
        {
            var go = PrefabUtility.LoadPrefabContents(Game);
            try
            {
                edit(go.transform.Find("Panel"));
                PrefabUtility.SaveAsPrefabAsset(go, Game);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(go);
            }
        }

        private static void ReadGame(System.Action<GameObject> read)
        {
            var go = PrefabUtility.LoadPrefabContents(Game);
            try
            {
                read(go);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(go);
            }
        }

        private static List<Layer> Layers() => new List<Layer>
        {
            new Layer { Id = 1, Parent = 0, Name = "Screen-Test", X = 0, Y = 0, W = 1080, H = 2400 },
            new Layer { Id = 2, Parent = 1, Name = "Panel", Unity = "screen_test/Panel", Bind = "_panel", X = 140, Y = 600, W = 800, H = 900 },
            new Layer { Id = 3, Parent = 2, Name = "Btn-Close", Unity = "Close", Bind = "_close", X = 840, Y = 620, W = 80, H = 80 },
            new Layer { Id = 4, Parent = 2, Name = "Btn-New", Unity = "New", Component = "Button", Bind = "_newButton", X = 340, Y = 1300, W = 400, H = 140 },
            new Layer { Id = 5, Parent = 4, Name = "Label", Unity = "Content/Label", X = 380, Y = 1330, W = 320, H = 80, Text = true },
            new Layer { Id = 6, Parent = 1, Name = "Title", X = 240, Y = 400, W = 600, H = 120, Text = true }
        };

        private static void Set(List<Layer> layers, int id, SetLayer change)
        {
            var i = layers.FindIndex(l => l.Id == id);
            var l = layers[i];
            change(ref l);
            layers[i] = l;
        }

        private delegate void SetLayer(ref Layer layer);

        /// <summary>Null when the game prefab has no node at <paramref name="path" />, else whether it is active.</summary>
        private static bool? Find(string path)
        {
            var go = PrefabUtility.LoadPrefabContents(Game);
            try
            {
                var t = go.transform.Find(path);
                return t == null ? (bool?)null : t.gameObject.activeSelf;
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(go);
            }
        }

        private static int CountChildren(string path, string name)
        {
            var go = PrefabUtility.LoadPrefabContents(Game);
            try
            {
                var t = go.transform.Find(path);
                return t == null ? -1 : t.Cast<Transform>().Count(c => c.name == name);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(go);
            }
        }

        private static FigCraftSkin.Report Skin(List<Layer> layers, string prune = "")
        {
            MakeImportedPrefab(layers);
            var nodes = layers.Select(l => new FigCraftSkin.NodeJob
            {
                id = l.Id, parent = l.Parent, name = l.Name, type = l.Text ? "text" : "frame", nth = 0,
                unity = l.Unity ?? "", anchor = l.Unity != null ? AnchorOf(layers, l) : 0, skin = "", component = l.Component ?? "",
                bind = l.Bind ?? "", x = l.X, y = l.Y, w = l.W, h = l.H, visible = true,
                line = l.Line ?? "", gap = l.Gap, mainAlign = l.MainAlign ?? "", crossAlign = l.CrossAlign ?? "", hugW = l.HugW,
                hugFrameW = l.HugFrameW, padding = l.Line != null ? new float[4] : new float[0]
            }).ToArray();
            var job = new FigCraftSkin.Job
            {
                output = Output, artFolder = Root + "/Art", importRoot = ImportRoot, prune = prune,
                screens = new[] { new FigCraftSkin.ScreenJob { screen = "Screen-Test", imported = Imported, game = Game, nodes = nodes } }
            };
            FigCraftSkin.SkinJson(JsonUtility.ToJson(job));
            return JsonUtility.FromJson<FigCraftSkin.Report>(File.ReadAllText(Path.Combine(Output, "Screen-Test.report.json")));
        }

        private static int AnchorOf(List<Layer> layers, Layer l)
        {
            for (var p = layers.FirstOrDefault(x => x.Id == l.Parent); p.Id != 0; p = layers.FirstOrDefault(x => x.Id == p.Parent))
                if (p.Unity != null || p.Parent == 0) return p.Id;
            return 0;
        }

        private static void MakeImportedPrefab(List<Layer> layers)
        {
            var made = new Dictionary<int, RectTransform>();
            foreach (var l in layers)
            {
                var go = new GameObject(l.Name, typeof(RectTransform));
                var rt = (RectTransform)go.transform;
                if (l.Parent == 0) rt.sizeDelta = new Vector2(l.W, l.H);
                else
                {
                    var parent = layers.First(x => x.Id == l.Parent);
                    rt.SetParent(made[l.Parent], false);
                    rt.anchorMin = rt.anchorMax = rt.pivot = new Vector2(0f, 1f);
                    rt.anchoredPosition = new Vector2(l.X - parent.X, -(l.Y - parent.Y));
                    rt.sizeDelta = new Vector2(l.W, l.H);
                }
                if (l.Text) go.AddComponent<TextMeshProUGUI>().text = l.Name == "Label" ? "NEW" : "TITLE";
                else if (l.Parent != 0) go.AddComponent<Image>().color = new Color(0.2f, 0.1f, 0.05f);
                made[l.Id] = rt;
            }
            PrefabUtility.SaveAsPrefabAsset(made[1].gameObject, Imported);
            Object.DestroyImmediate(made[1].gameObject);
        }

        private static void MakeGamePrefab()
        {
            var root = new GameObject("screen_test", typeof(RectTransform));
            root.AddComponent<SkinTestController>();
            var panel = Child(root.transform, "Panel");
            panel.gameObject.AddComponent<Image>();
            var close = Child(panel, "Close");
            close.gameObject.AddComponent<Image>();
            close.gameObject.AddComponent<Button>();
            Child(panel, "Extra").gameObject.AddComponent<Image>();
            PrefabUtility.SaveAsPrefabAsset(root, Game);
            Object.DestroyImmediate(root);
        }

        private static RectTransform Child(Transform parent, string name)
        {
            var go = new GameObject(name, typeof(RectTransform));
            go.transform.SetParent(parent, false);
            return (RectTransform)go.transform;
        }

        private static string Describe(FigCraftSkin.Report r) =>
            $"unresolved: {string.Join(" | ", r.unresolved)}; bindErrors: {string.Join(" | ", r.bindErrors)}; created: {string.Join(" | ", r.created)}; " +
            $"orphans: {string.Join(" | ", r.orphans)}; warnings: {string.Join(" | ", r.warnings.Take(8))}";

        #endregion
    }
}
