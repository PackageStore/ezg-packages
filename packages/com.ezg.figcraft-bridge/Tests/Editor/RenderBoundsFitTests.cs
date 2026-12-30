using System.IO;
using FigCraftBridge.Editor.Source;
using NUnit.Framework;
using UnityEngine;

namespace FigCraftBridge.Tests
{
    /// <summary>A render is placed on its layout box by its pixels, when it is larger than the box and when it is smaller.</summary>
    public class RenderBoundsFitTests
    {
        const int Box = 96;
        string _folder;

        [SetUp]
        public void SetUp()
        {
            _folder = Path.Combine(Path.GetTempPath(), "FcbRenderBoundsFit" + System.Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(_folder);
        }

        [TearDown]
        public void TearDown() => Directory.Delete(_folder, true);

        [Test]
        public void ArcSmallerThanItsBoxKeepsItsPlace()
        {
            // The top right quarter of a disc: the render is cut to the slice
            Check(Slice, new RectInt(48, 0, 48, 48), 1, new[] { -48f, 0f, 0f, -48f }, 48, 48);
        }

        [Test]
        public void ScaleTurnsPixelsIntoDesignUnits()
        {
            Check(Slice, new RectInt(48, 0, 48, 48), 2, new[] { -24f, 0f, 0f, -24f }, 48, 48);
        }

        [Test]
        public void WiderThanTheBoxButShorter()
        {
            Check(Bar, new RectInt(-10, 40, 116, 16), 1, new[] { 10f, -40f, 10f, -40f }, 116, 16);
        }

        [Test]
        public void LargerRenderIsTrimmedToItsInk()
        {
            Check(Glow, new RectInt(-20, -20, 136, 136), 1, new[] { 6f, 6f, 6f, 6f }, 108, 108);
        }

        [Test]
        public void ThinLineOnAnotherPartOfAPixelIsPlacedWithinOne()
        {
            var full = Write("full.png", new RectInt(-6, -6, 108, 108), (x, y) => Ring(x + 0.4f, y));
            var box = Write("box.png", new RectInt(0, 0, Box, Box), (x, y) => Ring(x, y));
            Assert.IsTrue(RenderBoundsFit.Fit(full, box, 1, out var outsets));
            foreach (var outset in outsets) Assert.AreEqual(2f, outset, 1f);
        }

        [Test]
        public void AnotherPictureIsNotPlaced()
        {
            var full = Write("full.png", new RectInt(48, 0, 48, 48), (x, y) => new Color32(0, 0, 255, 255));
            var box = Write("box.png", new RectInt(0, 0, Box, Box), Slice);
            Assert.IsFalse(RenderBoundsFit.Fit(full, box, 1, out var outsets));
            Assert.IsNull(outsets);
        }

        void Check(System.Func<int, int, Color32> art, RectInt render, int scale, float[] expected, int width, int height)
        {
            var full = Write("full.png", render, art);
            var box = Write("box.png", new RectInt(0, 0, Box, Box), art);
            Assert.IsTrue(RenderBoundsFit.Fit(full, box, scale, out var outsets));
            Assert.AreEqual(expected, outsets);
            var texture = new Texture2D(2, 2);
            texture.LoadImage(File.ReadAllBytes(full));
            var size = new Vector2Int(texture.width, texture.height);
            Object.DestroyImmediate(texture);
            Assert.AreEqual(new Vector2Int(width, height), size);
        }

        static Color32 Slice(int x, int y)
        {
            float dx = x + 0.5f - 48, dy = 48 - (y + 0.5f);
            return dx > 0 && dy > 0 && dx * dx + dy * dy < 48 * 48 ? new Color32(240, 160, 40, 255) : default;
        }

        /// <summary>A soft ring 6 wide whose outer edge lies 2 px past the box.</summary>
        static Color32 Ring(float x, float y)
        {
            float dx = x + 0.5f - 48, dy = y + 0.5f - 48;
            var edge = 3f - Mathf.Abs(Mathf.Sqrt(dx * dx + dy * dy) - 47f);
            return new Color32(90, 60, 200, (byte)(255 * Mathf.Clamp01(edge + 0.5f)));
        }

        static Color32 Bar(int x, int y) => y >= 40 && y < 56 ? new Color32((byte)(100 + x), 80, 40, 255) : default;

        static Color32 Glow(int x, int y) =>
            x < -6 || y < -6 || x >= 102 || y >= 102 ? default
            : x < 0 || y < 0 || x >= Box || y >= Box ? new Color32(255, 255, 255, 60)
            : new Color32((byte)(x * 2), (byte)(y * 2), 90, 255);

        /// <summary>The art inside a rect of its layout box, y down.</summary>
        string Write(string name, RectInt rect, System.Func<int, int, Color32> art)
        {
            var texture = new Texture2D(rect.width, rect.height, TextureFormat.RGBA32, false);
            for (var y = 0; y < rect.height; y++)
            for (var x = 0; x < rect.width; x++)
                texture.SetPixel(x, rect.height - 1 - y, art(rect.xMin + x, rect.yMin + y));
            var path = Path.Combine(_folder, name);
            File.WriteAllBytes(path, texture.EncodeToPNG());
            Object.DestroyImmediate(texture);
            return path;
        }
    }
}
