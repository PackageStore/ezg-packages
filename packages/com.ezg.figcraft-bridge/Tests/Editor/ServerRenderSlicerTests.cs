using System;
using System.IO;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.NineSlice;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace FigCraftBridge.Tests
{
    /// <summary>Slicer marker: a render an older slicer left is sliced again, unless it was cut down.</summary>
    public class ServerRenderSlicerTests
    {
        private const string Root = "Assets/FcbSlicerTests";
        private const string Path = Root + "/render.png";
        private static readonly Vector4 OldBorder = new Vector4(63, 63, 63, 63);

        [SetUp]
        public void SetUp()
        {
            AssetDatabase.DeleteAsset(Root);
            AssetDatabase.CreateFolder("Assets", "FcbSlicerTests");
        }

        [TearDown]
        public void TearDown()
        {
            AssetDatabase.DeleteAsset(Root);
        }

        [Test]
        public void DiscWithVersionlessMarkerIsSlicedAgainToSimple()
        {
            var bytes = WriteRender(Disc(128), OldBorder, "figma-bridge-sliced:");

            var bordered = ServerRenderSlicer.SliceRender(Path, Round(128), 1, out var compacted);

            Assert.IsFalse(bordered, "a circle has no stretch zone");
            Assert.IsFalse(compacted);
            var importer = Importer();
            Assert.AreEqual(Vector4.zero, importer.spriteBorder);
            Assert.AreEqual(ServerRenderSlicer.SlicedMarker + Md5(bytes), importer.userData);
        }

        [Test]
        public void DiscWithAnotherVersionMarkerIsSlicedAgain()
        {
            WriteRender(Disc(128), OldBorder, $"figcraft-bridge-sliced:v{ServerRenderSlicer.SlicerVersion - 1}:");

            ServerRenderSlicer.SliceRender(Path, Round(128), 1, out _);

            Assert.AreEqual(Vector4.zero, Importer().spriteBorder);
        }

        [Test]
        public void CurrentMarkerWithTheSameBytesIsSkipped()
        {
            var kept = new Vector4(10, 10, 10, 10);
            var bytes = WriteRender(Disc(128), kept, ServerRenderSlicer.SlicedMarker);

            Assert.IsTrue(ServerRenderSlicer.SliceRender(Path, Round(128), 1, out _));

            Assert.AreEqual(kept, Importer().spriteBorder, "this version sliced it: not touched");
            Assert.AreEqual(ServerRenderSlicer.SlicedMarker + Md5(bytes), Importer().userData);
        }

        [Test]
        public void CutDownRenderOfAnOlderVersionKeepsItsBorder()
        {
            // A 128 × 128 rounded square an older slicer cut down to 40 columns: its band is gone
            var border = new Vector4(18, 0, 18, 0);
            var bytes = WriteRender(Disc(40, 128), border, "figma-bridge-sliced:");
            var node = Round(128);
            node.cornerRadius = 16;

            ServerRenderSlicer.SliceRender(Path, node, 1, out var compacted);

            Assert.IsFalse(compacted);
            Assert.AreEqual(border, Importer().spriteBorder);
            Assert.AreEqual(ServerRenderSlicer.SlicedMarker + Md5(bytes), Importer().userData, "stamped, so the next import skips it");
        }

        [TestCase("figma-bridge-sliced:abc", "figma-bridge-sliced:", "abc")]
        [TestCase("figcraft-bridge-sliced:v6:abc", "figcraft-bridge-sliced:v6:", "abc")]
        [TestCase("figcraft-bridge-sliced:v12:", "figcraft-bridge-sliced:v12:", "")]
        public void ReadsMarkers(string userData, string prefix, string hash)
        {
            Assert.IsTrue(ServerRenderSlicer.ReadMarker(userData, out var p, out var h));
            Assert.AreEqual(prefix, p);
            Assert.AreEqual(hash, h);
        }

        [TestCase(null)]
        [TestCase("")]
        [TestCase("something else")]
        [TestCase("figcraft-bridge-sliced:v6")]
        public void RejectsOtherUserData(string userData)
        {
            Assert.IsFalse(ServerRenderSlicer.ReadMarker(userData, out _, out _));
        }

        [Test]
        public void RestampKeepsAnOlderPrefix()
        {
            var before = WriteRender(Disc(128), OldBorder, "figma-bridge-sliced:");
            var after = EncodePng(Disc(127));

            ServerRenderSlicer.RestampMarker(Path, before, after);

            Assert.AreEqual("figma-bridge-sliced:" + Md5(after), Importer().userData);
        }

        #region Fixtures

        private static Node Round(float size) => new Node
        {
            id = "1:1", name = "Bg", type = NodeType.RECTANGLE, cornerRadius = size / 2,
            absoluteBoundingBox = new Rectangle { x = 0, y = 0, width = size, height = size }
        };

        private static Texture2D Disc(int width, int height = -1)
        {
            if (height < 0) height = width;
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, false);
            var radius = Mathf.Min(width, height) * 0.5f;
            var pixels = new Color32[width * height];
            for (var y = 0; y < height; y++)
            for (var x = 0; x < width; x++)
            {
                // A capsule along the long axis: a disc when square
                var cx = Mathf.Clamp(x + 0.5f, radius, width - radius);
                var cy = Mathf.Clamp(y + 0.5f, radius, height - radius);
                var d = Mathf.Sqrt((x + 0.5f - cx) * (x + 0.5f - cx) + (y + 0.5f - cy) * (y + 0.5f - cy));
                var a = (byte)Mathf.RoundToInt(Mathf.Clamp01(radius - d + 0.5f) * 255f);
                pixels[y * width + x] = new Color32(200, 120, 60, a);
            }
            texture.SetPixels32(pixels);
            texture.Apply();
            return texture;
        }

        private static byte[] EncodePng(Texture2D texture)
        {
            try
            {
                return texture.EncodeToPNG();
            }
            finally
            {
                Object.DestroyImmediate(texture);
            }
        }

        private static byte[] WriteRender(Texture2D texture, Vector4 border, string markerPrefix)
        {
            var bytes = EncodePng(texture);
            File.WriteAllBytes(Path, bytes);
            AssetDatabase.ImportAsset(Path, ImportAssetOptions.ForceUpdate);
            var importer = Importer();
            importer.textureType = TextureImporterType.Sprite;
            importer.spriteImportMode = SpriteImportMode.Single;
            importer.spriteBorder = border;
            importer.userData = markerPrefix + Md5(bytes);
            importer.SaveAndReimport();
            return bytes;
        }

        private static TextureImporter Importer() => (TextureImporter)AssetImporter.GetAtPath(Path);

        private static string Md5(byte[] bytes)
        {
            using var md5 = System.Security.Cryptography.MD5.Create();
            return BitConverter.ToString(md5.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
        }

        #endregion
    }
}
