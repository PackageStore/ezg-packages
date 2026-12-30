using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Newtonsoft.Json.Linq;

namespace FigCraftBridge.Editor.Source
{
    /// <summary>Style runs of a text: from the archive to REST <c>characterStyleOverrides</c>.</summary>
    public static partial class FigCraftToRest
    {
        /// <summary>
        ///     <c>inspect_document</c> does not carry a text's style runs, so each text layer with runs gets
        ///     <c>figcraftRuns</c> from the archive (turned into the REST node's style overrides, and read by the font check).
        ///     Returns the number of layers filled.
        /// </summary>
        public static int FillTextRuns(JObject document, IReadOnlyDictionary<long, JArray> runs)
        {
            if (runs == null || runs.Count == 0) return 0;
            var filled = 0;
            void Walk(JObject node)
            {
                if (node.Value<string>("type") == "TEXT" && node["figcraftRuns"] == null && runs.TryGetValue(Id(node), out var value))
                {
                    node["figcraftRuns"] = value.DeepClone();
                    filled++;
                }
                foreach (var child in Children(node)) Walk(child);
            }
            foreach (var page in (document["pages"] as JArray ?? new JArray()).OfType<JObject>())
                foreach (var child in Children(page)) Walk(child);
            return filled;
        }

        /// <summary>
        ///     Layer id -> style runs (<c>start</c>, <c>end</c> in code points, and the run's style in the layer's own keys) of every text layer in an archive's
        ///     <c>document.json</c>; a layer inside an instance with no runs of its own and the master's characters
        ///     takes the master's (<c>source</c>) runs.
        /// </summary>
        public static Dictionary<long, JArray> ReadTextRuns(JObject archiveDocument)
        {
            var map = new Dictionary<long, JArray>();
            if (!(archiveDocument?["nodes"] is JObject nodes)) return map;
            JArray Own(JObject layer)
            {
                if (!(layer["runs"] is JArray runs) || runs.Count == 0) return null;
                var result = new JArray();
                foreach (var run in runs.OfType<JObject>())
                    result.Add(ArchiveRun(run));
                return result;
            }
            foreach (var property in nodes.Properties())
            {
                if (!(property.Value is JObject layer) || layer.Value<string>("type") != "text" ||
                    !long.TryParse(property.Name, out var id)) continue;
                var runs = Own(layer);
                if (runs == null && layer["runs"] == null && layer["source"] is JToken source && source.Type == JTokenType.Integer &&
                    nodes[source.Value<long>().ToString(CultureInfo.InvariantCulture)] is JObject master &&
                    master.Value<string>("characters") == layer.Value<string>("characters"))
                    runs = Own(master);
                if (runs != null) map[id] = runs;
            }
            return map;
        }

        /// <summary>One archive run (<c>font_size</c>, <c>line_height: {unit, value}</c>) in the keys a layer of <c>inspect_document</c> has.</summary>
        static JObject ArchiveRun(JObject run)
        {
            var style = run["style"] as JObject ?? new JObject();
            var result = new JObject
            {
                ["start"] = run.Value<int?>("start") ?? 0,
                ["end"] = run.Value<int?>("end") ?? 0,
                ["fontFamily"] = style["font_family"]?.Type == JTokenType.String ? style.Value<string>("font_family") : string.Empty,
            };
            if (style["font_style"]?.Type == JTokenType.String) result["fontStyle"] = style["font_style"];
            if (style["font_size"]?.Type is JTokenType.Integer or JTokenType.Float) result["fontSize"] = style["font_size"];
            if (style["line_height"] is JObject lineHeight) result["lineHeight"] = Measure(lineHeight);
            if (style["letter_spacing"] is JObject letterSpacing) result["letterSpacing"] = Measure(letterSpacing);
            if (style["fills"] is JArray fills) result["fills"] = fills.DeepClone();
            return result;
        }

        /// <summary><c>{unit: percent, value: 5}</c> as "5%", pixels as a number, auto as "auto".</summary>
        static JToken Measure(JObject measure)
        {
            var value = measure.Value<double?>("value") ?? 0d;
            return measure.Value<string>("unit") switch
            {
                "percent" => value.ToString("R", CultureInfo.InvariantCulture) + "%",
                "pixels" => value,
                _ => "auto",
            };
        }

        static readonly string[] RunStyleKeys = { "fontStyle", "fontSize", "lineHeight", "letterSpacing" };
        static readonly string[] OverrideKeys = { "fontWeight", "italic", "fontSize", "letterSpacing", "lineHeightPx" };

        /// <summary>
        ///     Puts the runs on the REST node: <c>figcraftRuns</c> for the font check, and, when a run draws in
        ///     another size, weight, spacing or colour than the layer, <c>characterStyleOverrides</c> (one entry per
        ///     UTF-16 unit; FigCraft counts code points) into <c>styleOverrideTable</c>. A run that only sets
        ///     another family changes nothing here: the import draws one font per text.
        /// </summary>
        static void StyleRuns(JObject raw, JArray runs, JObject node)
        {
            node["figcraftRuns"] = runs.DeepClone();
            var offsets = CodeUnitOffsets(node.Value<string>("characters"));
            var overrides = new int[offsets[offsets.Count - 1]];
            var table = new JObject();
            foreach (var run in runs.OfType<JObject>())
            {
                if (!(RunOverride(raw, run, node) is JObject style)) continue;
                var id = table.Count + 1;
                table[id.ToString(CultureInfo.InvariantCulture)] = style;
                var end = offsets[Math.Clamp(run.Value<int>("end"), 0, offsets.Count - 1)];
                for (var i = offsets[Math.Clamp(run.Value<int>("start"), 0, offsets.Count - 1)]; i < end; i++) overrides[i] = id;
            }
            if (table.Count == 0) return;
            node["characterStyleOverrides"] = new JArray(overrides);
            node["styleOverrideTable"] = table;
        }

        /// <summary>The run's whole style in REST fields, or null when it draws like the layer.</summary>
        static JObject RunOverride(JObject raw, JObject run, JObject node)
        {
            var styled = new JObject();
            foreach (var key in RunStyleKeys)
                if ((run[key] ?? raw[key]) is JToken value) styled[key] = value.DeepClone();
            var runStyle = TextStyle(styled);
            var layerStyle = (JObject)node["style"];
            var result = new JObject();
            var differs = false;
            foreach (var key in OverrideKeys)
            {
                result[key] = runStyle[key];
                differs |= !SameValue(runStyle[key], layerStyle[key]);
            }
            if (run["fills"] is JArray fills)
            {
                result["fills"] = Paints(fills);
                differs |= !JToken.DeepEquals(result["fills"], node["fills"]);
            }
            return differs ? result : null;
        }

        static bool SameValue(JToken a, JToken b) =>
            a.Type is (JTokenType.Float or JTokenType.Integer) && b.Type is (JTokenType.Float or JTokenType.Integer)
                ? Math.Abs(a.Value<float>() - b.Value<float>()) < 1e-3f
                : JToken.DeepEquals(a, b);

        /// <summary>UTF-16 offset of each code point of <paramref name="characters"/>, its length last.</summary>
        static List<int> CodeUnitOffsets(string characters)
        {
            var offsets = new List<int>();
            for (var i = 0; i < characters.Length; i += char.IsSurrogatePair(characters, i) ? 2 : 1) offsets.Add(i);
            offsets.Add(characters.Length);
            return offsets;
        }
    }
}
