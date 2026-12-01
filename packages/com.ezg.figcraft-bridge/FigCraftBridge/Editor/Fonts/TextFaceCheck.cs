using System;
using System.Collections.Generic;
using FigCraftBridge.Editor.FigmaApi;

namespace FigCraftBridge.Editor.Fonts
{
    /// <summary>
    ///     Finds the characters of a text that Unity draws with another family than FigCraft. TMP draws a character
    ///     the mapped font asset lacks with the first fallback that has it (a game's title font whose digits come
    ///     from a body font, say), while FigCraft draws it in the layer's family unless a style run names another.
    ///     The two then show different glyphs, so the text is wider or narrower and shifts in its box.
    /// </summary>
    public static class TextFaceCheck
    {
        /// <summary>
        ///     Indexes (in code points) of the characters whose family in FigCraft (the run over it, else
        ///     <paramref name="family" />) is not the family Unity draws them with. <paramref name="drawingFamily" />
        ///     returns that family for a character, or null when no font asset has it (reported elsewhere).
        ///     White space is skipped: its advance differs little and no glyph shows.
        /// </summary>
        public static List<int> Mismatches(IReadOnlyList<uint> codePoints, string family, IReadOnlyList<FigCraftTextRun> runs,
            Func<uint, string> drawingFamily)
        {
            var result = new List<int>();
            for (var i = 0; i < codePoints.Count; i++)
            {
                var c = codePoints[i];
                if (c <= 0xFFFF && char.IsWhiteSpace((char)c)) continue;
                var drawn = drawingFamily(c);
                if (drawn == null) continue;
                if (!SameFamily(DesignFamily(i, family, runs), drawn)) result.Add(i);
            }
            return result;
        }

        /// <summary>The family of the run over <paramref name="index" />, else the layer's.</summary>
        public static string DesignFamily(int index, string family, IReadOnlyList<FigCraftTextRun> runs)
        {
            if (runs == null) return family;
            for (var r = runs.Count - 1; r >= 0; r--)
            {
                var run = runs[r];
                if (run != null && index >= run.start && index < run.end && !string.IsNullOrEmpty(run.fontFamily))
                    return run.fontFamily;
            }
            return family;
        }

        /// <summary>
        ///     One family by name, ignoring case, spaces, dashes and underscores; a family extended from another
        ///     ("Cinzel Viet" from "Cinzel") counts as the same.
        /// </summary>
        public static bool SameFamily(string a, string b)
        {
            var x = Normalise(a);
            var y = Normalise(b);
            if (x.Length == 0 || y.Length == 0) return true;
            return x.StartsWith(y, StringComparison.Ordinal) || y.StartsWith(x, StringComparison.Ordinal);
        }

        static string Normalise(string name) =>
            string.IsNullOrEmpty(name) ? string.Empty : name.ToLowerInvariant().Replace(" ", "").Replace("-", "").Replace("_", "");
    }
}
