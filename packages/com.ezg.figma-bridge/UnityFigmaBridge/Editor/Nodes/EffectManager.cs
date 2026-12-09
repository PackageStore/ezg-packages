using UnityEngine;
using UnityEngine.UI;
using UnityFigmaBridge.Editor.FigmaApi;

namespace UnityFigmaBridge.Editor.Nodes
{
    /// <summary>
    /// Applies effects to nodes where required. 
    /// </summary>
    public static class EffectManager
    {


        /// <summary>
        /// Apply all effects to a given node
        /// </summary>
        /// <param name="nodeGameObject"></param>
        /// <param name="node"></param>
        /// <param name="figmaImportProcessData"></param>
        public static void ApplyAllFigmaEffectsToUnityNode(GameObject nodeGameObject,Node node, 
            FigmaImportProcessData figmaImportProcessData)
        {
            // A stroke-only frame filled by a child casts its drop shadows from a child Image (ContentShadow)
            var contentShadow = node.type != NodeType.TEXT && ContentShadow.Applies(node);
            var dropShadowIndex = 0;
            foreach (var effect in node.effects)
            {
                if (contentShadow && effect.type == Effect.EffectType.DROP_SHADOW &&
                    ContentShadow.Apply(nodeGameObject, node, effect, dropShadowIndex++, figmaImportProcessData)) continue;
                ApplyEffectToUnityNode(nodeGameObject,node,effect,figmaImportProcessData);
            }
        }

        /// <summary>
        ///     Draws again, for one node inside a placed instance, the drop shadows the component drew as a
        ///     child Image (<see cref="ContentShadow"/>). That sprite is cut to the node's corner radius, so an
        ///     instance that overrides the radius kept the component's shadow: a card with radius 61 over a
        ///     shadow with radius 51 showed the background through a gap at both bottom corners, while the
        ///     instance's stroke and fills (built again from the instance's own data) followed the override.
        ///     A shadow cast through UI.Shadow copies the instance's own Image and needs nothing here.
        /// </summary>
        public static void ApplyInstanceContentShadows(GameObject nodeGameObject, Node node,
            FigmaImportProcessData figmaImportProcessData)
        {
            if (node.effects == null || node.type == NodeType.TEXT || !ContentShadow.Applies(node)) return;
            var dropShadowIndex = 0;
            foreach (var effect in node.effects)
                if (effect.type == Effect.EffectType.DROP_SHADOW)
                    ContentShadow.Apply(nodeGameObject, node, effect, dropShadowIndex++, figmaImportProcessData);
        }

        /// <summary>
        /// Applies an individual effect gto a unity node
        /// </summary>
        /// <param name="nodeGameObject"></param>
        /// <param name="node"></param>
        /// <param name="effect"></param>
        /// <param name="figmaImportProcessData"></param>
        private static void ApplyEffectToUnityNode(GameObject nodeGameObject,Node node,Effect effect, FigmaImportProcessData figmaImportProcessData)
        {
            switch (effect.type)
            {
                case Effect.EffectType.DROP_SHADOW:
                    switch (node.type)
                    {
                        case NodeType.TEXT:
                            // TMPro doesnt support shadows, this will be done via material preset
                            break;
                        case NodeType.DOCUMENT:
                        case NodeType.CANVAS:
                        case NodeType.FRAME:
                        case NodeType.GROUP:
                        case NodeType.VECTOR:
                        case NodeType.BOOLEAN_OPERATION:
                        case NodeType.STAR:
                        case NodeType.LINE:
                        case NodeType.ELLIPSE:
                        case NodeType.REGULAR_POLYGON:
                        case NodeType.RECTANGLE:
                        case NodeType.SLICE:
                        case NodeType.COMPONENT:
                        case NodeType.COMPONENT_SET:
                        case NodeType.INSTANCE:
                        case NodeType.STICKY:
                        case NodeType.SHAPE_WITH_TEXT:
                        case NodeType.CONNECTOR:
                        default:
                            var shadow = nodeGameObject.AddComponent<Shadow>();
                            shadow.effectDistance = new Vector2(effect.offset.x, -effect.offset.y);
                            shadow.effectColor = FigmaDataUtils.ToUnityColor(effect.color);
                            // TODO - Apply blur radius (will need better shadow implementation)
                            break;
                    }

                    break;
                case Effect.EffectType.INNER_SHADOW:
                case Effect.EffectType.LAYER_BLUR:
                case Effect.EffectType.BACKGROUND_BLUR:
                case Effect.EffectType.TEXTURE:
                case Effect.EffectType.NOISE:
                case Effect.EffectType.GLASS:
                case Effect.EffectType.UNKNOWN:
                    // Unsupported
                    break;
            }
        }
        
    }
}
