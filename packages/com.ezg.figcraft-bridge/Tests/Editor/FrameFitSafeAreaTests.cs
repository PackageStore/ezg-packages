using System.Reflection;
using FigCraftBridge.Runtime.UI;
using NUnit.Framework;
using UnityEngine;

namespace FigCraftBridge.Tests
{
    /// <summary>FrameFit on a layer whose safe area component owns the anchors keeps the layer inside the safe area.</summary>
    public class FrameFitSafeAreaTests
    {
        private const float Design = 2400f;
        private static readonly Vector2 SafeMin = new Vector2(0f, 34f / 2532f);
        private static readonly Vector2 SafeMax = new Vector2(1f, 2485f / 2532f);

        private GameObject _root;

        [TearDown]
        public void TearDown()
        {
            if (_root != null) Object.DestroyImmediate(_root);
        }

        [Test]
        public void SafeAreaKeepsItsAnchors()
        {
            var (page, fit) = Page(1080f, 2337f, true);
            Run(fit, "OnEnable");
            Assert.AreEqual(SafeMin, page.anchorMin, "FrameFit wrote over the safe area anchors");
            Assert.AreEqual(SafeMax, page.anchorMax);
        }

        [Test]
        public void ShrunkPageFillsTheSafeBox()
        {
            var (page, fit) = Page(1080f, 2337f, true);
            Run(fit, "OnEnable");
            var box = Box(page);
            var drawn = Drawn(page);
            Assert.AreEqual(box.yMax, drawn.yMax, 0.01f, "page top below or above the safe area top");
            Assert.AreEqual(box.yMin, drawn.yMin, 0.01f, "page bottom off the safe area bottom");
            Assert.AreEqual(box.center.x, drawn.center.x, 0.01f);
            Assert.AreEqual(Design, page.rect.height, 0.01f, "page keeps the design height");
        }

        [Test]
        public void TallSafeBoxStretchesWithNoScale()
        {
            var (page, fit) = Page(1080f, 2700f, true);
            Run(fit, "OnEnable");
            Assert.AreEqual(Vector3.one, page.localScale);
            Assert.AreEqual(Box(page).height, page.rect.height, 0.01f);
            Assert.AreEqual(SafeMin, page.anchorMin);
        }

        [Test]
        public void SafeAreaChangeRefits()
        {
            var (page, fit) = Page(1080f, 2337f, true);
            Run(fit, "OnEnable");
            page.GetComponent<SafeArea>().Apply(Vector2.zero, Vector2.one);
            Run(fit, "LateUpdate");
            Assert.AreEqual(Box(page).yMax, Drawn(page).yMax, 0.01f);
            Assert.AreEqual(2337f / Design, page.localScale.y, 1e-4f);
        }

        [Test]
        public void WithoutSafeAreaCentresInTheParent()
        {
            var (page, fit) = Page(1080f, 2337f, false);
            Run(fit, "OnEnable");
            Assert.AreEqual(new Vector2(0.5f, 0.5f), page.anchorMin);
            Assert.AreEqual(2337f, Drawn(page).height, 0.01f);
        }

        private (RectTransform page, FrameFit fit) Page(float width, float height, bool safeArea)
        {
            _root = new GameObject("Canvas", typeof(RectTransform));
            var root = (RectTransform)_root.transform;
            root.sizeDelta = new Vector2(width, height);
            var go = new GameObject("Safe", typeof(RectTransform));
            go.transform.SetParent(root, false);
            var page = (RectTransform)go.transform;
            page.anchorMin = Vector2.zero;
            page.anchorMax = Vector2.one;
            page.offsetMin = page.offsetMax = Vector2.zero;
            if (safeArea) go.AddComponent<SafeArea>().Apply(SafeMin, SafeMax);
            var fit = go.AddComponent<FrameFit>();
            fit.designHeight = Design;
            return (page, fit);
        }

        private static void Run(FrameFit fit, string method) =>
            typeof(FrameFit).GetMethod(method, BindingFlags.Instance | BindingFlags.NonPublic).Invoke(fit, null);

        /// <summary>The box the anchors span, in the parent's space.</summary>
        private static Rect Box(RectTransform page)
        {
            var p = ((RectTransform)page.parent).rect;
            return Rect.MinMaxRect(p.xMin + p.width * page.anchorMin.x, p.yMin + p.height * page.anchorMin.y,
                p.xMin + p.width * page.anchorMax.x, p.yMin + p.height * page.anchorMax.y);
        }

        /// <summary>The page as drawn (scaled), in the parent's space.</summary>
        private static Rect Drawn(RectTransform page)
        {
            var corners = new Vector3[4];
            page.GetLocalCorners(corners);
            var parent = page.parent;
            var a = parent.InverseTransformPoint(page.TransformPoint(corners[0]));
            var b = parent.InverseTransformPoint(page.TransformPoint(corners[2]));
            return Rect.MinMaxRect(a.x, a.y, b.x, b.y);
        }
    }
}
