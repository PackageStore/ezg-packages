using TMPro;
using UnityEngine;
using UnityEngine.UI;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Settings;

namespace FigCraftBridge.Editor.Nodes
{
    /// <summary>
    ///     The text of a text component: an auto-layout component or instance whose only layer is a text. With
    ///     <see cref="FigCraftBridgeSettings.StretchWrappedText" /> the text is stretched over that box, with the box's
    ///     pivot and no ContentSizeFitter, so game code sizes the box and the text follows. The insets keep the
    ///     glyphs where FigCraft draws them, and a text that hugs its glyphs grows from the side the box aligns it to.
    /// </summary>
    public static class WrappedTextFit
    {
        private const float GapTolerance = 0.5f;

        internal enum Side { Start, Center, End }

        /// <summary>Insets of the stretched text from its box, and the side its glyphs are held to (null: the text's own).</summary>
        internal struct Fit
        {
            public Vector2 X;
            public Vector2 Y;
            public Side? Horizontal;
            public Side? Vertical;
        }

        public static void Apply(GameObject child, Node textNode, Node box, FigCraftBridgeSettings settings)
        {
            if (settings == null || !settings.StretchWrappedText || settings.EnableAutoLayout ||
                settings.TextFitMode != TextFitMode.ContentSizeFitter || !TryGetFit(textNode, box, out var fit)) return;
            if (!child.TryGetComponent(out TMP_Text text)) return;

            if (child.TryGetComponent(out ContentSizeFitter fitter)) Object.DestroyImmediate(fitter);
            var rect = text.rectTransform;
            rect.pivot = ((RectTransform)rect.parent).pivot;
            rect.anchorMin = Vector2.zero;
            rect.anchorMax = Vector2.one;
            rect.offsetMin = new Vector2(fit.X.x, fit.Y.y);
            rect.offsetMax = new Vector2(-fit.X.y, -fit.Y.x);

            if (fit.Horizontal is { } horizontal)
                text.horizontalAlignment = horizontal switch
                {
                    Side.Start => HorizontalAlignmentOptions.Left,
                    Side.End => HorizontalAlignmentOptions.Right,
                    _ => HorizontalAlignmentOptions.Center
                };
            if (fit.Vertical is { } vertical)
                text.verticalAlignment = vertical switch
                {
                    Side.Start => VerticalAlignmentOptions.Top,
                    Side.End => VerticalAlignmentOptions.Bottom,
                    _ => VerticalAlignmentOptions.Middle
                };
        }

        /// <summary>False when the layer is not the only, upright text of an auto-layout component or instance.</summary>
        internal static bool TryGetFit(Node textNode, Node box, out Fit fit)
        {
            fit = default;
            if (textNode.type != NodeType.TEXT || textNode.style == null || textNode.size == null || textNode.relativeTransform == null) return false;
            if (box?.size == null || box.type is not (NodeType.COMPONENT or NodeType.INSTANCE) || box.children is not { Length: 1 }) return false;
            if (box.layoutMode is not (Node.LayoutMode.HORIZONTAL or Node.LayoutMode.VERTICAL) || textNode.layoutPositioning == "ABSOLUTE") return false;
            var m = textNode.relativeTransform;
            if (Mathf.Abs(m[0, 1]) > 1e-4f || Mathf.Abs(m[1, 0]) > 1e-4f || m[0, 0] <= 0f || m[1, 1] <= 0f) return false;

            var resize = textNode.style.textAutoResize;
            var hugsWidth = resize == TypeStyle.TextAutoResize.WIDTH_AND_HEIGHT;
            var hugsHeight = hugsWidth || resize == TypeStyle.TextAutoResize.HEIGHT;
            var alongRow = box.layoutMode == Node.LayoutMode.HORIZONTAL;
            (fit.X, fit.Horizontal) = FitAxis(m[0, 2], textNode.size.x, box.size.x, hugsWidth, alongRow ? PrimarySide(box) : CounterSide(box));
            (fit.Y, fit.Vertical) = FitAxis(m[1, 2], textNode.size.y, box.size.y, hugsHeight, alongRow ? CounterSide(box) : PrimarySide(box));
            return true;
        }

        /// <summary>
        ///     A fixed axis keeps both drawn margins. A hugging one keeps the margin on the side it is held to, or,
        ///     centred, the difference of the two, so a longer text has the whole box to grow in. Glyphs that fill
        ///     the box need no side: the text's own alignment draws them in the same place.
        /// </summary>
        private static (Vector2 insets, Side? side) FitAxis(float start, float length, float boxLength, bool hugs, Side side)
        {
            var end = boxLength - start - length;
            if (!hugs) return (new Vector2(start, end), null);
            var insets = side switch
            {
                Side.Start => new Vector2(start, 0f),
                Side.End => new Vector2(0f, end),
                _ => new Vector2(Mathf.Max(0f, start - end), Mathf.Max(0f, end - start))
            };
            return (insets, Mathf.Abs(boxLength - length) > GapTolerance ? side : null);
        }

        private static Side PrimarySide(Node box) => box.primaryAxisAlignItems switch
        {
            Node.PrimaryAxisAlignItems.CENTER => Side.Center,
            Node.PrimaryAxisAlignItems.MAX => Side.End,
            _ => Side.Start
        };

        private static Side CounterSide(Node box) => box.counterAxisAlignItems switch
        {
            Node.CounterAxisAlignItems.CENTER => Side.Center,
            Node.CounterAxisAlignItems.MAX => Side.End,
            _ => Side.Start
        };
    }
}
