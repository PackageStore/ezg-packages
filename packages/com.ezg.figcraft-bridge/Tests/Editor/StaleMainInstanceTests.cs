using System.Linq;
using FigCraftBridge.Editor.Source;
using Newtonsoft.Json.Linq;
using NUnit.Framework;

namespace FigCraftBridge.Tests
{
    /// <summary>An instance whose layers differ from this file's (older) copy of its main is built from its own layers.</summary>
    public class StaleMainInstanceTests
    {
        [Test]
        public void InstanceWithOtherLayersThanItsMainBecomesAFrame()
        {
            var result = FigCraftToRest.Convert(Document(), "Doc");

            var screen = Find(result.File, "Screen");
            var close = Find(screen, "Close");
            Assert.AreEqual("FRAME", close.Value<string>("type"));
            Assert.IsNull(close["componentId"]);
            CollectionAssert.AreEqual(new[] { "Hit", "Shadow", "Face", "Cross" },
                close["children"].Select(c => c.Value<string>("name")).ToArray());
            Assert.AreEqual(3, result.StaleInstances.Count, "Close on the screen, in the Popup main and in the placed Popup");
        }

        [Test]
        public void StaleInstanceInsideAnInstancePairsWithTheMainSideFrame()
        {
            var result = FigCraftToRest.Convert(Document(), "Doc");

            var popup = Find(Find(result.File, "Screen"), "Popup-Inst");
            Assert.AreEqual("INSTANCE", popup.Value<string>("type"));
            var close = Find(popup, "Close");
            Assert.AreEqual("FRAME", close.Value<string>("type"));
            Assert.AreEqual("I40;31", close.Value<string>("id"));
            CollectionAssert.AreEqual(new[] { "I40;32", "I40;33", "I40;34", "I40;35" },
                close["children"].Select(c => c.Value<string>("id")).ToArray());
        }

        [Test]
        public void InstanceMatchingItsMainStaysAnInstance()
        {
            var result = FigCraftToRest.Convert(Document(), "Doc");

            var fresh = Find(Find(result.File, "Screen"), "Fresh");
            Assert.AreEqual("INSTANCE", fresh.Value<string>("type"));
            Assert.AreEqual("10", fresh.Value<string>("componentId"));
        }

        // Main 10 (old copy): Hit, Face (instance), Cross. Instances made from the newer main: Hit, Shadow, Face (vector), Cross.
        private static JObject Document() => JObject.FromObject(new
        {
            name = "Doc",
            pages = new object[]
            {
                new
                {
                    id = 1, name = "Components", children = new object[]
                    {
                        Layer(10, "COMPONENT", "Btn-Close", Layer(11, "RECTANGLE", "Hit"), Layer(12, "FRAME", "Face"),
                            Layer(13, "VECTOR", "Cross")),
                        Layer(30, "COMPONENT", "Popup", StaleClose(31)),
                    },
                },
                new
                {
                    id = 2, name = "Screens", children = new object[]
                    {
                        Layer(20, "FRAME", "Screen", StaleClose(21),
                            Instance(26, "Fresh", 10, Layer(27, "RECTANGLE", "Hit"), Layer(28, "FRAME", "Face"), Layer(29, "VECTOR", "Cross")),
                            Instance(40, "Popup-Inst", 30, StaleClose(41))),
                    },
                },
            },
        });

        private static object StaleClose(int id) => Instance(id, "Close", 10, Layer(id + 1, "RECTANGLE", "Hit"),
            Layer(id + 2, "VECTOR", "Shadow"), Layer(id + 3, "VECTOR", "Face"), Layer(id + 4, "VECTOR", "Cross"));

        private static JObject Layer(int id, string type, string name, params object[] children) => JObject.FromObject(new
        {
            id, type, name, width = 100, height = 100, x = 0, y = 0, children,
        });

        private static JObject Instance(int id, string name, int main, params object[] children)
        {
            var layer = Layer(id, "INSTANCE", name, children);
            layer["mainComponent"] = main;
            return layer;
        }

        private static JObject Find(JToken root, string name)
        {
            foreach (var node in root.SelectTokens("$..children[*]").OfType<JObject>())
                if (node.Value<string>("name") == name) return node;
            Assert.Fail($"no node {name}");
            return null;
        }
    }
}
