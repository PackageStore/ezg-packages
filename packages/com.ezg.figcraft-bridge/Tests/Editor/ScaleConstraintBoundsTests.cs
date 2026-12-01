using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Nodes;
using NUnit.Framework;
using UnityEngine;

namespace FigCraftBridge.Tests
{
    /// <summary>A server render with a SCALE constraint spans its render bounds, not its layout box.</summary>
    public class ScaleConstraintBoundsTests
    {
        private GameObject _root;

        [TearDown]
        public void TearDown()
        {
            if (_root != null) Object.DestroyImmediate(_root);
        }

        [Test]
        public void ZeroHighLineKeepsItsStroke()
        {
            var rt = Place(Line(40f, 0f, 5f));
            Assert.AreEqual(5f, rt.rect.height, 0.01f, "a 5 px stroke on a line 0 high");
            Assert.AreEqual(45f, rt.rect.width, 0.01f, "the round caps past both ends");
        }

        [Test]
        public void ZeroHighLineScalesWithItsParent()
        {
            var rt = Place(Line(40f, 0f, 5f));
            ((RectTransform)rt.parent).sizeDelta = new Vector2(320f, 560f);
            Assert.AreEqual(10f, rt.rect.height, 0.01f);
        }

        [Test]
        public void LayerWithoutStrokeKeepsItsLayoutBox()
        {
            var rt = Place(Line(40f, 20f, 0f));
            Assert.AreEqual(20f, rt.rect.height, 0.01f);
            Assert.AreEqual(40f, rt.rect.width, 0.01f);
        }

        private RectTransform Place(Node node)
        {
            _root = new GameObject("Phone", typeof(RectTransform));
            var parentRt = (RectTransform)_root.transform;
            parentRt.sizeDelta = new Vector2(160f, 280f);
            var parent = new Node
            {
                id = "1:1", type = NodeType.FRAME, size = new Vector { x = 160f, y = 280f },
                absoluteBoundingBox = new Rectangle { x = 0f, y = 0f, width = 160f, height = 280f }
            };
            var child = new GameObject("Speaker", typeof(RectTransform));
            child.transform.SetParent(parentRt, false);
            var rt = (RectTransform)child.transform;
            NodeTransformManager.ApplyAbsoluteBoundsFigmaTransform(rt, node, parent, false);
            return rt;
        }

        private static Node Line(float width, float height, float stroke) => new Node
        {
            id = "1:2", type = NodeType.VECTOR, size = new Vector { x = width, y = height },
            absoluteBoundingBox = new Rectangle { x = 60f, y = 30f, width = width, height = height },
            strokes = stroke > 0f ? new[] { new Paint { type = Paint.PaintType.SOLID, visible = true } } : new Paint[0],
            strokeWeight = stroke,
            strokeAlign = Node.StrokeAlign.CENTER,
            constraints = new LayoutConstraint
            {
                horizontal = LayoutConstraint.HorizontalLayoutConstraint.SCALE,
                vertical = LayoutConstraint.VerticalLayoutConstraint.SCALE
            }
        };
    }
}
