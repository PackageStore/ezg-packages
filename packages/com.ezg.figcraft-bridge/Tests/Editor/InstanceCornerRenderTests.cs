using FigCraftBridge.Editor.FigmaApi;
using NUnit.Framework;

namespace FigCraftBridge.Tests
{
    /// <summary>An instance layer resized from a fully round master draws its own corners, not the master's disc.</summary>
    public class InstanceCornerRenderTests
    {
        [Test]
        public void DiscMasterResizedWithTheSameRadiusDrawsDifferently()
        {
            Assert.IsTrue(FigmaDataUtils.CornersRenderDifferently(Rect(240, 240, 64), Rect(128, 128, 64)));
        }

        [Test]
        public void DiscMasterResizedWithAHalfSideRadiusDrawsDifferently()
        {
            Assert.IsTrue(FigmaDataUtils.CornersRenderDifferently(Rect(240, 240, 120), Rect(128, 128, 64)));
        }

        [Test]
        public void RoundedMasterResizedWithTheSameRadiusDrawsAlike()
        {
            Assert.IsFalse(FigmaDataUtils.CornersRenderDifferently(Rect(300, 120, 16), Rect(200, 100, 16)), "a sliced render follows");
        }

        [Test]
        public void PillStretchedAlongItsLongSideDrawsAlike()
        {
            Assert.IsFalse(FigmaDataUtils.CornersRenderDifferently(Rect(400, 56, 28), Rect(200, 56, 28)));
        }

        [Test]
        public void PillMadeTallerDrawsDifferently()
        {
            Assert.IsTrue(FigmaDataUtils.CornersRenderDifferently(Rect(200, 80, 28), Rect(200, 56, 28)));
        }

        [Test]
        public void OverriddenRadiusDrawsDifferently()
        {
            Assert.IsTrue(FigmaDataUtils.CornersRenderDifferently(Rect(128, 128, 32), Rect(128, 128, 64)));
        }

        private static Node Rect(float width, float height, float radius) => new Node
        {
            id = "1:1", type = NodeType.RECTANGLE, cornerRadius = radius, size = new Vector { x = width, y = height }
        };
    }
}
