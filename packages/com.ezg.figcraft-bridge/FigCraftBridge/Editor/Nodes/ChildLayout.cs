using UnityEngine;
using FigCraftBridge.Editor.FigmaApi;

namespace FigCraftBridge.Editor.Nodes
{
    /// <summary>What a layer takes from its parent once it is built and its own properties are applied.</summary>
    public static class ChildLayout
    {
        public static void Apply(GameObject child, Node childNode, Node parentNode, FigmaImportProcessData figmaImportProcessData)
        {
            AutoLayout.ApplyChild(child, childNode, parentNode, figmaImportProcessData);
            WrappedTextFit.Apply(child, childNode, parentNode, figmaImportProcessData.Settings);
            IconShapeFit.Apply(child, childNode, parentNode, figmaImportProcessData);
        }
    }
}
