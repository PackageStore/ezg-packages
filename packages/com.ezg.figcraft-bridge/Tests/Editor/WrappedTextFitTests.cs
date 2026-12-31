using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Nodes;
using NUnit.Framework;
using UnityEngine;

namespace FigCraftBridge.Tests
{
    /// <summary>The text of a text component covers its box and stays where FigCraft draws it.</summary>
    public class WrappedTextFitTests
    {
        private static readonly Vector2 Glyphs = new(100f, 52f);

        [Test]
        public void HuggingTextIsHeldToTheSideItsBoxAlignsItTo()
        {
            Assert.IsTrue(WrappedTextFit.TryGetFit(Text(0f, 5f), Box(Node.PrimaryAxisAlignItems.MIN), out var start));
            Assert.AreEqual(WrappedTextFit.Side.Start, start.Horizontal);
            Assert.IsTrue(WrappedTextFit.TryGetFit(Text(160f, 5f), Box(Node.PrimaryAxisAlignItems.CENTER), out var centre));
            Assert.AreEqual(WrappedTextFit.Side.Center, centre.Horizontal);
            Assert.IsTrue(WrappedTextFit.TryGetFit(Text(320f, 5f), Box(Node.PrimaryAxisAlignItems.MAX), out var end));
            Assert.AreEqual(WrappedTextFit.Side.End, end.Horizontal);
            foreach (var fit in new[] { start, centre, end }) Assert.AreEqual(Vector2.zero, fit.X, "the whole box to grow in");
        }

        [Test]
        public void PaddingOnOneSideStaysAnInset()
        {
            Assert.IsTrue(WrappedTextFit.TryGetFit(Text(0f, 5f), Box(Node.PrimaryAxisAlignItems.MIN), out var fit));
            Assert.AreEqual(new Vector2(2f, 0f), fit.Y, "5 above and 3 below the glyphs");
            Assert.AreEqual(WrappedTextFit.Side.Center, fit.Vertical);
        }

        [Test]
        public void BoxThatHugsItsGlyphsKeepsTheTextsOwnAlignment()
        {
            var box = Box(Node.PrimaryAxisAlignItems.MIN);
            box.size = new Vector { x = Glyphs.x, y = 54f };
            Assert.IsTrue(WrappedTextFit.TryGetFit(Text(0f, 2f), box, out var fit));
            Assert.IsNull(fit.Horizontal);
        }

        [Test]
        public void TextOfFixedSizeKeepsItsMargins()
        {
            Assert.IsTrue(WrappedTextFit.TryGetFit(Text(20f, 6f, TypeStyle.TextAutoResize.NONE), Box(Node.PrimaryAxisAlignItems.MIN), out var fit));
            Assert.AreEqual(new Vector2(20f, 300f), fit.X);
            Assert.AreEqual(new Vector2(6f, 2f), fit.Y);
            Assert.IsNull(fit.Horizontal);
            Assert.IsNull(fit.Vertical);
        }

        [Test]
        public void OnlyTheOneTextOfAnAutoLayoutComponentIsStretched()
        {
            var text = Text(0f, 5f);
            var pair = Box(Node.PrimaryAxisAlignItems.MIN);
            pair.children = new[] { text, new Node { type = NodeType.RECTANGLE } };
            Assert.IsFalse(WrappedTextFit.TryGetFit(text, pair, out _), "a second layer");
            var free = Box(Node.PrimaryAxisAlignItems.MIN);
            free.layoutMode = Node.LayoutMode.NONE;
            Assert.IsFalse(WrappedTextFit.TryGetFit(text, free, out _), "no auto layout");
            var frame = Box(Node.PrimaryAxisAlignItems.MIN);
            frame.type = NodeType.FRAME;
            Assert.IsFalse(WrappedTextFit.TryGetFit(text, frame, out _), "a plain frame");
        }

        private static Node Text(float x, float y, TypeStyle.TextAutoResize resize = TypeStyle.TextAutoResize.WIDTH_AND_HEIGHT) => new Node
        {
            id = "1:2", type = NodeType.TEXT, size = new Vector { x = Glyphs.x, y = Glyphs.y },
            relativeTransform = new[,] { { 1f, 0f, x }, { 0f, 1f, y } },
            style = new TypeStyle { textAutoResize = resize }
        };

        private static Node Box(Node.PrimaryAxisAlignItems align) => new Node
        {
            id = "1:1", type = NodeType.INSTANCE, size = new Vector { x = 420f, y = 60f },
            layoutMode = Node.LayoutMode.HORIZONTAL, primaryAxisAlignItems = align,
            counterAxisAlignItems = Node.CounterAxisAlignItems.CENTER, children = new[] { new Node { type = NodeType.TEXT } }
        };
    }
}
