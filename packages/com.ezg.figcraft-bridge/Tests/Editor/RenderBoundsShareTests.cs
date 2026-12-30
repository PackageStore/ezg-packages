using System.Collections.Generic;
using System.Linq;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Source;
using Newtonsoft.Json.Linq;
using NUnit.Framework;

namespace FigCraftBridge.Tests
{
    /// <summary>A layer of an instance takes the render bounds of the component's layer whose render it draws.</summary>
    public class RenderBoundsShareTests
    {
        static readonly float[] Slice = { -48f, 0f, 0f, -48f };

        [Test]
        public void InstanceLayerTakesItsComponentsBounds()
        {
            var layer = Arc("I20;10", 96, 0.25f);
            Assert.AreEqual(1, Fill(layer, 0f, out var rest));
            Assert.AreEqual(548f, layer.absoluteRenderBounds.x);
            Assert.AreEqual(500f, layer.absoluteRenderBounds.y);
            Assert.AreEqual(48f, layer.absoluteRenderBounds.width);
            Assert.AreEqual(48f, layer.absoluteRenderBounds.height);
            Assert.AreEqual(48f, rest["I20;10"]["absoluteRenderBounds"].Value<float>("width"));
        }

        [Test]
        public void LayerOfAnotherSizeKeepsItsOwnBox()
        {
            var layer = Arc("I20;10", 192, 0.25f);
            Assert.AreEqual(0, Fill(layer, 0f, out _));
            Assert.IsNull(layer.absoluteRenderBounds);
        }

        [Test]
        public void LayerThatDrawsAnotherArcKeepsItsOwnBox()
        {
            Assert.AreEqual(0, Fill(Arc("I20;10", 96, 0.75f), 0f, out _));
        }

        [Test]
        public void LayerOfATurnedInstanceKeepsItsOwnBox()
        {
            Assert.AreEqual(0, Fill(Arc("I20;10", 96, 0.25f), 180f, out _));
        }

        static int Fill(Node layer, float turn, out Dictionary<string, JObject> rest)
        {
            var master = Arc("10", 96, 0.25f);
            var instance = new Node { id = "20", type = NodeType.INSTANCE, relativeTransform = Turn(turn), children = new[] { layer } };
            var root = new Node { id = "0", type = NodeType.DOCUMENT, children = new[] { master, instance } };
            var nodes = new[] { root, master, instance, layer }.ToDictionary(n => n.id);
            rest = new Dictionary<string, JObject> { ["I20;10"] = Rest(layer) };
            return RenderBoundsShare.Fill(root, nodes, rest, new Dictionary<string, float[]> { ["10"] = Slice });
        }

        static JObject Rest(Node node)
        {
            var box = node.absoluteBoundingBox;
            return new JObject
            {
                ["absoluteBoundingBox"] = new JObject { ["x"] = box.x, ["y"] = box.y, ["width"] = box.width, ["height"] = box.height },
            };
        }

        static Node Arc(string id, float size, float end) => new Node
        {
            id = id, type = NodeType.ELLIPSE, visible = true, opacity = 1f, size = new Vector { x = size, y = size },
            relativeTransform = Turn(0f), arcData = new ArcData { endingAngle = end },
            absoluteBoundingBox = new Rectangle { x = 500, y = 500, width = size, height = size },
        };

        static float[,] Turn(float degrees)
        {
            var radians = degrees * UnityEngine.Mathf.Deg2Rad;
            float c = UnityEngine.Mathf.Cos(radians), s = UnityEngine.Mathf.Sin(radians);
            return new[,] { { c, s, 0f }, { -s, c, 0f } };
        }
    }
}
