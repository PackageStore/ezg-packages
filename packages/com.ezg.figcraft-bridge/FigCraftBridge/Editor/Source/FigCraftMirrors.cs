using System.Collections.Generic;
using Newtonsoft.Json.Linq;

namespace FigCraftBridge.Editor.Source
{
    /// <summary>
    ///     figcraft-cli 0.21 saves the layers inside an instance as mirrors: <c>mirror: true</c>, the master layer in
    ///     <c>source</c> and only the layer's own values (overrides, size, transform). Without <c>type</c> and
    ///     <c>name</c> they read as nothing to every reader of <c>document.json</c>. <see cref="Resolve" /> fills each
    ///     mirror in from its source chain, as FigCraft reads it: the mirror's own values win, plugin data merges key by
    ///     key, a mirror that is an instance (<c>kind.type</c>) takes that type and its <c>component</c>, and a mirror
    ///     with its own characters keeps no runs of the master (their ranges fit the master's text).
    /// </summary>
    public static class FigCraftMirrors
    {
        const int MaxDepth = 64;
        static readonly HashSet<string> Structural = new HashSet<string> { "id", "parent", "children" };

        /// <summary>Resolves every mirror in <paramref name="document" />'s <c>nodes</c> in place; returns the document.</summary>
        public static JObject Resolve(JObject document)
        {
            if (!(document?["nodes"] is JObject nodes)) return document;
            var done = new Dictionary<string, JObject>();
            var mirrors = new List<string>();
            foreach (var property in nodes.Properties())
                if (IsMirror(property.Value as JObject)) mirrors.Add(property.Name);
            foreach (var key in mirrors) Full(nodes, key, done, 0);
            foreach (var pair in done) nodes[pair.Key] = pair.Value;
            return document;
        }

        static bool IsMirror(JObject node) => node?["mirror"] is JToken flag && flag.Type == JTokenType.Boolean && flag.Value<bool>();

        static JObject Full(JObject nodes, string key, Dictionary<string, JObject> done, int depth)
        {
            if (done.TryGetValue(key, out var hit)) return hit;
            if (!(nodes[key] is JObject node)) return null;
            if (!IsMirror(node) || depth > MaxDepth) return node;
            var merged = new JObject();
            var ownText = node["characters"] != null;
            if (node["source"] is JToken sourceId && sourceId.Type == JTokenType.Integer &&
                Full(nodes, sourceId.ToString(), done, depth + 1) is JObject source)
                foreach (var property in source.Properties())
                    if (!Structural.Contains(property.Name) && !(ownText && property.Name == "runs"))
                        merged[property.Name] = property.Value.DeepClone();
            var inherited = merged["plugin_data"] as JObject;
            foreach (var property in node.Properties()) merged[property.Name] = property.Value.DeepClone();
            if (inherited != null && node["plugin_data"] is JObject own)
            {
                var pluginData = (JObject)inherited.DeepClone();
                foreach (var property in own.Properties()) pluginData[property.Name] = property.Value.DeepClone();
                merged["plugin_data"] = pluginData;
            }
            if (node["kind"] is JObject kind && kind.Value<string>("type") is string type)
            {
                merged["type"] = type;
                if (kind["component"] != null) merged["component"] = kind["component"].DeepClone();
                if (kind["props"] != null) merged["props"] = kind["props"].DeepClone();
            }
            done[key] = merged;
            return merged;
        }
    }
}
