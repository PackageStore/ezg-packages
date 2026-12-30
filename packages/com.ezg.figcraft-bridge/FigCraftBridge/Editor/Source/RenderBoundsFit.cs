using System.Collections.Generic;
using System.IO;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace FigCraftBridge.Editor.Source
{
    /// <summary>
    ///     FigCraft reports no render bounds, and its unclipped export pads the canvas beyond the ink. When a
    ///     render's size differs from the box the importer computes, the layout-box export is found inside the
    ///     full render by its pixels, the transparent margin is trimmed (never inside the layout box), and the
    ///     result is kept as outsets of the layout box: left, top, right, bottom in design units, negative
    ///     where the render ends inside the box.
    /// </summary>
    public static class RenderBoundsFit
    {
        public const string StorePath = "Library/FigCraftBridge/render-outsets.json";
        const int SamplePixels = 400;
        const byte InkAlpha = 32;
        /// <summary>Per sample, of 1020: a thin line on another part of a pixel in the two exports differs this much at its best place.</summary>
        const int MaxMismatch = 96;

        public static Dictionary<string, float[]> Load()
        {
            try
            {
                return File.Exists(StorePath)
                    ? JsonConvert.DeserializeObject<Dictionary<string, float[]>>(File.ReadAllText(StorePath)) ?? new Dictionary<string, float[]>()
                    : new Dictionary<string, float[]>();
            }
            catch (JsonException)
            {
                return new Dictionary<string, float[]>();
            }
        }

        public static void Save(Dictionary<string, float[]> outsets)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(StorePath) ?? ".");
            File.WriteAllText(StorePath, JsonConvert.SerializeObject(outsets));
        }

        /// <summary>Sets <c>absoluteRenderBounds</c> on a REST node from its layout box grown by the outsets.</summary>
        public static void Apply(JObject node, float[] outsets)
        {
            if (!(node["absoluteBoundingBox"] is JObject box) || outsets == null || outsets.Length != 4) return;
            node["absoluteRenderBounds"] = new JObject
            {
                ["x"] = box.Value<float>("x") - outsets[0],
                ["y"] = box.Value<float>("y") - outsets[1],
                ["width"] = box.Value<float>("width") + outsets[0] + outsets[2],
                ["height"] = box.Value<float>("height") + outsets[1] + outsets[3],
            };
        }

        /// <summary>Main thread only. Rewrites <paramref name="fullPath"/> trimmed; false when the box is not found.</summary>
        public static bool Fit(string fullPath, string boxPath, int scale, out float[] outsets)
        {
            outsets = null;
            var full = Load(fullPath, out var fullWidth, out var fullHeight);
            var box = Load(boxPath, out var boxWidth, out var boxHeight);
            if (full == null || box == null) return false;
            if (!Place(full, fullWidth, fullHeight, box, boxWidth, boxHeight, out var left, out var top)) return false;

            // An arc or an open path renders smaller than its layout box: keep only what the render holds of the box.
            int minX = Mathf.Max(0, left), minY = Mathf.Max(0, top);
            int maxX = Mathf.Min(fullWidth, left + boxWidth) - 1, maxY = Mathf.Min(fullHeight, top + boxHeight) - 1;
            if (Ink(full, fullWidth, fullHeight, 0, out var ink))
            {
                minX = Mathf.Min(minX, ink.xMin);
                minY = Mathf.Min(minY, ink.yMin);
                maxX = Mathf.Max(maxX, ink.xMax - 1);
                maxY = Mathf.Max(maxY, ink.yMax - 1);
            }
            WriteCrop(fullPath, full, fullWidth, new RectInt(minX, minY, maxX - minX + 1, maxY - minY + 1));

            outsets = new[]
            {
                (float)(left - minX) / scale, (float)(top - minY) / scale,
                (float)(maxX - (left + boxWidth - 1)) / scale, (float)(maxY - (top + boxHeight - 1)) / scale,
            };
            return true;
        }

        /// <summary>Finds the box's top left corner in the render's pixels; negative where the render starts inside the box.</summary>
        static bool Place(Color32[] full, int fullWidth, int fullHeight, Color32[] box, int boxWidth, int boxHeight,
            out int left, out int top)
        {
            left = (fullWidth - boxWidth) / 2;
            top = (fullHeight - boxHeight) / 2;
            var samples = new List<int>();
            var step = Mathf.Max(1, boxWidth * boxHeight / (SamplePixels * 4));
            for (var i = 0; i < box.Length && samples.Count < SamplePixels; i += step)
                if (box[i].a > InkAlpha) samples.Add(i);
            if (samples.Count == 0) return false;
            if (!Ink(full, fullWidth, fullHeight, InkAlpha, out var fullInk) ||
                !Ink(box, boxWidth, boxHeight, InkAlpha, out var boxInk)) return false;

            int minLeft = 0, maxLeft = fullWidth - boxWidth, minTop = 0, maxTop = fullHeight - boxHeight;
            if (boxWidth > fullWidth)
            {
                left = fullInk.xMin - boxInk.xMin;
                minLeft = -boxInk.xMin - 1;
                maxLeft = fullWidth - boxInk.xMax + 1;
            }
            if (boxHeight > fullHeight)
            {
                top = fullInk.yMin - boxInk.yMin;
                minTop = -boxInk.yMin - 1;
                maxTop = fullHeight - boxInk.yMax + 1;
            }

            // Stops at the limit: a worse place needs no exact score.
            int Score(int offsetX, int offsetY, int limit)
            {
                var sum = 0;
                foreach (var i in samples)
                {
                    int x = offsetX + i % boxWidth, y = offsetY + i / boxWidth;
                    if (x < 0 || y < 0 || x >= fullWidth || y >= fullHeight) sum += 255 * 4;
                    else
                    {
                        Color32 a = box[i], b = full[y * fullWidth + x];
                        sum += Mathf.Abs(a.r - b.r) + Mathf.Abs(a.g - b.g) + Mathf.Abs(a.b - b.b) + Mathf.Abs(a.a - b.a);
                    }
                    if (sum >= limit) return sum;
                }
                return sum;
            }

            var best = Score(left, top, int.MaxValue);
            if (best > samples.Count * 4)
                for (var y = minTop; y <= maxTop; y++)
                for (var x = minLeft; x <= maxLeft; x++)
                {
                    var score = Score(x, y, best);
                    if (score >= best) continue;
                    best = score;
                    left = x;
                    top = y;
                }
            return best <= samples.Count * MaxMismatch;
        }

        /// <summary>Bounds of the pixels above an alpha, top row first; false when there is none.</summary>
        static bool Ink(Color32[] pixels, int width, int height, byte alpha, out RectInt bounds)
        {
            int minX = width, minY = height, maxX = -1, maxY = -1;
            for (var y = 0; y < height; y++)
            for (var x = 0; x < width; x++)
            {
                if (pixels[y * width + x].a <= alpha) continue;
                if (x < minX) minX = x;
                if (x > maxX) maxX = x;
                if (y < minY) minY = y;
                if (y > maxY) maxY = y;
            }
            bounds = new RectInt(minX, minY, maxX - minX + 1, maxY - minY + 1);
            return maxX >= 0;
        }

        static void WriteCrop(string path, Color32[] pixels, int width, RectInt crop)
        {
            var cropped = new Color32[crop.width * crop.height];
            for (var y = 0; y < crop.height; y++)
                System.Array.Copy(pixels, (crop.yMin + y) * width + crop.xMin, cropped, (crop.height - 1 - y) * crop.width, crop.width);
            var texture = new Texture2D(crop.width, crop.height, TextureFormat.RGBA32, false);
            try
            {
                texture.SetPixels32(cropped);
                File.WriteAllBytes(path, texture.EncodeToPNG());
            }
            finally
            {
                Object.DestroyImmediate(texture);
            }
        }

        /// <summary>Pixels top row first.</summary>
        static Color32[] Load(string path, out int width, out int height)
        {
            width = height = 0;
            var texture = new Texture2D(2, 2, TextureFormat.RGBA32, false);
            try
            {
                if (!texture.LoadImage(File.ReadAllBytes(path))) return null;
                width = texture.width;
                height = texture.height;
                var bottomUp = texture.GetPixels32();
                var topDown = new Color32[bottomUp.Length];
                for (var y = 0; y < height; y++)
                    System.Array.Copy(bottomUp, (height - 1 - y) * width, topDown, y * width, width);
                return topDown;
            }
            finally
            {
                Object.DestroyImmediate(texture);
            }
        }
    }
}
