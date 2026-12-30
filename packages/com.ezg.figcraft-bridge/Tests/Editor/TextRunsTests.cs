using System.Linq;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Nodes;
using FigCraftBridge.Editor.Source;
using Newtonsoft.Json.Linq;
using NUnit.Framework;

namespace FigCraftBridge.Tests
{
    /// <summary>A style run of a FigCraft text becomes rich text around the first character's style.</summary>
    public class TextRunsTests
    {
        private const string Green = "#5AC83C";

        [Test]
        public void RunAfterAnEmojiCoversItsOwnCharacters()
        {
            // FigCraft counts the emoji as one character, a C# string as two
            var node = Convert("\U0001F600 +11", Run(2, 5, $"\"fontSize\": 24, \"fills\": [\"{Green}\"]"));
            CollectionAssert.AreEqual(new[] { 0, 0, 0, 1, 1, 1 }, node["characterStyleOverrides"].Select(t => (int)t));
            Assert.AreEqual("\U0001F600 <size=50%><color=#5AC83CFF>+11</color></size>", Read(node).RichText);
        }

        [Test]
        public void FirstRunGivesTheBaseStyle()
        {
            var runs = Read(Convert("638 +11", Run(0, 3, "\"fontSize\": 96")));
            Assert.AreEqual(96f, runs.BaseStyle.fontSize);
            Assert.AreEqual("638<size=50%> +11</size>", runs.RichText);
        }

        [Test]
        public void RunDrawnLikeTheLayerChangesNothing()
        {
            var node = Convert("Same style", Run(5, 10, "\"fontSize\": 48"));
            Assert.IsNull(node["characterStyleOverrides"]);
            Assert.IsNull(Read(node));
        }

        [Test]
        public void TagsAreTakenOffAgain()
        {
            Assert.AreEqual("A < B", TextRuns.WithoutTags("A <noparse><</noparse> <b>B</b>"));
        }

        private static JObject Run(int start, int end, string style)
        {
            var run = JObject.Parse("{" + style + "}");
            run["start"] = start;
            run["end"] = end;
            run["fontFamily"] = "";
            return run;
        }

        private static JObject Convert(string characters, JObject run)
        {
            var text = JObject.Parse(@"{""id"": 11, ""type"": ""TEXT"", ""name"": ""Value"", ""x"": 0, ""y"": 0, ""width"": 100, ""height"": 40,
                ""fontFamily"": ""Baloo 2"", ""fontStyle"": ""Bold"", ""fontSize"": 48, ""fills"": [""#FFFFFF""]}");
            text["characters"] = characters;
            text["figcraftRuns"] = new JArray(run);
            var page = new JObject { ["id"] = 1, ["name"] = "Page", ["children"] = new JArray(text) };
            var file = FigCraftToRest.Convert(new JObject { ["pages"] = new JArray(page) }, "Doc").File;
            return (JObject)file.SelectToken("document.children[0].children[0]");
        }

        private static TextRuns Read(JObject rest)
        {
            var node = rest.ToObject<Node>();
            return TextRuns.Read(node, node.fills[0]);
        }
    }
}
