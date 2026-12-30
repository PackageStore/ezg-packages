using System.Collections.Generic;
using System.Linq;
using FigCraftBridge.Editor.FigmaApi;
using NUnit.Framework;

namespace FigCraftBridge.Tests
{
    /// <summary>An instance recoloured without an override entry (a variable mode) draws its own render.</summary>
    public class InstanceRenderTests
    {
        private static readonly HashSet<string> NoOverrides = new();

        [TestCase("I2;4;6", "I4;6")]
        [TestCase("I4;6", "6")]
        [TestCase("6", null)]
        [TestCase(null, null)]
        public void NearestComponentSideId(string id, string expected)
        {
            Assert.AreEqual(expected, FigmaDataUtils.NearestComponentSideId(id));
        }

        [Test]
        public void DirectlyPlacedInstanceIsComparedWithItsComponent()
        {
            var component = Icon("55", NodeType.COMPONENT, 0.2f);
            Assert.IsTrue(FigmaDataUtils.NeedsOwnRender(Icon("370", NodeType.INSTANCE, 0.9f), NoOverrides, Lookup(component)));
            Assert.IsFalse(FigmaDataUtils.NeedsOwnRender(Icon("366", NodeType.INSTANCE, 0.2f), NoOverrides, Lookup(component)));
        }

        [Test]
        public void PlacementOpacityIsNotPartOfTheRender()
        {
            var placed = Icon("366", NodeType.INSTANCE, 0.2f);
            placed.opacity = 0.5f;
            Assert.IsFalse(FigmaDataUtils.NeedsOwnRender(placed, NoOverrides, Lookup(Icon("55", NodeType.COMPONENT, 0.2f))));
        }

        [Test]
        public void InstanceSetBackToTheDefaultIsComparedWithTheNearestComponentToo()
        {
            var component = Icon("55", NodeType.COMPONENT, 0.2f);
            var inCard = Icon("59", NodeType.INSTANCE, 0.9f);
            var reset = Icon("I361;59", NodeType.INSTANCE, 0.2f);
            CollectionAssert.AreEqual(new[] { "59" },
                FigmaDataUtils.ComponentSideNodes(reset, Lookup(component, inCard)).Select(n => n.id));
            Assert.IsTrue(FigmaDataUtils.NeedsOwnRender(reset, NoOverrides, Lookup(component, inCard)));
        }

        private static Dictionary<string, Node> Lookup(params Node[] nodes) => nodes.ToDictionary(n => n.id);

        /// <summary>Two colours, so no single tint covers the recolour of its disc.</summary>
        private static Node Icon(string id, NodeType type, float red) => new Node
        {
            id = id, type = type, componentId = type == NodeType.INSTANCE ? "55" : null, visible = true, opacity = 1f,
            size = new Vector { x = 140, y = 140 }, children = new[] { Shape(red), Shape(0.5f) },
        };

        private static Node Shape(float red) => new Node
        {
            id = "1", type = NodeType.VECTOR, visible = true, opacity = 1f, size = new Vector { x = 50, y = 50 },
            fills = new[] { new Paint { type = Paint.PaintType.SOLID, visible = true, opacity = 1f, color = new Color { r = red, g = 0.3f, b = 0.1f, a = 1f } } },
        };
    }
}
