using System.Collections.Generic;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Nodes;
using NUnit.Framework;

namespace FigCraftBridge.Tests
{
    /// <summary>
    ///     An instance resized from its main with scale-constraint children gets a render at its own size, and a fixed
    ///     width text breaks where FigCraft measured it breaks.
    /// </summary>
    public class FigCraftLayoutMatchTests
    {
        [Test]
        public void PlacedInstanceScaledWithScaleChildrenNeedsItsOwnRender()
        {
            var lookup = Lookup(Icon("10", NodeType.COMPONENT, 160, Scale));
            Assert.IsTrue(FigmaDataUtils.IsStretchedUnsliceable(Instance("20", "10", 240, Scale), lookup));
        }

        [Test]
        public void PlacedInstanceAtItsMainSizeKeepsTheMainRender()
        {
            var lookup = Lookup(Icon("10", NodeType.COMPONENT, 160, Scale));
            Assert.IsFalse(FigmaDataUtils.IsStretchedUnsliceable(Instance("20", "10", 160, Scale), lookup));
        }

        [Test]
        public void StretchedBoxWithPinnedChildrenStaysSliceable()
        {
            var lookup = Lookup(Icon("10", NodeType.COMPONENT, 160, Stretch));
            Assert.IsFalse(FigmaDataUtils.IsStretchedUnsliceable(Instance("20", "10", 240, Stretch), lookup), "a sliced render follows");
        }

        [Test]
        public void BareBoxWithCornerChildrenNeedsItsOwnRender()
        {
            var corner = new LayoutConstraint
            {
                horizontal = LayoutConstraint.HorizontalLayoutConstraint.RIGHT, vertical = LayoutConstraint.VerticalLayoutConstraint.TOP,
            };
            var lookup = Lookup(Icon("10", NodeType.COMPONENT, 160, corner));
            Assert.IsTrue(FigmaDataUtils.IsStretchedUnsliceable(Instance("20", "10", 240, corner), lookup));
            var plate = Instance("20", "10", 240, corner);
            plate.fills = new[] { new Paint { type = Paint.PaintType.SOLID, visible = true } };
            Assert.IsFalse(FigmaDataUtils.IsStretchedUnsliceable(plate, lookup), "a painted plate is sliced");
        }

        [Test]
        public void NestedInstanceScaledWithScaleChildrenNeedsItsOwnRender()
        {
            var lookup = Lookup(Icon("10", NodeType.INSTANCE, 160, Scale));
            Assert.IsTrue(FigmaDataUtils.IsStretchedUnsliceable(Instance("I30;10", "99", 240, Scale), lookup));
        }

        [Test]
        public void TextWiderThanItsBoxInFigCraftWraps()
        {
            Assert.IsTrue(FigmaNodeManager.WrapsInFixedWidth(null, Text("Hồn Vọng: 17% cơ hội nhân x4 Hồn Lực", 620, 666)));
        }

        [Test]
        public void TextThatFitsInFigCraftStaysOnOneLine()
        {
            Assert.IsFalse(FigmaNodeManager.WrapsInFixedWidth(null, Text("Vọng Hồn: 5% cơ hội", 620, 610)));
        }

        [Test]
        public void SingleWordNeverWraps()
        {
            Assert.IsFalse(FigmaNodeManager.WrapsInFixedWidth(null, Text("PLAY", 100, 140)));
        }

        private static readonly LayoutConstraint Scale = new LayoutConstraint
        {
            horizontal = LayoutConstraint.HorizontalLayoutConstraint.SCALE,
            vertical = LayoutConstraint.VerticalLayoutConstraint.SCALE,
        };

        private static readonly LayoutConstraint Stretch = new LayoutConstraint
        {
            horizontal = LayoutConstraint.HorizontalLayoutConstraint.LEFT_RIGHT,
            vertical = LayoutConstraint.VerticalLayoutConstraint.TOP_BOTTOM,
        };

        private static Dictionary<string, Node> Lookup(Node node) => new Dictionary<string, Node> { [node.id] = node };

        private static Node Icon(string id, NodeType type, float side, LayoutConstraint childConstraint) => new Node
        {
            id = id,
            type = type,
            size = new Vector { x = side, y = side },
            children = new[]
            {
                new Node { id = id + "-arc", type = NodeType.VECTOR, constraints = childConstraint, size = new Vector { x = side * 0.7f, y = side * 0.15f } },
            },
        };

        private static Node Instance(string id, string componentId, float side, LayoutConstraint childConstraint)
        {
            var node = Icon(id, NodeType.INSTANCE, side, childConstraint);
            node.componentId = componentId;
            return node;
        }

        private static Node Text(string characters, float boxWidth, float lineWidth) => new Node
        {
            id = "1:1",
            type = NodeType.TEXT,
            characters = characters,
            size = new Vector { x = boxWidth, y = 96 },
            style = new TypeStyle { fontSize = 40 },
            figcraftLineWidth = lineWidth,
        };
    }
}
