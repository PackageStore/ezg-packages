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
        public int frame;

        /// <summary>Id of the FigCraft layer.</summary>
        public int id;

        /// <summary>The skin made this node (it was not in the game prefab).</summary>
        public bool created;
    }
}
