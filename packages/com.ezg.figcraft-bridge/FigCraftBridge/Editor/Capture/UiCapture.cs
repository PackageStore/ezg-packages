using System;
using System.Collections.Generic;
using System.IO;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;

namespace FigCraftBridge.Editor.Capture
{
    /// <summary>
    /// Writes a UGUI tree to JSON: rects, sprites (rect, 9-slice border, colour), texts (font, size, colour, glyph ink box, lines),
    /// shadows / outlines, canvas-group alpha and nested prefab chains. Only data: cutting or tinting art happens on the reader's
    /// side from the source files. Readers: <c>Tools~/figcraft_text_clearance.py</c> (text clearance gate) and any script that rebuilds a
    /// design frame from a running game.
    /// <para>Prefabs, headless: <c>Unity -batchmode -executeMethod FigCraftBridge.Editor.Capture.UiCapture.Run</c> with <c>FCB_CAPTURE_JOB</c>
    /// = a job JSON (<see cref="Job"/>). Each prefab sits in a world-space canvas of the job's frame size at scale 1, so coordinates are
    /// design-frame pixels.</para>
    /// <para>Live, in play mode: <see cref="WalkLive"/> on the root of the screen the player sees (see <see cref="UiStateShots"/>).</para>
    /// </summary>
    public static class UiCapture
    {
        #region Fields

        public const string JOB_ENV = "FCB_CAPTURE_JOB";
        public const string INK_ENV = "FCB_CAPTURE_INK";
        private const float DEFAULT_FRAME_W = 1080f;
        private const float DEFAULT_FRAME_H = 2400f;
        private const float REFERENCE_PPU = 100f;
        private const float MIN_ALPHA = 0.004f;

        // Filled by JsonUtility
#pragma warning disable CS0649
        [Serializable]
        private class Job
        {
            public string output = "Library/FigCraftBridge/capture";
            public bool render;
            public float frameWidth = DEFAULT_FRAME_W;
            public float frameHeight = DEFAULT_FRAME_H;
            public JobItem[] items;
        }

        [Serializable]
        private class JobItem
        {
            public string key;
            public string prefab;
            public bool keepRootSize;
            public float width;
            public float height;
        }
#pragma warning restore CS0649

        [Serializable]
        private class Capture
        {
            public string key;
            public string prefab;
            public float frameW = DEFAULT_FRAME_W;
            public float frameH = DEFAULT_FRAME_H;
            public List<Node> nodes = new List<Node>();
            public List<string> warnings = new List<string>();
        }

        [Serializable]
        private class Node
        {
            public int id;
            public int parent;
            public string name;
            public string path;
            public float x, y, w, h;
            public float rotation;
            public float alpha = 1f;
            public bool clip;
            public string[] prefabChain;
            public string kind = "container";
            public ImageData image;
            public TextData text;
            public EffectData shadow;
            public EffectData outline;
        }

        [Serializable]
        private class ImageData
        {
            public string asset;
            public string sprite;
            public float texW, texH;
            public float rx, ry, rw, rh;
            public float bl, bb, br, bt;
            public float borderScale = 1f;
            public string type;
            public bool fillCenter = true;
            public bool preserveAspect;
            public float fillAmount = 1f;
            public string fillMethod;
            public float r = 1f, g = 1f, b = 1f, a = 1f;
            public bool raw;
        }

        [Serializable]
        private class TextData
        {
            public string chars;
            public string font;
            public float size;
            public float r = 1f, g = 1f, b = 1f, a = 1f;
            public bool gradient;
            public float gr = 1f, gg = 1f, gb = 1f;
            public string alignH;
            public string alignV;
            public bool upper;
            public bool bold;
            public bool italic;
            public float spacing;
            public float lineSpacing;
            public bool wrap;
            public bool autoSize;
            public float inkX, inkY, inkW, inkH;

            /// <summary>The ink box is the real glyph box (new captures, or an old one <see cref="RemeasureInk"/> measured again).</summary>
            public bool inkGlyph;

            /// <summary>Set by <see cref="RemeasureInk"/>: how far the ink moved from the old capture (frame px).</summary>
            public float inkDx, inkDy;
            public float outlineWidth;
            public float or_, og, ob, oa;
            public bool underlay;

            /// <summary>Font size per line when lines differ (rich text &lt;size=70%&gt;); empty with one size.</summary>
            public float[] lineSizes;
        }

        [Serializable]
        private class EffectData
        {
            public float r, g, b, a;
            public float dx, dy;
        }

        #endregion

        #region Public

        /// <summary>Batchmode entry: reads the job named by <see cref="JOB_ENV"/>, writes &lt;output&gt;/&lt;key&gt;.json per prefab; exit 1 on error.</summary>
        public static void Run()
        {
            int code = 0;
            try
            {
                string jobPath = Environment.GetEnvironmentVariable(JOB_ENV);
                if (string.IsNullOrEmpty(jobPath) || !File.Exists(jobPath)) throw new Exception(JOB_ENV + " names no job file: " + jobPath);

                Job job = JsonUtility.FromJson<Job>(File.ReadAllText(jobPath));
                Directory.CreateDirectory(job.output);
                var frame = new Vector2(job.frameWidth > 0f ? job.frameWidth : DEFAULT_FRAME_W, job.frameHeight > 0f ? job.frameHeight : DEFAULT_FRAME_H);
                foreach (JobItem item in job.items)
                {
                    Capture capture = CaptureOne(item, frame, job.render ? Path.Combine(job.output, item.key + ".png") : null);
                    File.WriteAllText(Path.Combine(job.output, item.key + ".json"), JsonUtility.ToJson(capture, true));
                    Debug.Log($"[UiCapture] {item.key}: {capture.nodes.Count} nodes, {capture.warnings.Count} warnings");
                }
            }
            catch (Exception e)
            {
                Debug.LogError("[UiCapture] " + e);
                code = 1;
            }

            if (Application.isBatchMode) EditorApplication.Exit(code);
        }

        /// <summary>
        /// Measures the ink of an old capture again (its ink was textBounds) without rebuilding the screen state: each text is laid out
        /// again in a TMP of the same font, size, alignment and spacing on a temporary canvas; the new ink is the old one moved by
        /// (glyph box − textBounds), written to inkDx / inkDy. Captures measured already (inkGlyph) are skipped. Returns the texts measured.
        /// </summary>
        public static int RemeasureInk(string jsonPath)
        {
            var capture = JsonUtility.FromJson<Capture>(File.ReadAllText(jsonPath));
            var canvasGo = new GameObject("FcbInk", typeof(RectTransform), typeof(Canvas));
            canvasGo.GetComponent<Canvas>().renderMode = RenderMode.WorldSpace;
            ((RectTransform)canvasGo.transform).sizeDelta = new Vector2(capture.frameW, capture.frameH);
            var fonts = new Dictionary<string, TMP_FontAsset>();
            int count = 0;
            try
            {
                foreach (Node node in capture.nodes)
                {
                    TextData t = node.text;
                    if (node.kind != "text" || t == null || t.inkGlyph || string.IsNullOrEmpty(t.chars)) continue;

                    TMP_FontAsset font = Font(t.font, fonts);
                    if (font == null)
                    {
                        capture.warnings.Add("INK_NO_FONT " + node.path);
                        continue;
                    }

                    var go = new GameObject("t", typeof(RectTransform));
                    go.transform.SetParent(canvasGo.transform, false);
                    ((RectTransform)go.transform).sizeDelta = new Vector2(node.w, node.h);
                    var tmp = go.AddComponent<TextMeshProUGUI>();
                    tmp.font = font;
                    tmp.richText = false;
                    tmp.enableAutoSizing = false;
                    tmp.fontSize = t.size;
                    tmp.textWrappingMode = TextWrappingModes.NoWrap;
                    tmp.overflowMode = TextOverflowModes.Overflow;
                    tmp.characterSpacing = t.spacing;
                    tmp.lineSpacing = t.lineSpacing;
                    FontStyles style = FontStyles.Normal;
                    if (t.upper) style |= FontStyles.UpperCase;
                    if (t.bold) style |= FontStyles.Bold;
                    if (t.italic) style |= FontStyles.Italic;
                    tmp.fontStyle = style;
                    if (Enum.TryParse(t.alignH, out HorizontalAlignmentOptions h)) tmp.horizontalAlignment = h;
                    if (Enum.TryParse(t.alignV, out VerticalAlignmentOptions v)) tmp.verticalAlignment = v;
                    tmp.text = t.chars;
                    tmp.ForceMeshUpdate(true, true);

                    Bounds bounds = tmp.textBounds;
                    GlyphBounds(tmp, out Vector2 lo, out Vector2 hi);
                    t.inkDx = lo.x - bounds.min.x;
                    t.inkDy = bounds.max.y - hi.y;
                    t.inkX += t.inkDx;
                    t.inkY += t.inkDy;
                    t.inkW = hi.x - lo.x;
                    t.inkH = hi.y - lo.y;
                    t.inkGlyph = true;
                    UnityEngine.Object.DestroyImmediate(go);
                    count++;
                }
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(canvasGo);
            }

            File.WriteAllText(jsonPath, JsonUtility.ToJson(capture, true));
            return count;
        }

        /// <summary>Batchmode entry of <see cref="RemeasureInk"/>: <see cref="INK_ENV"/> = the JSON paths, comma separated.</summary>
        public static void RunRemeasure()
        {
            int code = 0;
            try
            {
                foreach (string path in (Environment.GetEnvironmentVariable(INK_ENV) ?? "").Split(','))
                {
                    if (path.Length > 0) Debug.Log($"[UiCapture] ink {path}: {RemeasureInk(path)} texts");
                }
            }
            catch (Exception e)
            {
                Debug.LogError("[UiCapture] " + e);
                code = 1;
            }

            if (Application.isBatchMode) EditorApplication.Exit(code);
        }

        /// <summary>
        /// Captures the running UI tree (play mode, the state the player sees) under <paramref name="root"/>; the frame is its root
        /// canvas, in canvas units (scale to design px with frameW / frameH). Writes <paramref name="jsonPath"/>, returns the node count.
        /// </summary>
        public static int WalkLive(RectTransform root, string key, string jsonPath)
        {
            Settle(root);
            var canvasRect = (RectTransform)root.GetComponentInParent<Canvas>().rootCanvas.transform;
            var corners = new Vector3[4];
            canvasRect.GetWorldCorners(corners);
            var capture = new Capture
            {
                key = key,
                prefab = string.Empty,
                frameW = Mathf.Abs(corners[2].x - corners[0].x),
                frameH = Mathf.Abs(corners[2].y - corners[0].y),
            };
            Walk(root, 0, "", corners[0].x, corners[2].y, capture);
            Directory.CreateDirectory(Path.GetDirectoryName(jsonPath));
            File.WriteAllText(jsonPath, JsonUtility.ToJson(capture, true));
            return capture.nodes.Count;
        }

        #endregion

        #region Private

        private static Capture CaptureOne(JobItem item, Vector2 frame, string pngPath)
        {
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(item.prefab);
            if (asset == null) throw new Exception("No prefab at " + item.prefab);

            var canvasGo = new GameObject("FcbCanvas", typeof(RectTransform), typeof(Canvas));
            var canvas = canvasGo.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            canvas.vertexColorAlwaysGammaSpace = true;
            var canvasRect = (RectTransform)canvasGo.transform;
            canvasRect.sizeDelta = frame;
            canvasRect.position = Vector3.zero;

            var instance = (GameObject)PrefabUtility.InstantiatePrefab(asset, canvasGo.transform);
            var root = (RectTransform)instance.transform;
            if (item.width > 0f && item.height > 0f)
            {
                // A part laid out by its user (a 180 px tall bar slot): capture at that size, top-left.
                root.anchorMin = root.anchorMax = root.pivot = new Vector2(0f, 1f);
                root.anchoredPosition = Vector2.zero;
                root.sizeDelta = new Vector2(item.width, item.height);
            }
            else if (!item.keepRootSize)
            {
                root.anchorMin = Vector2.zero;
                root.anchorMax = Vector2.one;
                root.offsetMin = Vector2.zero;
                root.offsetMax = Vector2.zero;
            }
            root.localScale = Vector3.one;
            root.localRotation = Quaternion.identity;

            Settle(root);

            var capture = new Capture { key = item.key, prefab = item.prefab, frameW = frame.x, frameH = frame.y };
            var corners = new Vector3[4];
            canvasRect.GetWorldCorners(corners);
            Walk(root, 0, "", corners[0].x, corners[2].y, capture);
            if (!string.IsNullOrEmpty(pngPath)) RenderCanvas(canvasGo, frame, pngPath);

            UnityEngine.Object.DestroyImmediate(canvasGo);
            return capture;
        }

        /// <summary>The prefab as Unity draws it at the frame size (orthographic camera on the world-space canvas): the baseline to compare with.</summary>
        private static void RenderCanvas(GameObject canvasGo, Vector2 frame, string pngPath)
        {
            int w = Mathf.RoundToInt(frame.x), h = Mathf.RoundToInt(frame.y);
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var camGo = new GameObject("FcbCamera");
            RenderTexture previous = RenderTexture.active;
            try
            {
                var cam = camGo.AddComponent<Camera>();
                cam.orthographic = true;
                cam.orthographicSize = frame.y / 2f;
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = Color.black;
                cam.cullingMask = ~0;
                cam.nearClipPlane = 0.1f;
                cam.farClipPlane = 100f;
                cam.transform.position = canvasGo.transform.position + new Vector3(0f, 0f, -10f);
                cam.targetTexture = rt;
                canvasGo.GetComponent<Canvas>().worldCamera = cam;
                Canvas.ForceUpdateCanvases();
                cam.Render();

                RenderTexture.active = rt;
                var tex = new Texture2D(w, h, TextureFormat.RGBA32, false);
                tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                tex.Apply();
                File.WriteAllBytes(pngPath, tex.EncodeToPNG());
                UnityEngine.Object.DestroyImmediate(tex);
            }
            finally
            {
                RenderTexture.active = previous;
                UnityEngine.Object.DestroyImmediate(camGo);
                rt.Release();
                UnityEngine.Object.DestroyImmediate(rt);
            }
        }

        /// <summary>Rebuilds layouts deepest first, updates the canvases and builds text meshes (so ink boxes are right).</summary>
        internal static void Settle(RectTransform root)
        {
            Canvas.ForceUpdateCanvases();
            var groups = root.GetComponentsInChildren<LayoutGroup>(false);
            for (int pass = 0; pass < 2; pass++)
            {
                for (int i = groups.Length - 1; i >= 0; i--) LayoutRebuilder.ForceRebuildLayoutImmediate((RectTransform)groups[i].transform);
                Canvas.ForceUpdateCanvases();
            }
            foreach (TMP_Text text in root.GetComponentsInChildren<TMP_Text>(false)) text.ForceMeshUpdate(true, true);
        }

        private static void Walk(RectTransform rt, int parent, string parentPath, float left, float top, Capture capture)
        {
            if (!rt.gameObject.activeInHierarchy) return;

            var corners = new Vector3[4];
            rt.GetWorldCorners(corners);
            var node = new Node
            {
                id = capture.nodes.Count + 1,
                parent = parent,
                name = rt.name,
                path = parentPath.Length == 0 ? rt.name : parentPath + "/" + rt.name,
                x = Mathf.Min(corners[0].x, corners[2].x) - left,
                y = top - Mathf.Max(corners[0].y, corners[2].y),
                w = Mathf.Abs(corners[2].x - corners[0].x),
                h = Mathf.Abs(corners[2].y - corners[0].y),
                alpha = GroupAlpha(rt),
                clip = rt.GetComponent<RectMask2D>() != null || IsMask(rt),
                prefabChain = PrefabChain(rt.gameObject),
            };
            float z = rt.eulerAngles.z;
            if (z > 180f) z -= 360f;
            if (Mathf.Abs(z) > 0.5f)
            {
                node.rotation = z;
                node.w = rt.rect.width * Mathf.Abs(rt.lossyScale.x);
                node.h = rt.rect.height * Mathf.Abs(rt.lossyScale.y);
                Vector3 center = rt.TransformPoint(rt.rect.center);
                node.x = center.x - left - node.w * 0.5f;
                node.y = top - center.y - node.h * 0.5f;
            }

            ReadGraphic(rt, node, left, top, capture);
            ReadEffects(rt, node);
            capture.nodes.Add(node);

            for (int i = 0; i < rt.childCount; i++)
            {
                if (rt.GetChild(i) is RectTransform child) Walk(child, node.id, node.path, left, top, capture);
            }
        }

        private static void ReadGraphic(RectTransform rt, Node node, float left, float top, Capture capture)
        {
            if (rt.TryGetComponent(out TMP_Text tmp) && tmp.enabled)
            {
                ReadText(tmp, node, left, top);
                return;
            }

            if (rt.TryGetComponent(out Text legacy) && legacy.enabled && !string.IsNullOrEmpty(legacy.text))
            {
                node.kind = "text";
                TextGenerator generator = legacy.cachedTextGenerator;
                int size = legacy.resizeTextForBestFit && generator.fontSizeUsedForBestFit > 0 ? generator.fontSizeUsedForBestFit : legacy.fontSize;
                node.text = new TextData
                {
                    chars = legacy.text, font = legacy.font != null ? legacy.font.name : "", size = size,
                    r = legacy.color.r, g = legacy.color.g, b = legacy.color.b, a = legacy.color.a,
                    alignH = legacy.alignment.ToString(), alignV = legacy.alignment.ToString(),
                    inkX = node.x, inkY = node.y, inkW = node.w, inkH = node.h,
                };
                IList<UIVertex> verts = generator.verts;
                if (verts.Count > 0)
                {
                    float minX = float.MaxValue, minY = float.MaxValue, maxX = float.MinValue, maxY = float.MinValue;
                    foreach (UIVertex v in verts)
                    {
                        Vector3 p = legacy.transform.TransformPoint(v.position);
                        minX = Mathf.Min(minX, p.x);
                        maxX = Mathf.Max(maxX, p.x);
                        minY = Mathf.Min(minY, p.y);
                        maxY = Mathf.Max(maxY, p.y);
                    }
                    node.text.inkX = minX - left;
                    node.text.inkY = top - maxY;
                    node.text.inkW = maxX - minX;
                    node.text.inkH = maxY - minY;
                    // A dynamic font's quads are the glyph bitmap boxes, as tight as TMP's glyph bounds
                    node.text.inkGlyph = true;
                }
                capture.warnings.Add("legacy-text " + node.path);
                return;
            }

            bool showsGraphic = !IsMask(rt) || rt.GetComponent<Mask>().showMaskGraphic;
            if (rt.TryGetComponent(out Image image) && image.enabled && showsGraphic && image.color.a > MIN_ALPHA)
            {
                // overrideSprite is the sprite drawn now (a SpriteSwap pressed / disabled state sets it), not the base sprite
                Sprite shown = image.overrideSprite;
                node.kind = shown != null ? "image" : "solid";
                node.image = new ImageData
                {
                    type = image.type.ToString(), fillCenter = image.fillCenter, preserveAspect = image.preserveAspect,
                    fillAmount = image.fillAmount, fillMethod = image.fillMethod.ToString(),
                    r = image.color.r, g = image.color.g, b = image.color.b, a = image.color.a,
                };
                if (shown != null) ReadSprite(shown, image.pixelsPerUnitMultiplier, node.image);
                return;
            }

            if (rt.TryGetComponent(out RawImage raw) && raw.enabled && raw.texture != null && raw.color.a > MIN_ALPHA)
            {
                node.kind = "image";
                string path = AssetDatabase.GetAssetPath(raw.texture);
                node.image = new ImageData
                {
                    raw = true, asset = path, sprite = raw.texture.name, texW = raw.texture.width, texH = raw.texture.height,
                    rx = raw.uvRect.x * raw.texture.width, ry = raw.uvRect.y * raw.texture.height,
                    rw = raw.uvRect.width * raw.texture.width, rh = raw.uvRect.height * raw.texture.height,
                    type = "Simple", r = raw.color.r, g = raw.color.g, b = raw.color.b, a = raw.color.a,
                };
                if (string.IsNullOrEmpty(path)) capture.warnings.Add("rawimage-no-asset " + node.path);
            }
        }

        private static void ReadSprite(Sprite sprite, float ppuMultiplier, ImageData data)
        {
            data.asset = AssetDatabase.GetAssetPath(sprite);
            data.sprite = sprite.name;
            data.texW = sprite.texture.width;
            data.texH = sprite.texture.height;
            // A Tight sprite mesh's textureRect drops the transparent margin, but Image (preserveAspect) draws the whole rect: take the
            // rect so the design draws the icon at the game's size; only a packed sprite's textureRect points at its atlas place.
            Rect rect = sprite.packed ? sprite.textureRect : sprite.rect;
            data.rx = rect.x;
            data.ry = rect.y;
            data.rw = rect.width;
            data.rh = rect.height;
            Vector4 border = sprite.border;
            data.bl = border.x;
            data.bb = border.y;
            data.br = border.z;
            data.bt = border.w;
            // On screen a 9-slice border is sprite border × (reference PPU / sprite PPU) / the Image's PPU multiplier (canvas scale 1)
            data.borderScale = REFERENCE_PPU / sprite.pixelsPerUnit / Mathf.Max(0.0001f, ppuMultiplier);
        }

        private static void ReadText(TMP_Text tmp, Node node, float left, float top)
        {
            string chars = Lines(tmp);
            if (tmp.color.a <= MIN_ALPHA) return;

            // An empty text in a prefab is a slot the game fills at run time: kept so a reader can place sample text named after the node
            node.kind = string.IsNullOrWhiteSpace(chars) ? "textslot" : "text";
            GlyphBounds(tmp, out Vector2 lo, out Vector2 hi);
            Vector3 min = tmp.transform.TransformPoint(lo);
            Vector3 max = tmp.transform.TransformPoint(hi);
            var data = new TextData
            {
                chars = chars,
                font = tmp.font != null ? tmp.font.name : "",
                size = tmp.fontSize,
                r = tmp.color.r, g = tmp.color.g, b = tmp.color.b, a = tmp.color.a,
                alignH = tmp.horizontalAlignment.ToString(),
                alignV = tmp.verticalAlignment.ToString(),
                upper = (tmp.fontStyle & FontStyles.UpperCase) != 0 || (tmp.fontStyle & FontStyles.SmallCaps) != 0,
                bold = (tmp.fontStyle & FontStyles.Bold) != 0,
                italic = (tmp.fontStyle & FontStyles.Italic) != 0,
                spacing = tmp.characterSpacing,
                lineSpacing = tmp.lineSpacing,
                wrap = tmp.textWrappingMode != TextWrappingModes.NoWrap,
                autoSize = tmp.enableAutoSizing,
                inkX = Mathf.Min(min.x, max.x) - left,
                inkY = top - Mathf.Max(min.y, max.y),
                inkW = Mathf.Abs(max.x - min.x),
                inkH = Mathf.Abs(max.y - min.y),
                inkGlyph = true,
            };
            if (tmp.enableVertexGradient)
            {
                data.gradient = true;
                data.r = tmp.colorGradient.topLeft.r;
                data.g = tmp.colorGradient.topLeft.g;
                data.b = tmp.colorGradient.topLeft.b;
                data.gr = tmp.colorGradient.bottomLeft.r;
                data.gg = tmp.colorGradient.bottomLeft.g;
                data.gb = tmp.colorGradient.bottomLeft.b;
            }

            Material material = tmp.fontSharedMaterial;
            if (material != null)
            {
                if (material.IsKeywordEnabled("OUTLINE_ON") || (material.HasProperty("_OutlineWidth") && material.GetFloat("_OutlineWidth") > 0.01f))
                {
                    data.outlineWidth = material.HasProperty("_OutlineWidth") ? material.GetFloat("_OutlineWidth") * tmp.fontSize * 0.25f : 0f;
                    Color oc = material.HasProperty("_OutlineColor") ? material.GetColor("_OutlineColor") : Color.black;
                    data.or_ = oc.r;
                    data.og = oc.g;
                    data.ob = oc.b;
                    data.oa = oc.a;
                }
                data.underlay = material.IsKeywordEnabled("UNDERLAY_ON");
            }
            data.lineSizes = LineSizes(tmp);
            node.text = data;
        }

        private static float[] LineSizes(TMP_Text tmp)
        {
            TMP_TextInfo info = tmp.textInfo;
            if (info == null || info.lineCount <= 1) return null;

            var sizes = new float[info.lineCount];
            bool mixed = false;
            for (int l = 0; l < info.lineCount; l++)
            {
                int first = info.lineInfo[l].firstVisibleCharacterIndex;
                sizes[l] = first >= 0 && first < info.characterCount ? info.characterInfo[first].pointSize : tmp.fontSize;
                mixed |= Mathf.Abs(sizes[l] - sizes[0]) > 0.5f;
            }

            return mixed ? sizes : null;
        }

        private static TMP_FontAsset Font(string name, Dictionary<string, TMP_FontAsset> cache)
        {
            if (cache.TryGetValue(name ?? "", out TMP_FontAsset font)) return font;

            foreach (string guid in AssetDatabase.FindAssets("t:TMP_FontAsset"))
            {
                var asset = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(AssetDatabase.GUIDToAssetPath(guid));
                if (asset != null && asset.name == name)
                {
                    font = asset;
                    break;
                }
            }
            cache[name ?? ""] = font;
            return font;
        }

        /// <summary>
        /// The real ink box: the union of the visible characters' glyph boxes (TMP topLeft / bottomRight, no padding). textBounds spans
        /// the font's ascender and descender (a 30 px serif can measure 39 px), not the ink, and would put a design text placed by its
        /// ink top about 10 px too high. No visible character → textBounds.
        /// </summary>
        private static void GlyphBounds(TMP_Text tmp, out Vector2 lo, out Vector2 hi)
        {
            TMP_TextInfo info = tmp.textInfo;
            lo = new Vector2(float.MaxValue, float.MaxValue);
            hi = new Vector2(float.MinValue, float.MinValue);
            for (int i = 0; info != null && i < info.characterCount; i++)
            {
                TMP_CharacterInfo c = info.characterInfo[i];
                if (!c.isVisible) continue;

                lo = Vector2.Min(lo, Vector2.Min(c.topLeft, c.bottomRight));
                hi = Vector2.Max(hi, Vector2.Max(c.topLeft, c.bottomRight));
            }

            if (lo.x > hi.x)
            {
                Bounds bounds = tmp.textBounds;
                lo = bounds.min;
                hi = bounds.max;
            }
        }

        /// <summary>The parsed text, broken where TMP breaks it (a design text box grows with its text and does not wrap by itself).</summary>
        private static string Lines(TMP_Text tmp)
        {
            TMP_TextInfo info = tmp.textInfo;
            if (info == null || info.lineCount <= 1) return tmp.GetParsedText().TrimEnd();

            var sb = new System.Text.StringBuilder();
            for (int l = 0; l < info.lineCount; l++)
            {
                TMP_LineInfo line = info.lineInfo[l];
                var lineText = new System.Text.StringBuilder();
                for (int c = line.firstCharacterIndex; c <= line.lastCharacterIndex && c < info.characterCount; c++)
                {
                    char ch = info.characterInfo[c].character;
                    if (ch != '\n' && ch != '\r') lineText.Append(ch);
                }
                if (l > 0) sb.Append('\n');
                sb.Append(lineText.ToString().TrimEnd());
            }
            return sb.ToString();
        }

        private static void ReadEffects(RectTransform rt, Node node)
        {
            foreach (Shadow effect in rt.GetComponents<Shadow>())
            {
                if (!effect.enabled) continue;

                var data = new EffectData
                {
                    r = effect.effectColor.r, g = effect.effectColor.g, b = effect.effectColor.b, a = effect.effectColor.a,
                    dx = effect.effectDistance.x, dy = -effect.effectDistance.y,
                };
                if (effect is Outline) node.outline = data;
                else node.shadow = data;
            }
        }

        private static bool IsMask(RectTransform rt) => rt.TryGetComponent(out Mask mask) && mask.enabled;

        private static float GroupAlpha(Transform t)
        {
            float alpha = 1f;
            for (Transform cur = t; cur != null; cur = cur.parent)
            {
                if (!cur.TryGetComponent(out CanvasGroup group) || !group.enabled) continue;

                alpha *= group.alpha;
                if (group.ignoreParentGroups) break;
            }
            return alpha;
        }

        /// <summary>Asset paths from the nearest prefab to the base prefab (only when the node is the root of a nested prefab).</summary>
        private static string[] PrefabChain(GameObject go)
        {
            if (!PrefabUtility.IsAnyPrefabInstanceRoot(go)) return Array.Empty<string>();

            var chain = new List<string>();
            UnityEngine.Object current = go;
            for (int guard = 0; guard < 8; guard++)
            {
                current = PrefabUtility.GetCorrespondingObjectFromSource(current);
                if (current == null) break;

                string path = AssetDatabase.GetAssetPath(current);
                if (chain.Count == 0 || chain[chain.Count - 1] != path) chain.Add(path);
            }
            return chain.ToArray();
        }

        #endregion
    }
}
