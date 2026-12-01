using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using TMPro;
using UnityEditor;
using UnityEngine;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Utils;
using Color = UnityEngine.Color;
using MathUtils = FigCraftBridge.Editor.Utils.MathUtils;

namespace FigCraftBridge.Editor.Fonts
{

    public class FigmaFontMapEntry
    {
        public string FontFamily;
        public int FontWeight;
        public TMP_FontAsset FontAsset;
        public readonly HashSet<uint> RequiredCharacters = new HashSet<uint>();
        public List<FontMaterialVariation> FontmaterialVariations = new List<FontMaterialVariation>();

        /// <summary>Largest <see cref="TextEffect.Reach"/> per pixel of font size among the texts using this font.</summary>
        public float EffectReachPerEm;

        /// <summary>At least one text using this font is kerned in FigCraft.</summary>
        public bool Kerned;
    }


    /// <summary>
    /// Class to map text effects (outline and shadow) to material presets
    /// </summary>
    public class FontMaterialVariation
    {
        /// <summary>Preset name: every value the material holds, in design units.</summary>
        public string Name;

        public Material MaterialPreset;
    }


    /// <summary>
    /// A design font family drawn in Unity with a given font asset, e.g. a family extended for one
    /// language whose base family's asset reaches the extra glyphs through its fallback list.
    /// </summary>
    [System.Serializable]
    public class FontAlias
    {
        [Tooltip("Font family in the design file, e.g. Cinzel Viet.")]
        public string Family;

        [Tooltip("Font weight (100-900); 0 = every weight of the family.")]
        public int Weight;

        public TMP_FontAsset FontAsset;
    }


    public class FigmaFontMap
    {
        public List<FigmaFontMapEntry> FontMapEntries = new List<FigmaFontMapEntry>();

        /// <summary>
        /// Set when the settings name a FontOverride: one entry answers every lookup, so every
        /// text node and every material preset is built on that single font asset.
        /// </summary>
        public FigmaFontMapEntry OverrideEntry;

        public FigmaFontMapEntry GetFontMapping(string fontFamily, int fontWeight)
        {
            if (OverrideEntry != null) return OverrideEntry;
            return FontMapEntries.FirstOrDefault(fontMapEntry => fontMapEntry.FontFamily == fontFamily && fontMapEntry.FontWeight == fontWeight);
        }
    }

    /// <summary>
    /// Functionality to manage fonts, retrive and generate font assets
    /// </summary>
    public static class FontManager
    {
        private static readonly Dictionary<int, string> s_WeightStyleNames = new Dictionary<int, string>
        {
            { 100, "Thin" }, { 200, "ExtraLight" }, { 300, "Light" }, { 400, "Regular" },
            { 500, "Medium" }, { 600, "SemiBold" }, { 700, "Bold" }, { 800, "ExtraBold" }, { 900, "Black" }
        };

        /// <summary>
        /// Generates a map of fonts found in the document and font to map to, downloading any font
        /// the project does not already hold and baking every character the document uses.
        /// </summary>
        /// <param name="fontOverride">
        ///     When set, every text in the document uses this asset: no project search, no Google
        ///     Fonts download. The characters the document uses are still baked into it.
        /// </param>
        /// <param name="fontAliases">
        ///     Family (and optional weight) to font asset pairs checked before the project search,
        ///     for a design family the project draws with another asset.
        /// </param>
        public static async Task<FigmaFontMap> GenerateFontMapForDocument(FigmaFile figmaFile, bool enableGoogleFontsDownload,
            TMP_FontAsset fontOverride = null, IList<FontAlias> fontAliases = null)
        {
            var fontMap = new FigmaFontMap();
            var textNodes = new List<Node>();
            FigmaDataUtils.FindAllNodesOfType(figmaFile.document,NodeType.TEXT, textNodes, 0);

            foreach (var textNode in textNodes)
            {
                var fontFamily = textNode.style?.fontFamily;
                var fontWeight = textNode.style?.fontWeight ?? 0;
                var fontMapEntry = fontMap.GetFontMapping(fontFamily, fontWeight);
                if (fontMapEntry == null)
                {
                    fontMapEntry = new FigmaFontMapEntry
                    {
                        FontFamily = fontFamily,
                        FontWeight = fontWeight
                    };
                    fontMapEntry.RequiredCharacters.UnionWith(TextMeshProFontUtils.BaseCharacterSet);
                    fontMap.FontMapEntries.Add(fontMapEntry);
                }

                fontMapEntry.RequiredCharacters.UnionWith(TextMeshProFontUtils.ToCodePoints(textNode.characters));
                fontMapEntry.Kerned |= textNode.style?.kern ?? true;

                var effect = TextEffect.FromNode(textNode);
                if (effect.Any && effect.FontSize > 0f)
                    fontMapEntry.EffectReachPerEm = Mathf.Max(fontMapEntry.EffectReachPerEm, effect.Reach / effect.FontSize);
            }

            if (fontOverride != null)
            {
                var overrideEntry = new FigmaFontMapEntry
                {
                    FontFamily = fontOverride.name,
                    FontWeight = 0,
                    FontAsset = fontOverride
                };
                overrideEntry.RequiredCharacters.UnionWith(TextMeshProFontUtils.BaseCharacterSet);
                foreach (var entry in fontMap.FontMapEntries)
                {
                    overrideEntry.RequiredCharacters.UnionWith(entry.RequiredCharacters);
                    overrideEntry.EffectReachPerEm = Mathf.Max(overrideEntry.EffectReachPerEm, entry.EffectReachPerEm);
                    overrideEntry.Kerned |= entry.Kerned;
                }
                fontMap.OverrideEntry = overrideEntry;
                EnsureEffectPadding(overrideEntry);
                BakeRequiredCharacters(overrideEntry);
                EnsureKerningPairs(overrideEntry);
                AssetDatabase.SaveAssets();
                Debug.Log($"[FontManager] FontOverride '{fontOverride.name}' replaces " +
                          $"{fontMap.FontMapEntries.Count} Figma font(s): " +
                          string.Join(", ", fontMap.FontMapEntries.Select(e => $"{e.FontFamily} {e.FontWeight}")));
                return fontMap;
            }

            var allProjectFontAssets = AssetDatabase.FindAssets($"t:TMP_FontAsset").Select(guid => AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(AssetDatabase.GUIDToAssetPath(guid))).ToList();

            foreach (var fontMapEntry in fontMap.FontMapEntries)
            {
                fontMapEntry.FontAsset = FindAlias(fontAliases, fontMapEntry) ??
                                         await ResolveFontAsset(fontMapEntry, allProjectFontAssets, enableGoogleFontsDownload);
                if (fontMapEntry.FontAsset == null) continue;
                EnsureEffectPadding(fontMapEntry);
                BakeRequiredCharacters(fontMapEntry);
                EnsureKerningPairs(fontMapEntry);
            }

            WarnFaceMismatches(textNodes, fontMap);
            AssetDatabase.SaveAssets();
            return fontMap;
        }

        /// <summary>
        ///     One warning per (FigCraft family, Unity family) pair for the characters TMP draws with a fallback of
        ///     another family (or the mapped asset draws where a FigCraft run names another family): the glyphs differ,
        ///     so the text shifts in its box and the visual check drops. The fix belongs in the design file (a run of
        ///     the fallback's family) or the font asset, so this only reports.
        /// </summary>
        private static void WarnFaceMismatches(List<Node> textNodes, FigmaFontMap fontMap)
        {
            var found = new Dictionary<(string design, string drawn, string asset), (HashSet<uint> chars, List<string> layers, int count)>();
            foreach (var textNode in textNodes)
            {
                var entry = fontMap.GetFontMapping(textNode.style?.fontFamily, textNode.style?.fontWeight ?? 0);
                var asset = entry?.FontAsset;
                if (asset == null || string.IsNullOrEmpty(textNode.characters)) continue;

                var codePoints = TextMeshProFontUtils.ToCodePoints(textNode.characters).ToList();
                var family = textNode.style.fontFamily;
                foreach (var index in TextFaceCheck.Mismatches(codePoints, family, textNode.figcraftRuns, c => DrawingFamily(asset, c)))
                {
                    var key = (TextFaceCheck.DesignFamily(index, family, textNode.figcraftRuns), DrawingFamily(asset, codePoints[index]), asset.name);
                    if (!found.TryGetValue(key, out var hit)) hit = (new HashSet<uint>(), new List<string>(), 0);
                    hit.chars.Add(codePoints[index]);
                    var layer = $"{textNode.name} '{textNode.characters}' ({textNode.id})";
                    if (!hit.layers.Contains(layer))
                    {
                        hit.count++;
                        if (hit.layers.Count < 6) hit.layers.Add(layer);
                    }
                    found[key] = hit;
                }
            }

            foreach (var pair in found)
            {
                var (design, drawn, assetName) = pair.Key;
                var chars = string.Join(" ", pair.Value.chars.OrderBy(c => c).Select(c => char.ConvertFromUtf32((int)c)));
                Debug.LogWarning($"[FontManager] {pair.Value.count} text layer(s) draw {chars} in '{drawn}' in Unity " +
                                 $"(through '{assetName}') where FigCraft draws '{design}': the glyphs differ, so the text shifts " +
                                 $"in its box. In FigCraft give those characters a '{drawn}' style run at the size the game draws " +
                                 $"them, or give '{assetName}' the glyphs. Layers: {string.Join("; ", pair.Value.layers)}" +
                                 (pair.Value.count > pair.Value.layers.Count ? $"; +{pair.Value.count - pair.Value.layers.Count} more" : string.Empty));
            }
        }

        /// <summary>
        ///     Family of the asset TMP draws <paramref name="unicode" /> with: the asset itself, else the first of its
        ///     fallbacks (depth first) that has it; null when none has it.
        /// </summary>
        private static string DrawingFamily(TMP_FontAsset asset, uint unicode, int depth = 0)
        {
            if (asset == null || depth > 4) return null;
            if (asset.characterLookupTable != null && asset.characterLookupTable.ContainsKey(unicode)) return asset.faceInfo.familyName;
            if (asset.fallbackFontAssetTable == null) return null;
            foreach (var fallback in asset.fallbackFontAssetTable)
            {
                if (fallback == null || fallback == asset) continue;
                var family = DrawingFamily(fallback, unicode, depth + 1);
                if (family != null) return family;
            }
            return null;
        }

        /// <summary>
        /// Finds the font asset for one family and weight, preferring what the project already
        /// holds and downloading the real thing when it does not. Never substitutes silently.
        /// </summary>
        private static async Task<TMP_FontAsset> ResolveFontAsset(FigmaFontMapEntry fontMapEntry,
            List<TMP_FontAsset> allProjectFontAssets, bool enableGoogleFontsDownload)
        {
            if (string.IsNullOrEmpty(fontMapEntry.FontFamily))
            {
                Debug.LogError("[FontManager] A text node names no font family. Using the closest font in the project.");
                return GetClosestFont(allProjectFontAssets, string.Empty, fontMapEntry.FontWeight);
            }

            var previouslyDownloaded = GoogleFontLibraryManager.GetFontAsset(fontMapEntry.FontFamily, fontMapEntry.FontWeight);
            if (IsUsable(previouslyDownloaded)) return previouslyDownloaded;

            var projectFont = FindProjectFont(allProjectFontAssets, fontMapEntry.FontFamily, fontMapEntry.FontWeight);
            if (projectFont != null && !IsUsable(projectFont))
            {
                Debug.LogWarning($"[FontManager] '{projectFont.name}' is the right font for " +
                                 $"'{fontMapEntry.FontFamily}' weight {fontMapEntry.FontWeight}, but it is a dynamic " +
                                 "font asset whose source font file is missing, so it can render nothing. " +
                                 "Downloading a fresh copy.");
                projectFont = null;
            }
            if (projectFont != null) return projectFont;

            if (enableGoogleFontsDownload)
            {
                var downloadedFont = await GoogleFontLibraryManager.ImportFont(fontMapEntry.FontFamily, fontMapEntry.FontWeight);
                if (IsUsable(downloadedFont)) return downloadedFont;

                Debug.LogError($"[FontManager] Google Fonts does not publish '{fontMapEntry.FontFamily}'. " +
                               "Add the font file to the project by hand and build a TextMeshPro font asset from it.");
            }
            else
            {
                Debug.LogError($"[FontManager] '{fontMapEntry.FontFamily}' weight {fontMapEntry.FontWeight} is not in " +
                               "the project, and Google Fonts downloads are switched off in the bridge settings.");
            }

            return GetClosestFont(allProjectFontAssets, fontMapEntry.FontFamily, fontMapEntry.FontWeight);
        }

        /// <summary>
        /// A dynamic font asset builds its atlas from the source font file on demand, so without
        /// that file it can only ever render the handful of glyphs already cached in it.
        /// </summary>
        private static bool IsUsable(TMP_FontAsset fontAsset)
        {
            if (fontAsset == null) return false;
            if (fontAsset.atlasPopulationMode == AtlasPopulationMode.Static) return fontAsset.characterTable.Count > 0;
            return fontAsset.sourceFontFile != null;
        }

        /// <summary>An alias for the exact weight wins over one for every weight (weight 0).</summary>
        private static TMP_FontAsset FindAlias(IList<FontAlias> fontAliases, FigmaFontMapEntry fontMapEntry)
        {
            if (fontAliases == null || string.IsNullOrEmpty(fontMapEntry.FontFamily)) return null;

            var family = NormaliseFontName(fontMapEntry.FontFamily);
            var matches = fontAliases.Where(alias => alias != null && alias.FontAsset != null &&
                                                     NormaliseFontName(alias.Family) == family &&
                                                     (alias.Weight == 0 || alias.Weight == fontMapEntry.FontWeight)).ToList();
            var match = matches.FirstOrDefault(alias => alias.Weight == fontMapEntry.FontWeight) ?? matches.FirstOrDefault();
            if (match == null) return null;

            if (!IsUsable(match.FontAsset))
            {
                Debug.LogWarning($"[FontManager] FontAliases maps '{fontMapEntry.FontFamily}' to '{match.FontAsset.name}', " +
                                 "a dynamic font asset whose source font file is missing. Ignoring the alias.");
                return null;
            }
            return match.FontAsset;
        }

        private static TMP_FontAsset FindProjectFont(List<TMP_FontAsset> projectFonts, string fontFamily, int fontWeight)
        {
            var family = NormaliseFontName(fontFamily);
            var style = NormaliseFontName(s_WeightStyleNames.TryGetValue(fontWeight, out var styleName) ? styleName : string.Empty);

            return projectFonts.FirstOrDefault(fontAsset =>
                NormaliseFontName(fontAsset.faceInfo.familyName) == family &&
                (style.Length == 0 || NormaliseFontName(fontAsset.faceInfo.styleName) == style));
        }

        private static string NormaliseFontName(string name)
        {
            if (string.IsNullOrEmpty(name)) return string.Empty;
            return name.ToLowerInvariant().Replace(" ", "").Replace("-", "").Replace("_", "");
        }

        /// <summary>
        /// FigCraft kerns a text unless its kern feature is off; TMP kerns only by the pair records in the font
        /// asset. When a kerned text uses an asset (or a fallback of it) with no pairs, they are read from its
        /// font file so Unity sets the text as narrow as FigCraft, for the bridge's own downloaded assets only:
        /// the project's font assets are never written (a kerned text on one gets a warning instead).
        /// </summary>
        private static void EnsureKerningPairs(FigmaFontMapEntry fontMapEntry)
        {
            if (!fontMapEntry.Kerned || fontMapEntry.FontAsset == null) return;
            var assets = new List<TMP_FontAsset> { fontMapEntry.FontAsset };
            if (fontMapEntry.FontAsset.fallbackFontAssetTable != null)
                assets.AddRange(fontMapEntry.FontAsset.fallbackFontAssetTable.Where(fallback => fallback != null));
            foreach (var fontAsset in assets.Distinct())
            {
                // A project font asset is shared by every game text: pairs written into it re-space the whole game
                // and dirty the asset on each import. Only the assets the bridge downloads take pairs.
                if (!IsBridgeFontAsset(fontAsset)) continue;
                var added = TextMeshProFontUtils.LoadKerningPairs(fontAsset);
                if (added > 0)
                    Debug.Log($"[FontManager] Loaded {added} kerning pairs from the font file into '{fontAsset.name}'.");
            }
        }

        /// <summary>
        /// An asset <see cref="GoogleFontLibraryManager.ImportFont"/> made: <c>&lt;name&gt;_SDF.asset</c> beside its
        /// downloaded <c>&lt;name&gt;.ttf</c> in the bridge's fonts folder.
        /// </summary>
        private static bool IsBridgeFontAsset(TMP_FontAsset fontAsset)
        {
            var path = AssetDatabase.GetAssetPath(fontAsset);
            const string suffix = "_SDF.asset";
            if (string.IsNullOrEmpty(path) || !path.EndsWith(suffix)) return false;
            if (System.IO.Path.GetDirectoryName(path)?.Replace('\\', '/') != FigmaPaths.FigmaFontsFolder) return false;
            return AssetDatabase.LoadAssetAtPath<Font>(path.Substring(0, path.Length - suffix.Length) + ".ttf") != null;
        }

        /// <summary>
        /// Adds every character the document uses to the font atlas. A character the font file has
        /// no glyph for is drawn by TextMeshPro from a fallback (the font asset's own fallback list,
        /// then the TMP Settings fallback list and default font), so only one no fallback covers
        /// either is reported: as a warning, since the import itself is fine.
        /// </summary>
        private static void BakeRequiredCharacters(FigmaFontMapEntry fontMapEntry)
        {
            var notInFont = TextMeshProFontUtils.AddCharactersToFont(fontMapEntry.FontAsset, fontMapEntry.RequiredCharacters);
            EditorUtility.SetDirty(fontMapEntry.FontAsset);

            var missingUnicodes = TextMeshProFontUtils.NotInFallbacks(fontMapEntry.FontAsset, notInFont);
            if (missingUnicodes.Length == 0) return;

            var missingCharacters = string.Join(" ", missingUnicodes.Select(unicode => char.ConvertFromUtf32((int)unicode)));
            Debug.LogWarning($"[FontManager] '{fontMapEntry.FontAsset.name}' has no glyph for " +
                             $"{missingUnicodes.Length} character(s) the document uses, and no fallback font covers them: " +
                             $"{missingCharacters}. They draw as boxes. Add a fallback font asset that has them " +
                             "(font asset or TMP Settings fallback list), or choose a family in FigCraft that covers them.");
        }

        static string StripFontDetailsFromName(TMP_FontAsset fontAsset)
        {
            // By default fonts are added with a hyphen to denote weight variations, so strip everything from hyphen
            var fontName = fontAsset.name.ToLower();
            var hyphenPoint = fontName.IndexOf('-');
            if (hyphenPoint > -1) fontName = fontName.Substring(0, hyphenPoint);
            // Remove any extra keywords
            var stripWords = new string[]
            {
                "sdf",
                "regular",
                "bold",
                "italic",
                " "
            };
            foreach (var stripWord in stripWords)
            {
                fontName= fontName.Replace(stripWord, "");
            }
            return fontName;
        }

        private static TMP_FontAsset GetClosestFont(List<TMP_FontAsset> projectFonts,string fontFamily,int fontWeight)
        {
            var lowestMatchScore = 10000000;
            TMP_FontAsset closestMatch = null;

            // Make lower case and strip spaces
            var inputNameLower = fontFamily.ToLower().Replace(" ", "");;

            // Use Levenshtein distance to calculate best match from available strings
            foreach (var font in projectFonts)
            {
                if (!IsUsable(font)) continue;

                var strippedFontName = StripFontDetailsFromName(font);

                var newScore = MathUtils.LeventshteinStringDistance(inputNameLower, strippedFontName);
                // A name that contains the other is a real match whatever the edit distance says:
                // "fredokasemibold" vs "fredoka" is 8 edits apart but obviously the same family.
                if (inputNameLower.Length > 0 &&
                    (strippedFontName.Contains(inputNameLower) || inputNameLower.Contains(strippedFontName)))
                    newScore = 0;
                if (newScore < lowestMatchScore)
                {
                    closestMatch = font;
                    lowestMatchScore = newScore;
                }
            }

            // There is no threshold on the match, so an absent font silently becomes whatever
            // unrelated asset happens to be closest - Fredoka became "LiberationSans SDF - Fallback"
            // and every generated material preset was named after it. Still return the closest so
            // text renders, but never let it happen quietly.
            if (closestMatch == null)
            {
                Debug.LogError($"[FontManager] Figma asks for '{fontFamily}' weight {fontWeight} " +
                               "and the project contains no usable TMP_FontAsset at all. Import TMP " +
                               "Essential Resources.");
            }
            else
            {
                Debug.LogError($"[FontManager] Substituting '{closestMatch.name}' for '{fontFamily}' " +
                               $"weight {fontWeight}. This is not the font the design uses.");
            }

            return closestMatch;
        }

        /// <summary>
        ///     A material preset that draws a Figma stroke and drop shadow at their design size. TMP's
        ///     distance-field units scale with the font size and the atlas, measured on its SDF shaders:
        ///     face dilate moves the glyph edge by G·k pixels per unit, outline width spreads G·k on each
        ///     side of that edge, and underlay offset and dilate move by G·k, where G is the gradient
        ///     scale (atlas padding + 1) and k is
        ///     font size / sampling point size. Ratio scaling is off, so those values reach the shader
        ///     as written; <see cref="EnsureEffectPadding"/> keeps them inside the atlas padding.
        /// </summary>
        public static Material GetEffectMaterialPreset(FigmaFontMapEntry fontMapEntry, TextEffect effect)
        {
            var fontAsset = fontMapEntry.FontAsset;
            // Every colour is written as 8 bit and every size is named to 1/100 px, so quantise first:
            // raw Figma floats would mint a preset per difference no shader can show
            effect.OutlineColor = Quantise(effect.OutlineColor);
            effect.ShadowColor = Quantise(effect.ShadowColor);
            var materialName = MaterialPresetName(fontAsset, effect);

            foreach (var materialPreset in fontMapEntry.FontmaterialVariations)
                if (materialPreset.Name == materialName) return materialPreset.MaterialPreset;

            // The source font asset's material already carries TextMeshPro's own shader, and we keep
            // it - this package must not ship a copy of one
            var newMaterialPreset = new Material(fontAsset.material) { name = materialName };

            var gradientScale = newMaterialPreset.HasProperty("_GradientScale")
                ? newMaterialPreset.GetFloat("_GradientScale") : fontAsset.atlasPadding + 1;
            var pixelsPerUnit = gradientScale * effect.FontSize / fontAsset.faceInfo.pointSize;

            newMaterialPreset.EnableKeyword("RATIOS_OFF");
            TrySetFloat(newMaterialPreset, "_ScaleRatioA", 1f);
            TrySetFloat(newMaterialPreset, "_ScaleRatioB", 1f);
            TrySetFloat(newMaterialPreset, "_ScaleRatioC", 1f);

            var faceDilate = 0f;
            TrySetKeyword(newMaterialPreset, "OUTLINE_ON", effect.Outline);
            if (effect.Outline)
            {
                var outlineWidth = effect.StrokeWidth / (2f * pixelsPerUnit);
                faceDilate = effect.StrokeAlign switch
                {
                    Node.StrokeAlign.OUTSIDE => outlineWidth,
                    Node.StrokeAlign.INSIDE => -outlineWidth,
                    _ => 0f
                };
                TrySetFloat(newMaterialPreset, "_OutlineWidth", outlineWidth);
                TrySetColor(newMaterialPreset, "_OutlineColor", effect.OutlineColor);
            }
            TrySetFloat(newMaterialPreset, "_FaceDilate", faceDilate);

            TrySetKeyword(newMaterialPreset, "UNDERLAY_ON", effect.Shadow);
            if (effect.Shadow)
            {
                // Figma shadows the stroked shape; the underlay starts from the dilated face
                TrySetFloat(newMaterialPreset, "_UnderlayOffsetX", effect.ShadowOffset.x / pixelsPerUnit);
                TrySetFloat(newMaterialPreset, "_UnderlayOffsetY", -effect.ShadowOffset.y / pixelsPerUnit);
                TrySetFloat(newMaterialPreset, "_UnderlayDilate",
                    (effect.StrokeOuterEdge + effect.ShadowSpread) / pixelsPerUnit - faceDilate);
                TrySetFloat(newMaterialPreset, "_UnderlaySoftness", effect.ShadowRadius / (2f * pixelsPerUnit));
                TrySetColor(newMaterialPreset, "_UnderlayColor", effect.ShadowColor);
            }

            AssetDatabase.CreateAsset(newMaterialPreset, $"{FigmaPaths.FigmaFontMaterialPresetsFolder}/{materialName}.mat");

            fontMapEntry.FontmaterialVariations.Add(new FontMaterialVariation
            {
                Name = materialName,
                MaterialPreset = newMaterialPreset
            });
            return newMaterialPreset;
        }

        /// <summary>
        ///     Named after the effect in design pixels rather than a running index, so re-importing the
        ///     same document overwrites the same files instead of leaving a renumbered trail behind.
        /// </summary>
        private static string MaterialPresetName(TMP_FontAsset fontAsset, TextEffect effect)
        {
            var materialName = fontAsset.name;
            if (effect.Outline)
                materialName += $"_o{Px(effect.StrokeWidth)}{effect.StrokeAlign.ToString()[0]}-{ToHex(effect.OutlineColor)}";
            if (effect.Shadow)
                materialName += $"_s{ToHex(effect.ShadowColor)}-{Px(effect.ShadowOffset.x)}x{Px(effect.ShadowOffset.y)}" +
                                $"r{Px(effect.ShadowRadius)}s{Px(effect.ShadowSpread)}";
            return materialName + $"@{Px(effect.FontSize)}";
        }

        private static string Px(float value) =>
            (Mathf.Round(value * 100f) / 100f).ToString("0.##", System.Globalization.CultureInfo.InvariantCulture);

        /// <summary>
        ///     A distance field only holds distances up to its atlas padding. An effect reaching further
        ///     reads past the glyph's cell, so the outline is cut and the shadow picks up the neighbouring
        ///     glyph. A dynamic font asset the bridge made gets the padding its texts need (its atlas is
        ///     rebuilt); any other font asset is left as it is, with a warning.
        /// </summary>
        private static void EnsureEffectPadding(FigmaFontMapEntry fontMapEntry)
        {
            var fontAsset = fontMapEntry.FontAsset;
            if (fontAsset == null || fontMapEntry.EffectReachPerEm <= 0f) return;
            var required = Mathf.CeilToInt(fontMapEntry.EffectReachPerEm * fontAsset.faceInfo.pointSize) + 1;
            if (fontAsset.atlasPadding >= required) return;

            var path = AssetDatabase.GetAssetPath(fontAsset);
            var madeByBridge = path.StartsWith(FigmaPaths.FigmaFontsFolder + "/", System.StringComparison.Ordinal);
            if (!madeByBridge || fontAsset.atlasPopulationMode != AtlasPopulationMode.Dynamic)
            {
                Debug.LogWarning($"[FontManager] '{fontAsset.name}' has atlas padding {fontAsset.atlasPadding}, but its " +
                                 $"text strokes and shadows reach {required - 1} texels: they will be cut. Rebuild the " +
                                 $"font asset with padding {required} or more.");
                return;
            }

            var serializedFont = new SerializedObject(fontAsset);
            serializedFont.FindProperty("m_AtlasPadding").intValue = required;
            serializedFont.ApplyModifiedPropertiesWithoutUndo();
            fontAsset.ClearFontAssetData(true);
            fontAsset.material.SetFloat("_GradientScale", required + 1);
            EditorUtility.SetDirty(fontAsset);
            Debug.Log($"[FontManager] '{fontAsset.name}': atlas padding raised to {required} for its text strokes and shadows");
        }

        private static string ToHex(Color color)
        {
            return ColorUtility.ToHtmlStringRGBA(color).ToLowerInvariant();
        }

        private static Color Quantise(Color color)
        {
            return (Color)(Color32)color;
        }

        // A font asset may carry any TMP shader, and Bitmap variants lack the SDF properties and
        // keywords. Setting a keyword that a shader does not declare throws, so every write is guarded.
        private static void TrySetKeyword(Material material, string keyword, bool enabled)
        {
            var localKeyword = material.shader.keywordSpace.FindKeyword(keyword);
            if (!localKeyword.isValid) return;
            material.SetKeyword(localKeyword, enabled);
        }

        private static void TrySetFloat(Material material, string property, float value)
        {
            if (material.HasProperty(property)) material.SetFloat(property, value);
        }

        private static void TrySetColor(Material material, string property, Color value)
        {
            if (material.HasProperty(property)) material.SetColor(property, value);
        }
    }
}
