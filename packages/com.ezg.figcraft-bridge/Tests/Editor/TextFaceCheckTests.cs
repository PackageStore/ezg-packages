using System.Linq;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Fonts;
using FigCraftBridge.Editor.Source;
using Newtonsoft.Json.Linq;
using NUnit.Framework;

namespace FigCraftBridge.Tests
{
    /// <summary>0.1.35: characters TMP draws with a fallback of another family than FigCraft's (a title font's digits).</summary>
    public class TextFaceCheckTests
    {
        // the game's title font has no digits: TMP draws them with its body-font fallback
        static string Drawing(uint c) => c >= '0' && c <= '9' ? "EB Garamond" : "Cinzel";

        static uint[] Points(string s) => s.Select(ch => (uint)ch).ToArray();

        [Test]
        public void DigitsWithoutRunAreFlagged()
        {
            var hits = TextFaceCheck.Mismatches(Points("SAO 12"), "Cinzel Viet", null, Drawing);
            CollectionAssert.AreEqual(new[] { 4, 5 }, hits);
        }

        [Test]
        public void RunOfTheFallbackFamilyPasses()
        {
            var runs = new[] { new FigCraftTextRun { start = 4, end = 6, fontFamily = "EB Garamond" } };
            Assert.IsEmpty(TextFaceCheck.Mismatches(Points("SAO 12"), "Cinzel Viet", runs, Drawing));
        }

        [Test]
        public void RunUnityCannotDrawIsFlagged()
        {
            // FigCraft draws "SAO" in EB Garamond; the import puts one font on the text, so Unity draws it in Cinzel
            var runs = new[] { new FigCraftTextRun { start = 0, end = 3, fontFamily = "EB Garamond" } };
            CollectionAssert.AreEqual(new[] { 0, 1, 2 }, TextFaceCheck.Mismatches(Points("SAO"), "Cinzel Viet", runs, Drawing));
        }

        [Test]
        public void ExtendedFamilyAndMissingGlyphAreNotFlagged()
        {
            Assert.IsTrue(TextFaceCheck.SameFamily("Cinzel Viet", "Cinzel"));
            Assert.IsTrue(TextFaceCheck.SameFamily("EB-Garamond", "eb garamond"));
            Assert.IsFalse(TextFaceCheck.SameFamily("Cinzel Viet", "EB Garamond"));
            Assert.IsEmpty(TextFaceCheck.Mismatches(Points("A☃"), "Cinzel", null, c => c == 'A' ? "Cinzel" : null));
        }

        [Test]
        public void ArchiveRunsReachTheTextLayer()
        {
            var archive = JObject.Parse(@"{""nodes"": {
                ""10"": {""type"": ""text"", ""characters"": ""SAO 1"",
                         ""runs"": [{""start"": 4, ""end"": 5, ""style"": {""font_family"": ""EB Garamond""}}]},
                ""11"": {""type"": ""text"", ""characters"": ""SAO 1"", ""source"": 10},
                ""12"": {""type"": ""text"", ""characters"": ""SAO 2"", ""source"": 10},
                ""13"": {""type"": ""text"", ""characters"": ""+6""}}}");
            var runs = FigCraftToRest.ReadTextRuns(archive);
            Assert.AreEqual(4, runs[10][0].Value<int>("start"));
            Assert.AreEqual("EB Garamond", runs[11][0].Value<string>("fontFamily"), "instance text with the master's characters takes its runs");
            Assert.IsFalse(runs.ContainsKey(12), "other characters: the master's runs do not fit");
            Assert.IsFalse(runs.ContainsKey(13));

            var doc = JObject.Parse(@"{""pages"": [{""children"": [{""id"": 11, ""type"": ""TEXT""}, {""id"": 13, ""type"": ""TEXT""}]}]}");
            Assert.AreEqual(1, FigCraftToRest.FillTextRuns(doc, runs));
            Assert.NotNull(doc.SelectToken("pages[0].children[0].figcraftRuns"));
            Assert.IsNull(doc.SelectToken("pages[0].children[1].figcraftRuns"));
        }

        [Test]
        public void MirrorLayersReadAsWholeLayers()
        {
            // figcraft-cli 0.21: layers inside an instance are mirrors holding only their own values
            var archive = JObject.Parse(@"{""nodes"": {
                ""1"": {""id"": 1, ""type"": ""component"", ""name"": ""Btn"", ""children"": [2]},
                ""2"": {""id"": 2, ""type"": ""text"", ""name"": ""Label"", ""parent"": 1, ""characters"": ""GO"", ""align_v"": ""center"",
                        ""features"": {""kern"": false}, ""style"": {""case"": ""upper""}, ""plugin_data"": {""unity"": ""Label""},
                        ""runs"": [{""start"": 0, ""end"": 2, ""style"": {""font_family"": ""Alegreya SC""}}]},
                ""10"": {""id"": 10, ""mirror"": true, ""source"": 1, ""name"": ""Play"", ""children"": [11],
                         ""kind"": {""type"": ""instance"", ""component"": 1, ""props"": {}}},
                ""11"": {""id"": 11, ""mirror"": true, ""source"": 2, ""parent"": 10, ""plugin_data"": {""bind"": ""x""}},
                ""12"": {""id"": 12, ""mirror"": true, ""source"": 11, ""characters"": ""STOP""}}}");
            FigCraftMirrors.Resolve(archive);
            var nodes = (JObject)archive["nodes"];
            Assert.AreEqual("instance", nodes["10"].Value<string>("type"));
            Assert.AreEqual(1, nodes["10"].Value<int>("component"));
            Assert.AreEqual("Play", nodes["10"].Value<string>("name"), "own name wins");
            Assert.AreEqual("text", nodes["11"].Value<string>("type"));
            Assert.AreEqual(10, nodes["11"].Value<int>("parent"), "structure stays the mirror's own");
            Assert.AreEqual("Label", nodes["11"].SelectToken("plugin_data.unity").Value<string>(), "plugin data merges");
            Assert.AreEqual("x", nodes["11"].SelectToken("plugin_data.bind").Value<string>());
            Assert.AreEqual("text", nodes["12"].Value<string>("type"), "a mirror of a mirror resolves through the chain");
            Assert.IsNull(nodes["12"]["runs"], "own characters: the master's runs do not fit");

            Assert.AreEqual("center", FigCraftToRest.ReadTextAlignVertical(archive)[11]);
            Assert.IsFalse(FigCraftToRest.ReadTextKern(archive)[11]);
            Assert.AreEqual("upper", FigCraftToRest.ReadTextCase(archive)[12]);
            Assert.AreEqual("Alegreya SC", FigCraftToRest.ReadTextRuns(archive)[11][0].Value<string>("fontFamily"));
            Assert.IsFalse(FigCraftToRest.ReadTextRuns(archive).ContainsKey(12));
        }
    }
}
