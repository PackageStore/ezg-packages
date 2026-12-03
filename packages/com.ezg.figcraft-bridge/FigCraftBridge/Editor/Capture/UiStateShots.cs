using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;

namespace FigCraftBridge.Editor.Capture
{
    /// <summary>
    /// Proof shots of one screen state in play mode, for agents (call it through an execute-code tool, no menu). By default one
    /// Game view shot at the design size (1080 × 2400) plus, with <c>walkRoot</c>, a <see cref="UiCapture"/> JSON of the live UI tree;
    /// <c>devices</c> adds Device Simulator shots (<see cref="FoldedAndUnfolded"/> = a foldable phone folded and unfolded).
    /// <para>Each step waits until the player side reports the target's screen size (and safe area on a simulated device) and holds
    /// still for a few frames, hides dev overlays, completes running tweens, and keeps every ScrollRect where the first shot had it.
    /// The Game view shot turns safe-area components off (the Editor reports a wrong safe area there) and stretches them full screen,
    /// as on a phone with no notch; simulated devices turn them on again. Each shot logs one line to &lt;dir&gt;/&lt;state&gt;.safearea.log
    /// (screen, safe area, the rect of each safe-area node); &lt;dir&gt;/&lt;state&gt;.done lists the files when all are written.</para>
    /// </summary>
    public static class UiStateShots
    {
        #region Fields

        /// <summary>Foldable phone, folded (screen 0) and unfolded (screen 1): a narrow and a wide ratio in one device.</summary>
        public static readonly string[] FoldedAndUnfolded = { "Samsung Galaxy Z Fold2 5G#0", "Samsung Galaxy Z Fold2 5G#1" };

        /// <summary>Dev overlays hidden before each shot (by GameObject name).</summary>
        public static readonly List<string> HiddenNodeNames = new List<string> { "CheatMenu", "fpsTes", "VersionText", "[EZG StatsOverlay]" };

        public const string LIVE_DIR = "Library/FigCraftBridge/capture-live/";

        private const int SETTLE_FRAMES = 12;

        /// <summary>Frames the player Screen and safe area must hold still (matching the target) before a shot: safe areas update in
        /// Update, frame fitters in LateUpdate, canvases rebuild at the end of the frame.</summary>
        private const int STILL_FRAMES = 6;

        /// <summary>Editor ticks after which a step shoots anyway; the log then says NOT MATCHED and Debug.LogError fires.</summary>
        private const int READY_TIMEOUT = 600;

        private const float RECT_TOL = 2f;
        private const BindingFlags ANY = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
        private const BindingFlags ANY_STATIC = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;

        private static readonly Dictionary<ScrollRect, Vector2> ScrollMarks = new Dictionary<ScrollRect, Vector2>();
        private static readonly Type GameViewType = Type.GetType("UnityEditor.GameView,UnityEditor");
        private static readonly Type GameViewSizesType = Type.GetType("UnityEditor.GameViewSizes,UnityEditor");
        private static readonly Type GameViewSizeType = Type.GetType("UnityEditor.GameViewSize,UnityEditor");
        private static readonly Type GameViewSizeKindType = Type.GetType("UnityEditor.GameViewSizeType,UnityEditor");
        private static readonly Type SimulatorType = Type.GetType("UnityEditor.DeviceSimulation.SimulatorWindow,UnityEditor.DeviceSimulatorModule");
        private static readonly Type SafeAreaType = Type.GetType("Ezg.Core.UI.SafeArea, Ezg.Core");

        // DOTween ships without an asmdef: call it through reflection when the project has it
        private static readonly MethodInfo DoTweenCompleteAll =
            Type.GetType("DG.Tweening.DOTween, DOTween")?.GetMethod("CompleteAll", new[] { typeof(bool) });

        /// <summary>Safe-area components turned off for the Game view shot: component → its rect (anchor min / max, offset min / max).</summary>
        private static readonly Dictionary<MonoBehaviour, Vector2[]> Parked = new Dictionary<MonoBehaviour, Vector2[]>();

        /// <summary>Component type names that hold the safe area; each shot logs their rects.</summary>
        private static readonly string[] SafeNodeTypes = { "SafeArea", "FrameFit" };

        // Screen read in an Editor callback gives the Editor window size: measured in Application.onBeforeRender (player loop, after LateUpdate)
        private static Vector2Int _playerSize;
        private static Rect _playerArea;
        private static int _stillFrames;

        #endregion

        #region Public

        /// <summary>
        /// Shoots state <paramref name="state"/> into <paramref name="dir"/> as Game_&lt;state&gt;_&lt;size or device&gt;.png. With
        /// <paramref name="walkRoot"/> (the name of the open screen's root GameObject) also writes <see cref="LIVE_DIR"/>&lt;walkKey&gt;.json.
        /// </summary>
        /// <param name="devices">Device Simulator devices, "&lt;friendly name&gt;" or "&lt;friendly name&gt;#&lt;screen index&gt;"; null = Game view only.</param>
        /// <param name="beforeShot">Called right before each size change (press a button again so a toast is on screen on every device).</param>
        public static void Run(string dir, string state, string walkRoot = null, string walkKey = null, string[] devices = null,
            Action beforeShot = null, int width = 1080, int height = 2400)
        {
            Directory.CreateDirectory(dir);
            string done = Path.Combine(dir, state + ".done");
            string logPath = Path.Combine(dir, state + ".safearea.log");
            if (File.Exists(done)) File.Delete(done);
            string sizeLabel = $"{width}x{height}";
            var steps = new List<Step>();
            var files = new List<string>();
            var log = new StringBuilder();
            Target target = null;
            steps.Add(new Step(() =>
            {
                target = Game(width, height);
                SafeAreaOff();
                beforeShot?.Invoke();
            }, () => Ready(target)));
            steps.Add(new Step(() =>
            {
                if (!string.IsNullOrEmpty(walkRoot))
                {
                    GameObject go = Find(walkRoot);
                    if (go != null) UiCapture.WalkLive((RectTransform)go.transform, walkKey ?? walkRoot, LIVE_DIR + (walkKey ?? walkRoot) + ".json");
                    else Debug.LogError($"[UiStateShots] {state}: no active GameObject named {walkRoot}");
                }
                MarkScrolls();
                files.Add(Shot(dir, state, sizeLabel, target, log));
            }));
            if (devices != null && devices.Length > 0)
            {
                if (SimulatorType == null) Debug.LogError("[UiStateShots] Device Simulator is not available: device shots skipped");
                else
                {
                    foreach (string spec in devices)
                    {
                        string device = spec;
                        int screen = 0;
                        int hash = spec.LastIndexOf('#');
                        if (hash > 0 && int.TryParse(spec.Substring(hash + 1), out int parsed))
                        {
                            device = spec.Substring(0, hash);
                            screen = parsed;
                        }
                        string label = new string(device.Where(char.IsLetterOrDigit).ToArray()) + (screen > 0 ? "-s" + screen : "");
                        steps.Add(new Step(() =>
                        {
                            SafeAreaOn();
                            target = Device(device, screen);
                            beforeShot?.Invoke();
                        }, () => Ready(target)));
                        steps.Add(new Step(() =>
                        {
                            RestoreScrolls();
                            files.Add(Shot(dir, state, label, target, log));
                        }));
                    }
                }
            }
            steps.Add(new Step(() =>
            {
                SafeAreaOn();
                Game(width, height);
            }));
            steps.Add(new Step(() =>
            {
                SameBytes(files, log);
                File.WriteAllText(logPath, log.ToString());
                File.WriteAllText(done, string.Join("\n", files));
                Application.onBeforeRender -= MeasurePlayer;
            }));

            Application.onBeforeRender -= MeasurePlayer;
            Application.onBeforeRender += MeasurePlayer;
            int index = 0;
            int wait = SETTLE_FRAMES;
            int waited = 0;
            EditorApplication.CallbackFunction tick = null;
            tick = () =>
            {
                if (!EditorApplication.isPlaying)
                {
                    EditorApplication.update -= tick;
                    Application.onBeforeRender -= MeasurePlayer;
                    return;
                }
                if (--wait > 0) return;

                // After a size change: wait until the player side matches the target before the shot step
                Step prev = index > 0 ? steps[index - 1] : null;
                if (prev?.ready != null && !prev.ready() && ++waited < READY_TIMEOUT)
                {
                    wait = 1;
                    return;
                }
                if (prev?.ready != null && target != null) target.waited = waited;
                if (prev?.ready != null && waited >= READY_TIMEOUT && target != null)
                {
                    target.timedOut = true;
                    Debug.LogError($"[UiStateShots] {state}: {target.name} not matched after {READY_TIMEOUT} ticks — player {_playerSize.x} × {_playerSize.y} safe area {_playerArea}");
                }
                waited = 0;

                HideDev();
                try
                {
                    steps[index].act();
                }
                catch (Exception e)
                {
                    Debug.LogError("[UiStateShots] " + state + " step " + index + ": " + e);
                }
                index++;
                wait = SETTLE_FRAMES;
                if (index >= steps.Count) EditorApplication.update -= tick;
            };
            EditorApplication.update += tick;
        }

        /// <summary>Turns off dev overlays (<see cref="HiddenNodeNames"/>): proof shows no dev tools.</summary>
        public static void HideDev()
        {
            foreach (GameObject go in Resources.FindObjectsOfTypeAll<GameObject>())
            {
                if (!go.scene.IsValid() || !go.activeSelf) continue;
                if (HiddenNodeNames.Contains(go.name)) go.SetActive(false);
            }
        }

        #endregion

        #region Private

        private static void SafeAreaOff()
        {
            if (SafeAreaType == null) return;
            foreach (UnityEngine.Object item in Resources.FindObjectsOfTypeAll(SafeAreaType))
            {
                var area = (MonoBehaviour)item;
                if (!area.gameObject.scene.IsValid() || !area.enabled || Parked.ContainsKey(area)) continue;

                var rect = (RectTransform)area.transform;
                Parked[area] = new[] { rect.anchorMin, rect.anchorMax, rect.offsetMin, rect.offsetMax };
                area.enabled = false;
                rect.anchorMin = Vector2.zero;
                rect.anchorMax = Vector2.one;
                rect.offsetMin = Vector2.zero;
                rect.offsetMax = Vector2.zero;
            }
        }

        private static void SafeAreaOn()
        {
            foreach (KeyValuePair<MonoBehaviour, Vector2[]> pair in Parked)
            {
                if (pair.Key == null) continue;

                var rect = (RectTransform)pair.Key.transform;
                rect.anchorMin = pair.Value[0];
                rect.anchorMax = pair.Value[1];
                rect.offsetMin = pair.Value[2];
                rect.offsetMax = pair.Value[3];
                pair.Key.enabled = true;
            }
            Parked.Clear();
        }

        // A resolution change scrolls a clamped ScrollRect away: every device is shot at the first shot's scroll position
        private static void MarkScrolls()
        {
            ScrollMarks.Clear();
            foreach (ScrollRect scroll in UnityEngine.Object.FindObjectsByType<ScrollRect>(FindObjectsSortMode.None))
            {
                if (scroll.content != null) ScrollMarks[scroll] = scroll.content.anchoredPosition;
            }
        }

        private static void RestoreScrolls()
        {
            foreach (KeyValuePair<ScrollRect, Vector2> pair in ScrollMarks)
            {
                if (pair.Key == null || pair.Key.content == null) continue;

                pair.Key.StopMovement();
                pair.Key.content.anchoredPosition = pair.Value;
            }
        }

        private static GameObject Find(string name)
        {
            foreach (GameObject go in Resources.FindObjectsOfTypeAll<GameObject>())
            {
                if (go.scene.IsValid() && go.activeInHierarchy && go.name.Replace("(Clone)", string.Empty) == name) return go;
            }
            return null;
        }

        private static string Shot(string dir, string state, string size, Target target, StringBuilder log)
        {
            // A page slide tween still running would show two pages at once: finish every tween first
            DoTweenCompleteAll?.Invoke(null, new object[] { true });
            string path = Path.Combine(dir, $"Game_{state}_{size}.png");
            Canvas.ForceUpdateCanvases();
            LogShot(log, Path.GetFileName(path), target);
            ScreenCapture.CaptureScreenshot(path);
            return path;
        }

        private static void MeasurePlayer()
        {
            var size = new Vector2Int(Screen.width, Screen.height);
            Rect area = Screen.safeArea;
            if (size == _playerSize && area == _playerArea)
            {
                _stillFrames++;
                return;
            }

            _playerSize = size;
            _playerArea = area;
            _stillFrames = 0;
        }

        /// <summary>The player side shows the target's size (and safe area on a simulated device) and has held still long enough.</summary>
        private static bool Ready(Target target)
        {
            if (target == null) return true;
            if (target.simulator != null) target.Read();
            if (_playerSize != target.size || _stillFrames < STILL_FRAMES) return false;
            return target.area == null || Near(_playerArea, target.area.Value, 0.5f);
        }

        /// <summary>One log line per shot: target, player size and safe area, then each safe-area node's screen rect, matched or OFF.</summary>
        private static void LogShot(StringBuilder log, string file, Target target)
        {
            var full = new Rect(0f, 0f, _playerSize.x, _playerSize.y);
            // Game view: safe areas are off (a phone with no notch), so the nodes fill the screen; a simulated device: the device's safe area
            Rect want = target?.area ?? full;
            log.Append($"{file} · {target?.name ?? "?"} · screen {_playerSize.x} × {_playerSize.y} · safe area {Fmt(_playerArea)}");
            if (target?.area != null) log.Append($" · device says {Fmt(target.area.Value)}");
            if (target != null) log.Append($" · waited {SETTLE_FRAMES + target.waited} ticks");
            if (target != null && target.timedOut) log.Append(" · NOT MATCHED");
            log.Append('\n');
            foreach (MonoBehaviour mb in UnityEngine.Object.FindObjectsByType<MonoBehaviour>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                bool parked = mb != null && Parked.ContainsKey(mb);
                if (mb == null || !(mb.isActiveAndEnabled || parked && mb.gameObject.activeInHierarchy)
                    || Array.IndexOf(SafeNodeTypes, mb.GetType().Name) < 0) continue;
                if (!(mb.transform is RectTransform rt)) continue;

                Rect rect = ScreenRect(rt);
                string verdict = mb.GetType().Name == "FrameFit" ? $"scale {rt.localScale.x:0.###}" : Near(rect, want, RECT_TOL) ? "matched" : "OFF";
                log.Append($"    {mb.GetType().Name}{(parked ? " (off for the Game view)" : "")} {NodePath(rt)} {Fmt(rect)} {verdict}\n");
            }
        }

        /// <summary>Two shots with the same bytes go to the log: right for a screen anchored to the centre or bottom only; a screen with a
        /// top-anchored header that matches byte for byte is suspect (read its OFF lines).</summary>
        private static void SameBytes(List<string> files, StringBuilder log)
        {
            var hashes = new Dictionary<string, string>();
            using var sha = System.Security.Cryptography.SHA256.Create();
            foreach (string file in files.Where(File.Exists))
                hashes[file] = Convert.ToBase64String(sha.ComputeHash(File.ReadAllBytes(file)));
            foreach (string a in hashes.Keys)
            {
                foreach (string b in hashes.Keys)
                {
                    if (string.CompareOrdinal(a, b) < 0 && hashes[a] == hashes[b])
                        log.Append($"same bytes: {Path.GetFileName(a)} = {Path.GetFileName(b)}\n");
                }
            }
        }

        private static Rect ScreenRect(RectTransform rt)
        {
            var corners = new Vector3[4];
            rt.GetWorldCorners(corners);
            Canvas canvas = rt.GetComponentInParent<Canvas>();
            Camera cam = canvas == null || canvas.rootCanvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.rootCanvas.worldCamera;
            Vector2 a = RectTransformUtility.WorldToScreenPoint(cam, corners[0]);
            Vector2 b = RectTransformUtility.WorldToScreenPoint(cam, corners[2]);
            return Rect.MinMaxRect(Mathf.Min(a.x, b.x), Mathf.Min(a.y, b.y), Mathf.Max(a.x, b.x), Mathf.Max(a.y, b.y));
        }

        private static string NodePath(Transform t)
        {
            string path = t.name;
            for (Transform p = t.parent; p != null; p = p.parent) path = p.name + "/" + path;
            return path;
        }

        private static bool Near(Rect a, Rect b, float tol) =>
            Mathf.Abs(a.xMin - b.xMin) <= tol && Mathf.Abs(a.yMin - b.yMin) <= tol && Mathf.Abs(a.xMax - b.xMax) <= tol && Mathf.Abs(a.yMax - b.yMax) <= tol;

        private static string Fmt(Rect r) => $"({r.x:0.#}, {r.y:0.#}, {r.width:0.#} × {r.height:0.#})";

        private static Target Game(int width, int height)
        {
            CloseSimulator();
            EditorWindow view = EditorWindow.GetWindow(GameViewType);
            GameViewType.GetMethod("SizeSelectionCallback", ANY).Invoke(view, new object[] { GameViewSizeIndex(width, height), null });
            view.Focus();
            return new Target { name = $"Game view {width} × {height}", size = new Vector2Int(width, height) };
        }

        /// <summary>Index of the fixed-resolution Game view size width × height in the current platform group; added as a custom size when
        /// missing (a per-machine index would point at another size on another machine).</summary>
        private static int GameViewSizeIndex(int width, int height)
        {
            object sizes = typeof(ScriptableSingleton<>).MakeGenericType(GameViewSizesType).GetProperty("instance", ANY_STATIC).GetValue(null);
            object groupType = GameViewSizesType.GetProperty("currentGroupType", ANY_STATIC).GetValue(null);
            object group = GameViewSizesType.GetMethod("GetGroup", ANY).Invoke(sizes, new[] { groupType });
            Type groupClass = group.GetType();
            object fixedKind = Enum.Parse(GameViewSizeKindType, "FixedResolution");
            int total = (int)groupClass.GetMethod("GetTotalCount", ANY).Invoke(group, null);
            for (int i = 0; i < total; i++)
            {
                object size = groupClass.GetMethod("GetGameViewSize", ANY).Invoke(group, new object[] { i });
                if ((int)GameViewSizeType.GetProperty("width", ANY).GetValue(size) == width
                    && (int)GameViewSizeType.GetProperty("height", ANY).GetValue(size) == height
                    && GameViewSizeType.GetProperty("sizeType", ANY).GetValue(size).Equals(fixedKind)) return i;
            }

            object added = Activator.CreateInstance(GameViewSizeType, fixedKind, width, height, $"{width}x{height}");
            groupClass.GetMethod("AddCustomSize", ANY).Invoke(group, new[] { added });
            return (int)groupClass.GetMethod("GetTotalCount", ANY).Invoke(group, null) - 1;
        }

        private static Target Device(string name, int screen)
        {
            foreach (EditorWindow view in Resources.FindObjectsOfTypeAll(GameViewType)) view.Close();
            EditorWindow sim = EditorWindow.GetWindow(SimulatorType);
            object main = SimulatorType.GetProperty("main", ANY).GetValue(sim);
            var list = (Array)main.GetType().GetProperty("devices", ANY).GetValue(main);
            int index = -1;
            for (int i = 0; i < list.Length && index < 0; i++)
            {
                object asset = list.GetValue(i);
                object info = asset.GetType().GetField("deviceInfo", ANY)?.GetValue(asset);
                if (info?.GetType().GetField("friendlyName", ANY)?.GetValue(info) as string == name) index = i;
            }
            if (index < 0) throw new Exception("Device Simulator has no device named " + name);

            main.GetType().GetProperty("deviceIndex", ANY).SetValue(main, index);
            if (screen > 0) SetScreen(sim, main, name, screen);
            sim.Focus();
            var target = new Target { name = name + (screen > 0 ? " screen " + screen : ""), simulator = main };
            target.Read();
            return target;
        }

        /// <summary>Switches a device with several screens (a foldable unfolded) to screen <paramref name="screen"/>; the simulator keeps the
        /// index in screenIndex or m_ScreenIndex depending on the Unity version.</summary>
        private static void SetScreen(EditorWindow sim, object main, string name, int screen)
        {
            foreach (object owner in new[] { main, sim })
            {
                PropertyInfo prop = owner.GetType().GetProperty("screenIndex", ANY);
                if (prop != null && prop.CanWrite)
                {
                    prop.SetValue(owner, screen);
                    return;
                }
                FieldInfo field = owner.GetType().GetField("m_ScreenIndex", ANY);
                if (field != null)
                {
                    field.SetValue(owner, screen);
                    return;
                }
            }
            throw new Exception($"Device Simulator could not switch {name} to screen {screen}");
        }

        private static void CloseSimulator()
        {
            if (SimulatorType == null) return;
            foreach (EditorWindow sim in Resources.FindObjectsOfTypeAll(SimulatorType)) sim.Close();
        }

        /// <summary>The Game view size or device of a step: the player screen size and safe area it should show (simulated: read from the
        /// device's ScreenSimulation).</summary>
        private sealed class Target
        {
            public string name;
            public Vector2Int size;
            public Rect? area;
            public object simulator;
            public bool timedOut;
            public int waited;

            public void Read()
            {
                object screen = simulator.GetType().GetProperty("ScreenSimulation", ANY).GetValue(simulator);
                if (screen == null) return;

                Type type = screen.GetType();
                size = new Vector2Int((int)type.GetProperty("width", ANY).GetValue(screen), (int)type.GetProperty("height", ANY).GetValue(screen));
                area = (Rect)type.GetProperty("safeArea", ANY).GetValue(screen);
            }
        }

        private sealed class Step
        {
            public readonly Action act;
            public readonly Func<bool> ready;

            public Step(Action act, Func<bool> ready = null)
            {
                this.act = act;
                this.ready = ready;
            }
        }

        #endregion
    }
}
