using FigCraftBridge.Editor;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Fonts;
using FigCraftBridge.Editor.Nodes;
using NUnit.Framework;
using TMPro;
using UnityEditor;
using UnityEngine;

namespace FigCraftBridge.Tests
{
    /// <summary>A text layer with no stroke or shadow keeps its layer opacity and visibility.</summary>
    public class TextOpacityTests
    {
        private const string Family = "Test Family";
        private const int Weight = 400;

        private GameObject _go;

        [TearDown]
        public void TearDown()
        {
            if (_go != null) Object.DestroyImmediate(_go);
        }

        [Test]
        public void TextWithoutEffectGetsItsOpacity()
        {
            Apply(Text(0.45f, true));
            var group = _go.GetComponent<CanvasGroup>();
            Assert.IsNotNull(group, "a text at opacity 0.45 needs a CanvasGroup");
            Assert.AreEqual(0.45f, group.alpha, 0.001f);
        }

        [Test]
        public void HiddenTextWithoutEffectIsInactive()
        {
            Apply(Text(1f, false));
            Assert.IsFalse(_go.activeSelf);
        }

        [Test]
        public void OpaqueTextGetsNoCanvasGroup()
        {
            Apply(Text(1f, true));
            Assert.IsNull(_go.GetComponent<CanvasGroup>());
            Assert.IsTrue(_go.activeSelf);
        }

        private void Apply(Node node)
        {
            var font = AnyFontAsset();
            if (font == null) Assert.Ignore("no TMP font asset in the project");
            _go = new GameObject("Text", typeof(RectTransform), typeof(TextMeshProUGUI));
            var fontMap = new FigmaFontMap();
            fontMap.FontMapEntries.Add(new FigmaFontMapEntry { FontFamily = Family, FontWeight = Weight, FontAsset = font });
            var data = new FigmaImportProcessData { FontMap = fontMap };
            FigmaNodeManager.ApplyUnityComponentPropertiesForNode(_go, node, data);
        }

        private static TMP_FontAsset AnyFontAsset()
        {
            if (TMP_Settings.instance != null && TMP_Settings.defaultFontAsset != null) return TMP_Settings.defaultFontAsset;
            foreach (var guid in AssetDatabase.FindAssets("t:TMP_FontAsset"))
            {
                var asset = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(AssetDatabase.GUIDToAssetPath(guid));
                if (asset != null) return asset;
            }
            return null;
        }

        private static Node Text(float opacity, bool visible) => new Node
        {
            id = "1:3", type = NodeType.TEXT, name = "Text-Text", characters = "+10", opacity = opacity, visible = visible,
            style = new TypeStyle { fontFamily = Family, fontWeight = Weight, fontSize = 40f },
            fills = new[] { new Paint { type = Paint.PaintType.SOLID, visible = true, opacity = 1f, color = new FigCraftBridge.Editor.FigmaApi.Color { r = 1f, g = 1f, b = 1f, a = 1f } } },
            strokes = new Paint[0],
            effects = new Effect[0]
        };
    }
}
