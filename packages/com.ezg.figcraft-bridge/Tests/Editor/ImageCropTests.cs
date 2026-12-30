using FigCraftBridge.Editor.Utils;
using NUnit.Framework;
using UnityEngine;

namespace FigCraftBridge.Tests
{
    /// <summary>A cropped image fill shows the part of the bitmap FigCraft shows, clear past the image edge.</summary>
    public class ImageCropTests
    {
        private static readonly Vector2Int Image = new(100, 200);

        [Test]
        public void CropInsideTheImageCountsRowsFromTheBottom()
        {
            Assert.IsTrue(Rect(0.5f, 0.25f, 0.1f, 0.2f, out var rect));
            Assert.AreEqual(new RectInt(10, 110, 50, 50), rect);
        }

        [Test]
        public void CropPastTheEdgeReachesOutsideTheImage()
        {
            Assert.IsTrue(Rect(1f, 1f, 0f, -0.1f, out var rect));
            Assert.AreEqual(new RectInt(0, 20, 100, 200), rect);
        }

        [Test]
        public void WholeImageAndUnusableCropsKeepTheBitmap()
        {
            Assert.IsFalse(Rect(1f, 1f, 0f, 0f, out _), "whole image");
            Assert.IsFalse(Rect(5f, 5f, -2f, -2f, out _), "more than four times the image");
            Assert.IsFalse(Rect(1f, 1f, 1.5f, 0f, out _), "no pixel of the image");
            Assert.IsFalse(ImageFillCover.TryGetStretchRect(new[,] { { 0f, 1f, 0f }, { -1f, 0f, 1f } }, Image, out _), "rotated");
        }

        [Test]
        public void PixelsPastTheEdgeAreClear()
        {
            var a = new Color32(1, 0, 0, 255);
            var b = new Color32(2, 0, 0, 255);
            var clear = new Color32(0, 0, 0, 0);
            var region = ImageFillCover.Region(new[] { a, b }, 2, new RectInt(-1, 0, 4, 2));
            CollectionAssert.AreEqual(new[] { clear, a, b, clear, clear, clear, clear, clear }, region);
        }

        private static bool Rect(float width, float height, float x, float top, out RectInt rect) =>
            ImageFillCover.TryGetStretchRect(new[,] { { width, 0f, x }, { 0f, height, top } }, Image, out rect);
    }
}
