using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.TextCore;
using UnityEngine.UI;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Fonts;
using FigCraftBridge.Editor.Settings;
using FigCraftBridge.Editor.Utils;
using Color = UnityEngine.Color;

namespace FigCraftBridge.Editor.Nodes
{
    /// <summary>A TEXT node on TextMeshPro: font, fill, line metrics, wrapping and fit.</summary>
    public static partial class FigmaNodeManager
    {
        /// <summary>
        /// In FixedRectAutoSize mode TMP may shrink a label down to this fraction of the design
        /// size before it falls back to an ellipsis.
        /// </summary>
        private const float AutoSizeMinRatio = 0.5f;

        /// <summary>Puts the text's characters and style on its TextMeshPro; false when no font asset was resolved.</summary>
        private static bool ApplyText(GameObject nodeGameObject, Node node, FigmaImportProcessData figmaImportProcessData)
        {
            var settings = figmaImportProcessData.Settings;
            // Get the best fit TextMeshPro font this font (handled when document processed)
            var text = nodeGameObject.GetComponent<TextMeshProUGUI>();
            var matchingFontMapping = figmaImportProcessData.FontMap.GetFontMapping(node.style.fontFamily, node.style.fontWeight);
            if (matchingFontMapping?.FontAsset == null)
            {
                Debug.LogError($"[FigmaNodeManager] No font asset resolved for '{node.style.fontFamily}' " +
                               $"weight {node.style.fontWeight} on node '{node.name}'.");
                return false;
            }
            text.font = matchingFontMapping.FontAsset;
            ApplyKerning(text, node);
            WarnIfKerningLost(node, matchingFontMapping.FontAsset);

            // Characters in more than one style: rich text runs around the first character's style
            var runs = TextRuns.Read(node, TopVisiblePaint(node.fills));
            var baseStyle = runs?.BaseStyle ?? node.style;
            text.text = runs?.RichText ?? node.characters;
            ApplyTextFill(text, runs != null ? runs.BaseFill : TopVisiblePaint(node.fills), node, matchingFontMapping.FontAsset);
            text.fontSize = baseStyle.fontSize;
            text.characterSpacing = (settings != null ? settings.CharacterSpacing : 0f) +
                                    PixelsToEm(baseStyle.letterSpacing, baseStyle.fontSize);
            ApplyLineMetrics(text, baseStyle, matchingFontMapping.FontAsset);

            text.horizontalAlignment = node.style.textAlignHorizontal switch
            {
                TypeStyle.TextAlignHorizontal.LEFT => HorizontalAlignmentOptions.Left,
                TypeStyle.TextAlignHorizontal.CENTER => HorizontalAlignmentOptions.Center,
                TypeStyle.TextAlignHorizontal.JUSTIFIED => HorizontalAlignmentOptions.Justified,
                TypeStyle.TextAlignHorizontal.RIGHT => HorizontalAlignmentOptions.Right,
                _ => HorizontalAlignmentOptions.Left
            };

            text.verticalAlignment = node.style.textAlignVertical switch
            {
                TypeStyle.TextAlignVertical.TOP => VerticalAlignmentOptions.Top,
                TypeStyle.TextAlignVertical.CENTER => VerticalAlignmentOptions.Middle,
                TypeStyle.TextAlignVertical.BOTTOM => VerticalAlignmentOptions.Bottom,
                _ => VerticalAlignmentOptions.Top,
            };

            // Add on styling attributes depending on text case
            text.fontStyle |= node.style.textCase switch
            {
                TypeStyle.TextCase.LOWER => FontStyles.LowerCase,
                TypeStyle.TextCase.UPPER => FontStyles.UpperCase,
                TypeStyle.TextCase.SMALL_CAPS => FontStyles.SmallCaps,
                _ => 0
            };

            // Add on styling attributes depending on text decoration
            text.fontStyle |= node.style.textDecoration switch
            {
                TypeStyle.TextDecoration.UNDERLINE => FontStyles.Underline,
                TypeStyle.TextDecoration.STRIKETHROUGH => FontStyles.Strikethrough,
                _ => 0
            };

            // We only use TextMeshPro's italic functionality for now
            if (baseStyle.italic) text.fontStyle |= FontStyles.Italic;

            // Auto width never wraps. A box one line tall shows one line in FigCraft, which never
            // breaks inside a word; TMP's wider advances would break "PLAY" into "PLA / Y". A fixed
            // width box still wraps in FigCraft when its words are far wider than the box, whatever its height.
            text.textWrappingMode = node.style.textAutoResize == TypeStyle.TextAutoResize.WIDTH_AND_HEIGHT ||
                                    IsSingleLineBox(node, text.font) && !WrapsInFixedWidth(text, node, text.text)
                ? TextWrappingModes.NoWrap
                : TextWrappingModes.Normal;

            if (settings != null && settings.TextFitMode == TextFitMode.FixedRectAutoSize)
            {
                // The rect is fixed (padded by NodeTransformManager); the glyphs adapt to it
                // instead of the rect adapting to the glyphs.
                var existingFitter = nodeGameObject.GetComponent<ContentSizeFitter>();
                if (existingFitter != null) UnityEngine.Object.DestroyImmediate(existingFitter);
                text.enableAutoSizing = true;
                text.fontSizeMax = baseStyle.fontSize;
                text.fontSizeMin = baseStyle.fontSize * AutoSizeMinRatio;
                text.overflowMode = TextOverflowModes.Ellipsis;
            }
            else if (node.style.textAutoResize != TypeStyle.TextAutoResize.NONE)
            {
                // Handle text auto resize
                var contentSizeFitter = UnityUiUtils.GetOrAddComponent<ContentSizeFitter>(nodeGameObject);

                switch (node.style.textAutoResize)
                {
                    case TypeStyle.TextAutoResize.NONE:
                        contentSizeFitter.horizontalFit = ContentSizeFitter.FitMode.Unconstrained;
                        contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.Unconstrained;
                        break;
                    case TypeStyle.TextAutoResize.HEIGHT:
                        contentSizeFitter.horizontalFit = ContentSizeFitter.FitMode.Unconstrained;
                        contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
                        break;
                    case TypeStyle.TextAutoResize.WIDTH_AND_HEIGHT:
                        contentSizeFitter.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
                        contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
                        break;
                    case TypeStyle.TextAutoResize.TRUNCATE:
                        contentSizeFitter.horizontalFit = ContentSizeFitter.FitMode.Unconstrained;
                        contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.Unconstrained;
                        break;
                }
                // TMP leaves negative margins out of its preferred height, so a trimmed box keeps its Figma height
                if (IsCapHeightTrimmed(node.style))
                    contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.Unconstrained;
            }

            // Stroke and drop shadow are drawn by a material preset. A text without them still falls
            // through to the opacity and visibility below
            var textEffect = TextEffect.FromNode(node);
            textEffect.FontSize = baseStyle.fontSize;
            if (textEffect.Any) text.fontMaterial = FontManager.GetEffectMaterialPreset(matchingFontMapping, textEffect);
            return true;
        }

        private static readonly HashSet<TMP_FontAsset> s_WarnedNoKerning = new();

        /// <summary>TMP's kern feature follows the layer's: a FigCraft text with kern off is not kerned in Unity either.</summary>
        private static void ApplyKerning(TextMeshProUGUI text, Node node)
        {
            var features = new List<OTL_FeatureTag>(text.fontFeatures ?? new List<OTL_FeatureTag>());
            var has = features.Contains(OTL_FeatureTag.kern);
            if (has == node.style.kern) return;
            if (node.style.kern) features.Add(OTL_FeatureTag.kern);
            else features.Remove(OTL_FeatureTag.kern);
            text.fontFeatures = features;
        }

        /// <summary>
        ///     FigCraft kerns a text unless its kern feature is off; TMP kerns only by the pair records stored in
        ///     the font asset, so a font asset without them sets the text wider than FigCraft. Once per font.
        /// </summary>
        private static void WarnIfKerningLost(Node node, TMP_FontAsset fontAsset)
        {
            if (!node.style.kern || fontAsset == null || s_WarnedNoKerning.Contains(fontAsset)) return;
            var pairs = fontAsset.fontFeatureTable?.glyphPairAdjustmentRecords;
            if (pairs != null && pairs.Count > 0) return;
            s_WarnedNoKerning.Add(fontAsset);
            Debug.LogWarning($"[FigCraftBridge] Text '{node.name}' is kerned in FigCraft, but font asset '{fontAsset.name}' " +
                             "stores no kerning pairs (the bridge never writes pairs into a project font asset), so Unity " +
                             "sets it wider. Turn kern off on the FigCraft text style, or bake the pairs into the asset yourself.");
        }

        private static float PixelsToEm(float pixels, float fontSize)
        {
            return fontSize > 0f ? pixels / fontSize * 100f : 0f;
        }

        /// <summary>
        ///     TMP has no text-wide gradient, only four corner colours per glyph. A gradient's vertical
        ///     change is sampled at the first line's cap line and baseline, in the box's middle column, so
        ///     a single line reads as in Figma; a change across the line is lost.
        /// </summary>
        private static void ApplyTextFill(TMP_Text text, Paint fill, Node node, TMP_FontAsset fontAsset)
        {
            text.enableVertexGradient = false;
            if (fill == null)
            {
                text.color = new Color(1f, 1f, 1f, 0f);
                return;
            }
            if (!FigmaDataUtils.IsGradient(fill) || fill.gradientStops == null || fill.gradientStops.Length == 0)
            {
                text.color = FigmaDataUtils.GetUnityFillColor(fill);
                return;
            }

            var top = FrameShapeSprite.SampleGradient(fill, FrameShapeSprite.GradientPosition(fill, new Vector2(0.5f, 0f)));
            var bottom = FrameShapeSprite.SampleGradient(fill, FrameShapeSprite.GradientPosition(fill, new Vector2(0.5f, 1f)));
            var glyphSpan = GlyphSpanInBox(node, fontAsset);
            text.color = new Color(1f, 1f, 1f, fill.opacity);
            text.enableVertexGradient = true;
            text.colorGradient = new VertexGradient(
                Color.Lerp(top, bottom, glyphSpan.x), Color.Lerp(top, bottom, glyphSpan.x),
                Color.Lerp(top, bottom, glyphSpan.y), Color.Lerp(top, bottom, glyphSpan.y));
        }

        /// <summary>
        ///     Cap line and baseline of the first line as fractions of the box height: where a capital's
        ///     quad starts and ends, so the corner colours match the gradient at the glyph, not at the box.
        /// </summary>
        private static Vector2 GlyphSpanInBox(Node node, TMP_FontAsset fontAsset)
        {
            var boxHeight = node.size != null ? node.size.y : 0f;
            var face = fontAsset.faceInfo;
            if (boxHeight <= 0f || face.pointSize <= 0f) return new Vector2(0f, 1f);
            var scale = node.style.fontSize / face.pointSize;
            var capTop = FirstLineAscentInBox(node, fontAsset) - face.capLine * scale;
            var baseline = FirstLineAscentInBox(node, fontAsset);
            return new Vector2(Mathf.Clamp01(capTop / boxHeight), Mathf.Clamp01(baseline / boxHeight));
        }

        /// <summary>Distance from the box top to the first baseline, as Figma lays the line out.</summary>
        private static float FirstLineAscentInBox(Node node, TMP_FontAsset fontAsset)
        {
            var face = fontAsset.faceInfo;
            var scale = node.style.fontSize / face.pointSize;
            if (IsCapHeightTrimmed(node.style)) return face.capLine * scale;
            var ascent = face.ascentLine * scale;
            var descent = -face.descentLine * scale;
            var lineHeight = node.style.lineHeightPx > 0f ? node.style.lineHeightPx : face.lineHeight * scale;
            return (lineHeight - (ascent + descent)) * 0.5f + ascent;
        }

        /// <summary>A text box with no line break whose height holds less than two lines.</summary>
        private static bool IsSingleLineBox(Node node, TMP_FontAsset fontAsset)
        {
            if (node.size == null || string.IsNullOrEmpty(node.characters) || node.characters.IndexOf('\n') >= 0) return false;
            var face = fontAsset != null ? fontAsset.faceInfo : default;
            var lineHeight = node.style.lineHeightPx > 0f ? node.style.lineHeightPx
                : face.pointSize > 0f ? face.lineHeight * node.style.fontSize / face.pointSize
                : node.style.fontSize * 1.2f;
            return lineHeight > 0f && node.size.y < lineHeight * 1.9f;
        }

        /// <summary>
        ///     FigCraft breaks a fixed width text at word boundaries once it is wider than its box, even when the box holds
        ///     one line (the text overflows below). With FigCraft's own one-line width (<see cref="Node.figcraftLineWidth" />)
        ///     that is the answer; without it, true when TMP sets the text more than <see cref="WrapWidthMargin" /> wider
        ///     than the box: a margin TMP's own advances never explain.
        /// </summary>
        internal static bool WrapsInFixedWidth(TMP_Text text, Node node, string richText = null)
        {
            if (node.style.textAutoResize == TypeStyle.TextAutoResize.WIDTH_AND_HEIGHT || node.size == null || node.size.x <= 0f) return false;
            var characters = node.characters ?? string.Empty;
            if (characters.Trim().IndexOfAny(BreakChars) < 0) return false;
            if (node.figcraftLineWidth > 0f) return node.figcraftLineWidth > node.size.x + LineWidthTolerance;
            var width = text.GetPreferredValues(richText ?? characters, float.PositiveInfinity, float.PositiveInfinity).x;
            return width > node.size.x * WrapWidthMargin;
        }

        private static readonly char[] BreakChars = { ' ', '-','–', '—', '/' };
        private const float WrapWidthMargin = 1.15f;
        private const float LineWidthTolerance = 0.5f;

        private static bool IsCapHeightTrimmed(TypeStyle style)
        {
            return string.Equals(style.leadingTrim, "CAP_HEIGHT", StringComparison.Ordinal);
        }

        /// <summary>
        ///     Figma spaces lines by <c>lineHeightPx</c> and centres the font's ascent and descent in each
        ///     line, so half the leading sits above the first line and below the last. TMP stacks lines by
        ///     the font's own line height from the first ascender to the last descender. Line spacing makes
        ///     up the difference between lines, and the vertical margins the half leading at both ends.
        ///     A cap-height leading trim cuts the box at the first cap line and the last baseline instead.
        /// </summary>
        private static void ApplyLineMetrics(TMP_Text text, TypeStyle style, TMP_FontAsset fontAsset)
        {
            var face = fontAsset.faceInfo;
            if (style.fontSize <= 0f || face.pointSize <= 0f) return;
            var scale = style.fontSize / face.pointSize;
            var ascent = face.ascentLine * scale;
            var descent = -face.descentLine * scale;

            if (style.lineHeightPx > 0f)
                text.lineSpacing = PixelsToEm(style.lineHeightPx - face.lineHeight * scale, style.fontSize);

            float marginTop, marginBottom;
            if (IsCapHeightTrimmed(style))
            {
                marginTop = face.capLine * scale - ascent;
                marginBottom = -descent;
            }
            else
            {
                // An auto line height is the font's own, which TMP already stacks by
                var lineHeight = style.lineHeightPx > 0f ? style.lineHeightPx : face.lineHeight * scale;
                var halfLeading = (lineHeight - (ascent + descent)) * 0.5f;
                marginTop = halfLeading;
                marginBottom = halfLeading;
            }
            var margin = text.margin;
            text.margin = new Vector4(margin.x, marginTop, margin.z, marginBottom);
        }
    }
}
