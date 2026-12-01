using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace FigCraftBridge.Editor.Source
{
    /// <summary>
    ///     FigCraft breaks a fixed width text once its one-line width passes the box, also when the box holds one line.
    ///     TMP's advances differ a little from FigCraft's, so a text a few percent wider than its box cannot be told
    ///     from TMP alone. FigCraft is asked instead: each candidate is set to auto width, its width read from the
    ///     result, and the step undone. The width lands on the REST node as <c>figcraftLineWidth</c>, so the cached
    ///     document carries it to an offline import.
    /// </summary>
    internal static class TextLineWidths
    {
        public const string Field = "figcraftLineWidth";

        /// <summary>Layers per call: set_properties returns at most this many updated layers.</summary>
        private const int ChunkSize = 20;

        /// <summary>Box heights below this many font sizes can hold one line only (FigmaNodeManager.IsSingleLineBox, generous).</summary>
        private const float SingleLineHeightFactor = 2.85f;

        private static readonly char[] BreakChars = { ' ', '-', '–', '—', '/' };

        /// <returns>Texts measured.</returns>
        public static int Measure(FigCraftCli cli, Func<JObject, JObject> withDocument, IReadOnlyDictionary<string, JObject> restNodes,
            IReadOnlyDictionary<string, long> layerIds, TimeSpan timeout)
        {
            var candidates = new List<(long layer, JObject node)>();
            foreach (var pair in restNodes)
                if (IsCandidate(pair.Value) && layerIds.TryGetValue(pair.Key, out var layer)) candidates.Add((layer, pair.Value));
            if (candidates.Count == 0) return 0;

            var widths = new Dictionary<long, float>();
            var layers = candidates.Select(c => c.layer).Distinct().ToList();
            for (var start = 0; start < layers.Count; start += ChunkSize)
            {
                var chunk = layers.Skip(start).Take(ChunkSize).ToList();
                // A read-only layer (a library main copied in) fails the whole call: then one by one
                if (TryMeasure(cli, withDocument, chunk, timeout, widths)) continue;
                foreach (var layer in chunk) TryMeasure(cli, withDocument, new List<long> { layer }, timeout, widths);
            }

            var measured = 0;
            foreach (var (layer, node) in candidates)
            {
                if (!widths.TryGetValue(layer, out var width)) continue;
                node[Field] = width;
                measured++;
            }
            if (measured < candidates.Count)
                Debug.Log($"[FigCraftBridge] {candidates.Count - measured} of {candidates.Count} fixed width text(s) could not be " +
                          "measured in FigCraft (read-only library layers): their line break is guessed from TMP.");
            return measured;
        }

        private static bool IsCandidate(JObject node)
        {
            if (node.Value<string>("type") != "TEXT") return false;
            var style = node["style"] as JObject;
            var resize = style?.Value<string>("textAutoResize");
            if (resize != null && resize != "NONE" && resize != "TRUNCATE") return false;
            var characters = node.Value<string>("characters");
            if (string.IsNullOrEmpty(characters) || characters.IndexOf('\n') >= 0 || characters.Trim().IndexOfAny(BreakChars) < 0) return false;
            var height = node["size"]?.Value<float?>("y") ?? 0f;
            var fontSize = style?.Value<float?>("fontSize") ?? 0f;
            return height > 0f && fontSize > 0f && height < fontSize * SingleLineHeightFactor;
        }

        private static bool TryMeasure(FigCraftCli cli, Func<JObject, JObject> withDocument, List<long> layers, TimeSpan timeout,
            Dictionary<long, float> widths)
        {
            JToken result;
            try
            {
                result = cli.Call("set_properties", withDocument(new JObject
                {
                    ["ids"] = new JArray(layers),
                    ["props"] = new JObject { ["textAutoResize"] = "widthAndHeight" },
                    ["fields"] = new JArray("width"),
                }), timeout);
            }
            catch (FigCraftCliException)
            {
                return false;
            }
            try
            {
                foreach (var node in (result?["nodes"] as JArray ?? new JArray()).OfType<JObject>())
                {
                    var id = node.Value<long?>("id");
                    var width = node.Value<float?>("width");
                    if (id.HasValue && width is > 0f) widths[id.Value] = width.Value;
                }
            }
            finally
            {
                cli.Call("undo", withDocument(new JObject()), timeout);
            }
            return true;
        }
    }
}
