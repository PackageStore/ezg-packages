using System.Collections.Generic;
using UnityEngine;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Runtime.UI;

namespace FigCraftBridge.Editor.Components
{
    /// <summary>
    ///     Component prefabs ordered so that every component comes after the components it places.
    ///     The overrides an instance sets inside a nested component (a number of a slot a card scales up,
    ///     28 -> 30) sit on that component's own placeholder objects. With the outer component connected
    ///     first, connecting the inner one later replaced those placeholders: the overrides were lost and
    ///     the outer prefab showed the master's values, while screens, connected after every component,
    ///     kept them. Document order decided it before.
    /// </summary>
    internal static class ComponentNesting
    {
        /// <summary><paramref name="prefabs"/> with every component after the ones it places; a cycle keeps the order it is met in.</summary>
        internal static List<GameObject> NestedFirst(List<GameObject> prefabs, FigmaImportProcessData figmaImportProcessData)
        {
            var ordered = new List<GameObject>(prefabs.Count);
            var visited = new HashSet<GameObject>();
            void Visit(GameObject prefab)
            {
                if (prefab == null || !visited.Add(prefab)) return;
                foreach (var marker in prefab.GetComponentsInChildren<FigmaComponentNodeMarker>(true))
                {
                    Visit(figmaImportProcessData.ComponentData.GetComponentPrefab(marker.ComponentId));
                    // The components this instance swaps in or holds in a slot are placed with it
                    if (figmaImportProcessData.NodeLookupDictionary.TryGetValue(marker.NodeId ?? "", out var instance))
                        VisitPlaced(instance);
                }
                ordered.Add(prefab);
            }
            void VisitPlaced(Node node)
            {
                if (node?.children == null) return;
                foreach (var child in node.children)
                {
                    if (child.type == NodeType.INSTANCE && !string.IsNullOrEmpty(child.componentId))
                        Visit(figmaImportProcessData.ComponentData.GetComponentPrefab(child.componentId));
                    VisitPlaced(child);
                }
            }
            foreach (var prefab in prefabs) Visit(prefab);
            return ordered;
        }
    }
}
