using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEngine;

namespace UnityFigmaBridge.Editor.FigmaApi
{
    /// <summary>
    ///     One row of <see cref="Settings.UnityFigmaBridgeSettings.ExcludedSubtrees"/>: a subtree of a screen that is
    ///     mock art for the artist (a sample board, a battle background, a scene picture the game draws itself) and
    ///     must not reach the project. Both fields take <c>*</c> and <c>?</c> wildcards and ignore case.
    /// </summary>
    [Serializable]
    public class FigmaSubtreeExclusion
    {
        [Tooltip("Tên frame màn hình áp dụng, có * và ?. Để trống = mọi màn.\nVí dụ: Screen-Battle*CutIn*")]
        public string ScreenPattern = "";

        [Tooltip("Đường dẫn tên node tính từ frame màn hình, ngăn bằng /, mỗi đoạn có * và ?.\nVí dụ: World hoặc Main/SceneBg")]
        public string NodePath = "";
    }

    /// <summary>
    ///     Drops the subtrees named by <see cref="FigmaSubtreeExclusion"/> rows from the parsed document, as the
    ///     <c>[ignore]</c> marker does, but chosen in the project instead of renamed in Figma: nothing downstream
    ///     (image fills, server renders, prefabs, the Visual Check containers) sees them. The cached JSON keeps
    ///     them, so a row removed later brings them back on the next offline re-import.
    /// </summary>
    public static class SubtreeExclusions
    {
        private const int MaxReportedPaths = 40;

        /// <summary>
        ///     <see cref="Apply(FigmaFile,IList{FigmaSubtreeExclusion},string,bool)"/> with the rows of
        ///     <paramref name="settings"/>. Called on the main thread wherever a document is read for an import, an
        ///     offline plan, the post-processors or the Visual Check, so all of them see the same tree.
        /// </summary>
        public static List<string> Apply(FigmaFile file, Settings.UnityFigmaBridgeSettings settings, bool report = true) =>
            settings == null ? new List<string>() : Apply(file, settings.ExcludedSubtrees, settings.ScreensPageName, report);

        /// <summary>Remove every matched subtree. Returns <c>Screen/Path</c> of each one removed.</summary>
        public static List<string> Apply(FigmaFile file, IList<FigmaSubtreeExclusion> rules, string screensPageName,
            bool report = true) => Run(file, rules, screensPageName, true, report);

        /// <summary>What <see cref="Apply"/> would remove, without touching the document (for tools and bots).</summary>
        public static List<string> Preview(FigmaFile file, IList<FigmaSubtreeExclusion> rules, string screensPageName) =>
            Run(file, rules, screensPageName, false, false);

        private static List<string> Run(FigmaFile file, IList<FigmaSubtreeExclusion> rules, string screensPageName,
            bool remove, bool report)
        {
            var removed = new List<string>();
            var active = rules?.Where(rule => rule != null && !string.IsNullOrWhiteSpace(rule.NodePath)).ToList();
            if (file?.document == null || active == null || active.Count == 0) return removed;

            foreach (var screen in FigmaDataUtils.GetScreenNodes(file, screensPageName))
            {
                foreach (var rule in active)
                {
                    if (!Matches(rule.ScreenPattern, screen.name, true)) continue;
                    var segments = rule.NodePath.Split('/').Select(segment => segment.Trim()).Where(s => s.Length > 0).ToArray();
                    if (segments.Length == 0) continue;
                    RemoveMatches(screen, segments, 0, screen.name, remove, removed);
                }
            }
            if (report && removed.Count > 0)
            {
                var listed = string.Join(", ", removed.Take(MaxReportedPaths));
                var rest = removed.Count > MaxReportedPaths ? $", and {removed.Count - MaxReportedPaths} more" : "";
                Debug.Log($"[FigmaBridge] {removed.Count} subtree(s) left out by ExcludedSubtrees: {listed}{rest}");
            }
            return removed;
        }

        private static void RemoveMatches(Node parent, string[] segments, int depth, string path, bool remove, List<string> removed)
        {
            if (parent.children == null) return;
            var last = depth == segments.Length - 1;
            var kept = new List<Node>(parent.children.Length);
            foreach (var child in parent.children)
            {
                if (child == null) continue;
                if (!Matches(segments[depth], child.name, false))
                {
                    kept.Add(child);
                    continue;
                }
                var childPath = $"{path}/{child.name}";
                if (last)
                {
                    removed.Add(childPath);
                    if (!remove) kept.Add(child);
                    continue;
                }
                RemoveMatches(child, segments, depth + 1, childPath, remove, removed);
                kept.Add(child);
            }
            if (remove && kept.Count != parent.children.Length) parent.children = kept.ToArray();
        }

        /// <summary>Whole-name wildcard match, case ignored; an empty pattern matches only when <paramref name="emptyMatchesAll"/>.</summary>
        public static bool Matches(string pattern, string name, bool emptyMatchesAll)
        {
            if (string.IsNullOrWhiteSpace(pattern)) return emptyMatchesAll;
            if (name == null) return false;
            var regex = "^" + Regex.Escape(pattern.Trim()).Replace("\\*", ".*").Replace("\\?", ".") + "$";
            return Regex.IsMatch(name.Trim(), regex, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
        }
    }
}
