using UnityEngine;

namespace FigCraftBridge.Runtime.UI
{
    /// <summary>
    ///     The FigCraft layer a game node was skinned from (skin target mode). The skin matches layers to game nodes by
    ///     this id before their <c>unity</c> path tag, so a layer renamed or moved in FigCraft keeps its game node, and a
    ///     node whose layer was deleted is found (pruned with <c>--prune</c>). Holds data only; nothing reads it at run time.
    /// </summary>
    [DisallowMultipleComponent]
    [AddComponentMenu("")]
    public sealed class FigCraftNodeId : MonoBehaviour
    {
        /// <summary>Id of the FigCraft frame (screen) the layer belongs to.</summary>
        public long frame;

        /// <summary>Id of the FigCraft layer.</summary>
        public long id;

        /// <summary>The skin made this node (it was not in the game prefab).</summary>
        public bool created;

        private const long LEGACY_PAGE = 10_000_000L;

        /// <summary>
        ///     A layer id in today's numbering. figcraft-cli before 0.21 numbered a layer <c>page × 10⁷ + n</c> (20000532);
        ///     0.21 numbers the same layer <c>page &lt;&lt; 32 | n</c> (8589935124). Marks written before 0.21 hold the old
        ///     number, so a skin reads them through this to keep finding their layers.
        /// </summary>
        public static long Current(long id) =>
            id >= LEGACY_PAGE && id < 1L << 32 ? (id / LEGACY_PAGE) << 32 | id % LEGACY_PAGE : id;
    }
}
