using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Utils;
using NUnit.Framework;
using UnityEngine;

namespace FigCraftBridge.Tests
{
    /// <summary>The picture of an icon component framed to its icon box.</summary>
    public class IconFrameTests
    {
        private static readonly Vector2Int Image = new(100, 100);
        private static readonly Vector2 Box = new(96f, 96f);

        [Test]
        public void FittedPictureKeepsItsPlaceInTheBox()
        {
            // 60 px of the box hold the 100 px picture: 14 above it, 22 below
            var (shown, box) = IconFrame.Measure(Image, new Rect(4f, 14f, 88f, 60f), Box, false);
            Assert.AreEqual(new RectInt(0, 0, 100, 100), shown);
            Assert.AreEqual(new RectInt(-30, -36, 160, 159), box, "23 px above, 36 below, rows from the bottom");
        }

        [Test]
        public void MarginsAreRoundedTogether()
        {
            // Each on its own: 22 px left and above 17, box 115 x 115, the right edge 0.47 off; together 0.30 at most
            var (_, box) = IconFrame.Measure(new Vector2Int(72, 72), new Rect(4f, 14f, 88f, 60f), Box, false);
            Assert.AreEqual(new RectInt(-21, -26, 114, 115), box);
        }

        [Test]
        public void FillingPictureIsCroppedToItsLayerFirst()
        {
            var (shown, box) = IconFrame.Measure(Image, new Rect(8f, 20f, 80f, 50f), Box, true);
            Assert.AreEqual(new RectInt(0, 19, 100, 62), shown);
            Assert.AreEqual(new RectInt(-10, -33, 120, 120), box);
        }

        [Test]
        public void PictureThatCoversItsBoxNeedsNoMargin()
        {
            var (shown, box) = IconFrame.Measure(Image, new Rect(0f, 0f, 96f, 96f), Box, false);
            Assert.AreEqual(shown, box);
        }

        [Test]
        public void OnlyTheNamedPictureLayerOfAnIconComponentIsFramed()
        {
            Assert.IsTrue(IconFrame.IsIconShape(Shape("Shape"), Component(1), "Shape"));
            Assert.IsFalse(IconFrame.IsIconShape(Shape("Shape"), Component(1), ""), "the setting is off");
            Assert.IsFalse(IconFrame.IsIconShape(Shape("Art"), Component(1), "Shape"), "another name");
            Assert.IsFalse(IconFrame.IsIconShape(Shape("Shape"), Component(2), "Shape"), "a second layer");
            var pinned = Shape("Shape");
            pinned.constraints.horizontal = LayoutConstraint.HorizontalLayoutConstraint.LEFT;
            Assert.IsFalse(IconFrame.IsIconShape(pinned, Component(1), "Shape"), "does not scale with the box");
        }

        private static Node Component(int layers) => new Node
        {
            type = NodeType.COMPONENT, size = new Vector { x = Box.x, y = Box.y }, children = new Node[layers]
        };

        private static Node Shape(string name) => new Node
        {
            name = name, type = NodeType.RECTANGLE, size = new Vector { x = 88f, y = 60f },
            relativeTransform = new[,] { { 1f, 0f, 4f }, { 0f, 1f, 14f } },
            fills = new[] { new Paint { type = Paint.PaintType.IMAGE, visible = true, imageRef = "a", scaleMode = Paint.ScaleMode.FIT } },
            constraints = new LayoutConstraint
            {
                horizontal = LayoutConstraint.HorizontalLayoutConstraint.SCALE,
                vertical = LayoutConstraint.VerticalLayoutConstraint.SCALE
            }
        };
    }
}
