using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Utils;

namespace FigCraftBridge.Editor.Nodes
{
    /// <summary>
    ///     The picture layer of an icon component (<see cref="IconFrame" />), stretched over the whole icon box and
    ///     keeping its aspect. It shows the framed copy of its fill, so the icon looks as drawn, and a sprite game
    ///     code puts there fills the box with no rect to change.
    /// </summary>
    public static class IconShapeFit
    {
        public static void Apply(GameObject child, Node shape, Node box, FigmaImportProcessData figmaImportProcessData)
        {
            if (!IconFrame.IsIconShape(shape, box, figmaImportProcessData.Settings.IconShapeLayer)) return;
            if (!child.TryGetComponent(out Image image) || image.sprite == null) return;
            if (!IconFrame.TryGet(shape, box, figmaImportProcessData.NodeLookupDictionary, out var frame)) return;
            if (!frame.IsWholeFill)
            {
                var framed = File.Exists(frame.Path) ? AssetDatabase.LoadAssetAtPath<Sprite>(frame.Path) : null;
                if (framed == null) return;
                image.sprite = framed;
            }
            image.type = Image.Type.Simple;
            image.preserveAspect = true;
            var rect = image.rectTransform;
            rect.anchorMin = Vector2.zero;
            rect.anchorMax = Vector2.one;
            rect.offsetMin = Vector2.zero;
            rect.offsetMax = Vector2.zero;
        }
    }
}
