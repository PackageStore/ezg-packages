using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.TextCore;
using UnityEngine.TextCore.LowLevel;

namespace FigCraftBridge.Editor.Fonts
{
    public static class TextMeshProFontUtils
    {
        /// <summary>
        /// Printable ASCII, plus the characters TextMeshPro itself reaches for: no-break space,
        /// zero width space and ellipsis.
        /// </summary>
        public static IEnumerable<uint> BaseCharacterSet
        {
            get
            {
                for (uint unicode = 32; unicode <= 126; unicode++) yield return unicode;
                yield return 160;
                yield return 8203;
                yield return 8230;
            }
        }

        /// <summary>
        /// Adds every requested character to the font atlas. Returns the characters that are still
        /// not in the font after that - no glyph in the font file, or no room left in a single-atlas
        /// font - which is the only case TextMeshPro must fall back for.
        /// </summary>
        public static uint[] AddCharactersToFont(TMP_FontAsset tmpFontAsset, IEnumerable<uint> unicodes)
        {
            var wanted = unicodes.Distinct().ToArray();
            if (wanted.Length == 0) return System.Array.Empty<uint>();

            if (tmpFontAsset.atlasPopulationMode == AtlasPopulationMode.Static)
                return wanted.Where(unicode => !tmpFontAsset.HasCharacter((int)unicode)).ToArray();

            // Only ask for what the table does not hold yet. TMP_FontAsset.TryAddCharacters answers
            // `false` with the WHOLE request echoed back as "missing" whenever it had nothing to add
            // (every character already baked), so its out-parameter cannot be trusted on a re-import.
            // Control characters and TMP's synthesized ones (tab, line feed, zero width space...)
            // are already in the table after ReadFontAssetDefinition and never need a glyph.
            var toAdd = wanted.Where(unicode => !tmpFontAsset.HasCharacter((int)unicode)).ToArray();
            if (toAdd.Length == 0) return System.Array.Empty<uint>();

            tmpFontAsset.TryAddCharacters(toAdd, out _);

            // The character table is the source of truth: whatever TryAddCharacters could bake is in
            // it now, whatever it could not (no glyph, atlas full) is not.
            return toAdd.Where(unicode => !tmpFontAsset.HasCharacter((int)unicode)).ToArray();
        }

        private static readonly MethodInfo s_GetAllPairAdjustmentRecords = typeof(FontEngine).GetMethod(
            "GetAllPairAdjustmentRecords", BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic,
            null, Type.EmptyTypes, null);

        private static readonly FieldInfo s_SourceFontFileGuid = typeof(TMP_FontAsset).GetField(
            "m_SourceFontFileGUID", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);

        /// <summary>
        /// Fills an empty pair adjustment table (kerning) from the font file's GPOS pairs, for the glyphs the
        /// asset holds. TMP fills it itself only while it adds glyphs to a dynamic asset; a static asset baked
        /// without font features, or a dynamic one whose glyphs were added with features off, keeps it empty and
        /// sets kerned text wider than FigCraft. The font file is the asset's source font, else the file its
        /// asset's source GUID names (a static asset drops its source reference). Returns the pairs added,
        /// 0 when the table already had pairs or the file has none, -1 when no font file was found.
        /// </summary>
        public static int LoadKerningPairs(TMP_FontAsset fontAsset)
        {
            if (fontAsset == null) return -1;
            var table = fontAsset.fontFeatureTable;
            if (table == null || table.glyphPairAdjustmentRecords.Count > 0) return 0;

            var font = fontAsset.sourceFontFile;
            if (font == null)
            {
                foreach (var guid in new[] { s_SourceFontFileGuid?.GetValue(fontAsset) as string, fontAsset.creationSettings.sourceFontFileGUID })
                {
                    var guidPath = string.IsNullOrEmpty(guid) ? null : AssetDatabase.GUIDToAssetPath(guid);
                    if (!string.IsNullOrEmpty(guidPath)) font = AssetDatabase.LoadAssetAtPath<Font>(guidPath);
                    if (font != null) break;
                }
            }
            var fontPath = font != null ? AssetDatabase.GetAssetPath(font) : null;
            var unitsPerEm = string.IsNullOrEmpty(fontPath) ? 0 : UnitsPerEm(fontPath);
            if (unitsPerEm <= 0 || s_GetAllPairAdjustmentRecords == null) return -1;
            if (FontEngine.LoadFontFace(font, Mathf.RoundToInt(fontAsset.faceInfo.pointSize)) != FontEngineError.Success) return -1;

            if (!(s_GetAllPairAdjustmentRecords.Invoke(null, null) is GlyphPairAdjustmentRecord[] records) || records.Length == 0)
                return 0;

            var glyphs = new HashSet<uint>(fontAsset.glyphTable.Select(glyph => glyph.index));
            // GPOS values are in font units; TMP stores the first glyph's advance at the asset's sampling size.
            var emScale = fontAsset.faceInfo.pointSize / (float)unitsPerEm;
            var keys = new HashSet<uint>();
            foreach (var record in records)
            {
                var first = record.firstAdjustmentRecord;
                var second = record.secondAdjustmentRecord;
                if (!glyphs.Contains(first.glyphIndex) || !glyphs.Contains(second.glyphIndex)) continue;
                if (!keys.Add(second.glyphIndex << 16 | first.glyphIndex)) continue;
                var value = first.glyphValueRecord;
                value.xAdvance *= emScale;
                table.glyphPairAdjustmentRecords.Add(new GlyphPairAdjustmentRecord(
                    new GlyphAdjustmentRecord(first.glyphIndex, value), second));
            }
            if (keys.Count == 0) return 0;

            table.SortGlyphPairAdjustmentRecords();
            fontAsset.ReadFontAssetDefinition();
            EditorUtility.SetDirty(fontAsset);
            return keys.Count;
        }

        /// <summary><c>unitsPerEm</c> of the font file's <c>head</c> table (first face of a collection); 0 when unreadable.</summary>
        private static int UnitsPerEm(string fontPath)
        {
            try
            {
                var bytes = System.IO.File.ReadAllBytes(fontPath);
                int U16(int at) => bytes[at] << 8 | bytes[at + 1];
                long U32(int at) => (long)bytes[at] << 24 | (long)bytes[at + 1] << 16 | (long)bytes[at + 2] << 8 | bytes[at + 3];
                var offset = 0;
                if (bytes[0] == 't' && bytes[1] == 't' && bytes[2] == 'c' && bytes[3] == 'f') offset = (int)U32(12);
                var tables = U16(offset + 4);
                for (var i = 0; i < tables; i++)
                {
                    var record = offset + 12 + i * 16;
                    if (bytes[record] == 'h' && bytes[record + 1] == 'e' && bytes[record + 2] == 'a' && bytes[record + 3] == 'd')
                        return U16((int)U32(record + 8) + 18);
                }
            }
            catch (Exception)
            {
                // Not a readable sfnt file: no pairs are loaded.
            }
            return 0;
        }

        /// <summary>
        /// The characters no fallback draws either. TextMeshPro looks a missing character up in the
        /// font asset's fallback list, then the TMP Settings fallback list, then the TMP Settings
        /// default font, each with its own fallbacks; a dynamic fallback may bake the glyph on the way.
        /// </summary>
        public static uint[] NotInFallbacks(TMP_FontAsset tmpFontAsset, uint[] unicodes)
        {
            if (unicodes == null || unicodes.Length == 0) return System.Array.Empty<uint>();

            var fallbacks = new List<TMP_FontAsset>();
            if (tmpFontAsset.fallbackFontAssetTable != null) fallbacks.AddRange(tmpFontAsset.fallbackFontAssetTable);
            var settings = TMP_Settings.LoadDefaultSettings();
            if (settings != null)
            {
                if (TMP_Settings.fallbackFontAssets != null) fallbacks.AddRange(TMP_Settings.fallbackFontAssets);
                fallbacks.Add(TMP_Settings.defaultFontAsset);
            }

            return unicodes.Where(unicode => !fallbacks.Any(fallback => fallback != null && fallback != tmpFontAsset &&
                fallback.HasCharacters(char.ConvertFromUtf32((int)unicode), out uint[] _, true, true))).ToArray();
        }

        /// <summary>
        /// Expands a string into unicode code points, keeping surrogate pairs together.
        /// </summary>
        public static IEnumerable<uint> ToCodePoints(string text)
        {
            if (string.IsNullOrEmpty(text)) yield break;

            for (var i = 0; i < text.Length; i++)
            {
                if (i < text.Length - 1 && char.IsHighSurrogate(text[i]) && char.IsLowSurrogate(text[i + 1]))
                {
                    yield return (uint)char.ConvertToUtf32(text[i], text[i + 1]);
                    i++;
                    continue;
                }
                yield return text[i];
            }
        }
    }
}
