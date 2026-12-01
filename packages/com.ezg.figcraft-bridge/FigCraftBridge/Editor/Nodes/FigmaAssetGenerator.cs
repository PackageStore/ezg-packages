using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using FigCraftBridge.Editor.Components;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.NineSlice;
using FigCraftBridge.Editor.PostProcess;
using FigCraftBridge.Editor.PrototypeFlow;
using FigCraftBridge.Editor.Utils;
using FigCraftBridge.Runtime.UI;
using Object = UnityEngine.Object;

namespace FigCraftBridge.Editor.Nodes
{
    /// <summary>
    /// Root generator for figma file/document. Constructs a native UI system and all assets
    /// </summary>
    public static class FigmaAssetGenerator
    {
        /// <summary>
        /// Builds a native unity UI given input figma data
        /// </summary>
        /// <param name="rootCanvas">Root canvas for generation</param>
        /// <param name="figmaImportProcessData"></param>
        public static void BuildFigmaFile(Canvas rootCanvas, FigmaImportProcessData figmaImportProcessData)
        {
            // Save prefab for each page
            var downloadPageIdList = figmaImportProcessData.SelectedPagesForImport.Select(p => p.id).ToList();
            StablePrefabSave.RestoreAllDeferred();
            
            FigmaImportTimer.Begin("Build nodes (GameObjects from Figma nodes)");
            // Cycle through all pages and create
            var scope = figmaImportProcessData.ImportScope;
            var createdPages = new List<(Node,GameObject)>();
            foreach (var figmaCanvasNode in figmaImportProcessData.SourceFile.document.children)
            {
                if (scope != null && !scope.HasRootOnPage(figmaCanvasNode.id)) continue;
                bool includedPageObject = downloadPageIdList.Contains(figmaCanvasNode.id);
                EditorUtility.DisplayProgressBar(FigCraftBridgeImporter.PROGRESS_BOX_TITLE, $"Generating Page {figmaCanvasNode.name} ", 0);
                var pageGameObject = BuildFigmaPage(figmaCanvasNode, rootCanvas.transform as RectTransform, figmaImportProcessData,includedPageObject);
                createdPages.Add((figmaCanvasNode,pageGameObject));
                // Saved before the next page: a component saved later then has no old screen prefab
                // nesting it to import again
                SaveDeferredScreens(figmaImportProcessData);
            }
            
            // Save prefab for each page. A partial build would leave a page prefab holding only the selection.
            if (scope == null)
            {
                for (var i = 0; i < createdPages.Count; i++)
                {
                    if (!downloadPageIdList.Contains(createdPages[i].Item1.id)) continue;
                   SaveFigmaPageAsPrefab(createdPages[i].Item1, createdPages[i].Item2,figmaImportProcessData);
                }
            }

            // Shape-only records made while the pages were built can now be tied to the screen or
            // component prefab their root was connected to - the roots are destroyed just below.
            foreach (var (record, root) in figmaImportProcessData.ShapeOnlyPendingRoots)
            {
                if (root == null) continue;
                var path = PrefabUtility.GetPrefabAssetPathOfNearestInstanceRoot(root);
                if (string.IsNullOrEmpty(path)) figmaImportProcessData.UnconnectedScreenRoots.TryGetValue(root, out path);
                if (!string.IsNullOrEmpty(path)) record.PrefabPath = path;
            }
            figmaImportProcessData.ShapeOnlyPendingRoots.Clear();

            if (figmaImportProcessData.DuplicateSiblingRenames.Count > 0)
            {
                Debug.LogWarning($"[FigmaAssetGenerator] {figmaImportProcessData.DuplicateSiblingRenames.Count} node(s) " +
                                 "shared a name with a sibling and were numbered (rename them in Figma to keep " +
                                 "bindings stable):\n  " + string.Join("\n  ", figmaImportProcessData.DuplicateSiblingRenames));
            }

            // Destroy all page objects
            foreach (var createdPage in createdPages)
            {
                Object.DestroyImmediate(createdPage.Item2);
            }
            
            // Instantiate all components
            ComponentManager.InstantiateAllComponentPrefabs(figmaImportProcessData);
            StablePrefabSave.RestoreAllDeferred();

            if (figmaImportProcessData.Settings.CollapseSliceGrids)
            {
                FigmaImportTimer.Begin("Collapse 9-slice grids");
                NineSlicePass.Run(figmaImportProcessData);
            }

            FigmaImportTimer.Begin("Sprite platform overrides");
            SpritePlatformOverride.ApplyToFolders(figmaImportProcessData.Settings,
                FigmaPaths.FigmaImageFillFolder, FigmaPaths.FigmaServerRenderedImagesFolder);

            FigmaImportTimer.Begin("Remove temporary components");
            // Remove all temporary components that were created along the way
            ComponentManager.RemoveAllTemporaryNodeComponents(figmaImportProcessData);
            
            FigmaImportTimer.Begin("Bind behaviours");
            // At the very end, we want to apply figmaNode behaviour where required
            BehaviourBindingManager.BindBehaviours(figmaImportProcessData);

            FigmaImportTimer.Begin("Post-process context and sidecars");
            var postProcessContext = PostProcessorRunner.BuildContext(figmaImportProcessData);
            // Hand the finished raw output to whatever the project plugged in
            PostProcessorRunner.Run(postProcessContext);
        }


        /// <summary>
        /// Builds an individual page (Canvas object in Figma API)
        /// </summary>
        /// <param name="pageNode"></param>
        /// <param name="parentTransform"></param>
        /// <param name="figmaImportProcessData"></param>
        /// <param name="includedPageObject"></param>
        /// <returns></returns>
        private static GameObject BuildFigmaPage(Node pageNode, RectTransform parentTransform,
            FigmaImportProcessData figmaImportProcessData, bool includedPageObject)
        {
           
            var pageGameObject = new GameObject(pageNode.name, typeof(RectTransform));
            var pageTransform = pageGameObject.transform as RectTransform;
            pageTransform.SetParent(parentTransform, false);
            
            // Setup transform for page
            pageTransform.pivot = new Vector2(0, 1);
            pageTransform.anchorMin = pageTransform.anchorMax = new Vector2(0, 1); // Top left
            
            // Generate all child nodes. 
            foreach (var childNode in pageNode.children)
            {
               
                if (CheckNodeValidForGeneration(childNode,figmaImportProcessData))
                    BuildFigmaNode(childNode, pageTransform, pageNode, 0, figmaImportProcessData, includedPageObject, false );
            }

            return pageGameObject;
        }

        private static bool CheckNodeValidForGeneration(Node node, FigmaImportProcessData figmaImportProcessData)
        {
            return figmaImportProcessData.Settings.GenerateNodesMarkedForExport || node.exportSettings == null || node.exportSettings.Length == 0;
        }


        /// <summary>
        /// Build an individual Figma Node - this can be of any type, eg FRAME, RECTANGLE, ELLIPSE, TEXT. Frames at depth 0 are treated as screens 
        /// </summary>
        /// <param name="figmaNode">The source figma node</param>
        /// <param name="parentTransform">The parent transform figmaNode</param>
        /// <param name="parentFigmaNode">The parent figma node</param>
        /// <param name="nodeRecursionDepth">Depth of recursion</param>
        /// <param name="figmaImportProcessData"></param>
        /// <param name="includedPageObject"></param>
        /// <param name="withinComponentDefinition"></param>
        /// <returns></returns>
        /// <exception cref="ArgumentOutOfRangeException"></exception>
        internal static GameObject BuildFigmaNode(Node figmaNode, RectTransform parentTransform,  Node parentFigmaNode,
            int nodeRecursionDepth, FigmaImportProcessData figmaImportProcessData,bool includedPageObject, bool withinComponentDefinition)
        {
            var scope = figmaImportProcessData.ImportScope;
            if (scope != null && !scope.Builds(figmaNode.id)) return null;

            // Create a gameObject for this figma node and parent to parent transform
            var nodeGameObject = new GameObject(figmaNode.name, typeof(RectTransform));
            nodeGameObject.transform.SetParent(parentTransform, false);
            var nodeRectTransform = nodeGameObject.transform as RectTransform;
            if (figmaImportProcessData.Settings.NumberDuplicateSiblings)
                NumberDuplicateSibling(nodeGameObject, parentTransform, figmaImportProcessData);

            // In some cases we want nodes to be substituted a server-rendered bitmap. Check to see if this is needed
            var matchingServerRenderEntry = figmaImportProcessData.ServerRenderNodes.FirstOrDefault((testNode) => testNode.SourceNode.id == figmaNode.id);

            // Apply transform. For server render entries, use absolute bounding box
            if (matchingServerRenderEntry!=null) NodeTransformManager.ApplyAbsoluteBoundsFigmaTransform(nodeRectTransform, figmaNode, parentFigmaNode,nodeRecursionDepth >0, figmaImportProcessData.Settings);
            else NodeTransformManager.ApplyFigmaTransform(nodeRectTransform, figmaNode, parentFigmaNode,nodeRecursionDepth >0, figmaImportProcessData.Settings);

            // Add on a figmaNode to store the reference to the FIGMA figmaNode id
            var figmaNodeMarker = nodeGameObject.AddComponent<FigmaNodeObject>();
            figmaNodeMarker.NodeId=figmaNode.id;
            figmaNodeMarker.ServerRendered = matchingServerRenderEntry != null;

            // If this is a Figma mask object we'll add a mask component (but dont render) 
            if (figmaNode.isMask)
            {
                var mask=nodeGameObject.AddComponent<Mask>();
                mask.showMaskGraphic = false;
            }
            
            // For component instances, we want to check if there is an existing definition
            // If so, we wont create the full node, but mark it with a "component node marker" component
            // At a later stage, we'll replace with an instantiated prefab and apply properties.
            // A rendered mask instance stays its own render (FigmaDataUtils.IsRenderedMask).
            if (figmaNode.type == NodeType.INSTANCE &&
                !(matchingServerRenderEntry != null && FigmaDataUtils.IsRenderedMask(figmaNode)))
            {
                if (!figmaImportProcessData.ComponentData.MissingComponentDefinitionsList.Contains(figmaNode.componentId))
                {
                    // Attach a placeholder transform and component which will get replaced on second pass
                   nodeGameObject.AddComponent<FigmaComponentNodeMarker>().Initialise(figmaNode.id, parentFigmaNode.id, figmaNode.componentId);
                   return nodeGameObject;
                }
                // Otherwise we assume we are missing the definition, so just create as normal
            }

            if (figmaNode.type == NodeType.COMPONENT) withinComponentDefinition = true;
            
            if (matchingServerRenderEntry!=null)
            {
                var renderImage = nodeGameObject.AddComponent<Image>();
                renderImage.sprite = AssetDatabase.LoadAssetAtPath<Sprite>(FigmaPaths.GetPathForServerRenderedImage(figmaNode.id,figmaImportProcessData.ServerRenderNodes));
                renderImage.type = SlicedIfBordered(renderImage.sprite);
                if (SolidTint.TryGetEntryTint(figmaNode.id, figmaImportProcessData.ServerRenderNodes, out var tint)) renderImage.color = tint;

                // This could be a button, so check for prototype functionality
                PrototypeFlowManager.ApplyPrototypeFunctionalityToNode(figmaNode, nodeGameObject, figmaImportProcessData);

                // If this is a component, we want to generate a prefab, to be used to link to instances later
                if (figmaNode.type == NodeType.COMPONENT)
                    ComponentManager.GenerateComponentAssetFromNode(figmaNode, parentFigmaNode, nodeGameObject, figmaImportProcessData);

                if (!figmaNode.visible) nodeGameObject.SetActive(false);
                return nodeGameObject;
            }
            
            // Create any required unity components for this figmaNode. We separate out application of properties to a separate method
            FigmaNodeManager.CreateUnityComponentsForNode(nodeGameObject, figmaNode,figmaImportProcessData);
            
            // Apply properties for this figmaNode
            FigmaNodeManager.ApplyUnityComponentPropertiesForNode(nodeGameObject,figmaNode,figmaImportProcessData);
            
            // Apply effects for this figmaNode (if there is an effects node. Some dont have this (eg SECTION)
            if (figmaNode.effects!=null) EffectManager.ApplyAllFigmaEffectsToUnityNode(nodeGameObject,figmaNode,figmaImportProcessData);
            
            // Apply layout properties to this node as required (eg vertical layout groups etc). This also implements scrolling
            FigmaLayoutManager.ApplyLayoutPropertiesForNode(nodeGameObject,figmaNode,figmaImportProcessData,out var scrollContentGameObject);
            ClipContentMask.Apply(nodeGameObject, figmaNode, figmaImportProcessData, figmaImportProcessData.ScreenNodeIds.Contains(figmaNode.id));
            
            // Build children for this node, if they exist
            if (figmaNode.children != null)
            {
                // We'll track any active masking when building child nodes, as masked nodes need to be parented
                Mask activeMaskObject=null;
                foreach (var childNode in figmaNode.children)
                {
                    var childGameObject = BuildFigmaNode(childNode, nodeRectTransform, figmaNode,
                        nodeRecursionDepth + 1, figmaImportProcessData,includedPageObject, withinComponentDefinition);
                    if (childGameObject == null) continue;
                    AutoLayout.ApplyChild(childGameObject, childNode, figmaNode, figmaImportProcessData);
                    // Check if this object has a mask component. If so, set as the active mask component
                    // Only a "Use as mask" layer masks its siblings; a clipping frame's Mask masks its own children
                    var childGameObjectMask = childNode.isMask ? childGameObject.GetComponent<Mask>() : null;
                    if (childGameObjectMask != null) activeMaskObject = childGameObjectMask;
                    else
                    {
                        // If there is a current mask object Parent this object to the current mask object and keep current transition
                        if (activeMaskObject != null) childGameObject.transform.SetParent(activeMaskObject.transform, true);
                        // If there is an active scroll content object (generated by layout properties), parent to that object instead
                        if (scrollContentGameObject!=null) childGameObject.transform.SetParent(scrollContentGameObject.transform, true);
                    }
                    // "First on top": the first child must draw last
                    if (figmaNode.itemReverseZIndex) childGameObject.transform.SetAsFirstSibling();
                }
                OuterStroke.KeepAboveChildren(nodeGameObject, figmaNode);
            }
            
            // For a final step on creation of scroll content. If the node doesnt use layout, we need to resize to fit all the generated children
            if (scrollContentGameObject != null && figmaNode.layoutMode == Node.LayoutMode.NONE)
            {
                // We do this by calculating the merged bounds of all child nodes
                var boundsRect = NodeTransformManager.GetRelativeBoundsForAllChildNodes(figmaNode);
                ((RectTransform)scrollContentGameObject.transform).sizeDelta = new Vector2(boundsRect.xMax, boundsRect.yMax);
            }
            
            // Apply prototype elements for this figmaNode
            // This needs to be done AFTER children as some children will be needed for some button variations
            PrototypeFlowManager.ApplyPrototypeFunctionalityToNode(figmaNode ,nodeGameObject, figmaImportProcessData);

            switch (figmaNode.type)
            {
                // If the parent is either a canvas or section, treat as a flowScreen and create a prefab. Only do this if it's on a generated page
                case NodeType.FRAME:
                    if (IsImportedScreen(figmaNode, includedPageObject, figmaImportProcessData))
                        SaveFigmaScreenAsPrefab(figmaNode, parentFigmaNode, nodeRectTransform, figmaImportProcessData);
                    break;
                // For the originally defined components, save as a prefab to be used for later instantiation
                case NodeType.COMPONENT:
                    // A component on the screens page is a screen too. Its instances still need the
                    // component prefab, so the screen prefab is saved from a copy made before that.
                    if (IsImportedScreen(figmaNode, includedPageObject, figmaImportProcessData))
                    {
                        var screenCopy = Object.Instantiate(nodeGameObject, nodeGameObject.transform.parent);
                        screenCopy.name = nodeGameObject.name;
                        // Out of the page until its deferred save, so no later sibling meets its name
                        screenCopy.transform.SetParent(null, false);
                        SaveFigmaScreenAsPrefab(figmaNode, parentFigmaNode, (RectTransform)screenCopy.transform, figmaImportProcessData,
                            destroyAfterSave: true);
                    }
                    ComponentManager.GenerateComponentAssetFromNode(figmaNode, parentFigmaNode, nodeGameObject, figmaImportProcessData);
                    break;
                case NodeType.SECTION:
                    RegisterFigmaSection(figmaNode, figmaImportProcessData);
                    break;
            }

            // If this node is visible, mark the game object is inactive
            if (!figmaNode.visible) nodeGameObject.SetActive(false);
            
            return nodeGameObject;
        }


        /// <summary>
        ///     A screen of an imported page that this import saves. A screen that only holds a selected
        ///     component is built as its container, and one reached only through an instance is a
        ///     component, not a screen.
        /// </summary>
        private static bool IsImportedScreen(Node figmaNode, bool includedPageObject, FigmaImportProcessData figmaImportProcessData)
        {
            if (!includedPageObject || !figmaImportProcessData.ScreenNodeIds.Contains(figmaNode.id)) return false;
            var scope = figmaImportProcessData.ImportScope;
            if (scope != null && (!scope.IsRoot(figmaNode.id) || scope.IsDependency(figmaNode.id))) return false;
            var screenNameCount = figmaImportProcessData.ScreenPrefabNameCounter.TryGetValue(figmaNode.name, out var nameCount) ? nameCount : 0;
            return FigmaPaths.GetPathForScreenPrefab(figmaNode, screenNameCount) != null;
        }

        /// <summary>A server render with a border keeps its corners at any instance size.</summary>
        public static Image.Type SlicedIfBordered(Sprite sprite)
        {
            return sprite != null && sprite.border != Vector4.zero ? Image.Type.Sliced : Image.Type.Simple;
        }

        /// <summary>
        /// Create a flowScreen prefab from a generated figma asset
        /// </summary>
        /// <param name="node"></param>
        /// <param name="parentNode"></param>
        /// <param name="screenRectTransform"></param>
        /// <param name="figmaImportProcessData"></param>
        private static void SaveFigmaScreenAsPrefab(Node node, Node parentNode,RectTransform screenRectTransform, FigmaImportProcessData figmaImportProcessData,
            bool destroyAfterSave = false)
        {
            var screenNameCount = figmaImportProcessData.ScreenPrefabNameCounter.TryGetValue(node.name, out var value)
                ? value : 0;
            
            // Increment count to ensure no naming collisions
            figmaImportProcessData.ScreenPrefabNameCounter[node.name] = screenNameCount + 1;

            // Nothing changes a screen's tree once it is built; the save waits for the end of its page
            figmaImportProcessData.DeferredScreenSaves.Add(new DeferredScreenSave
            {
                Node = node,
                ParentNode = parentNode,
                Root = screenRectTransform.gameObject,
                AssetPath = FigmaPaths.GetPathForScreenPrefab(node, screenNameCount),
                NameCount = screenNameCount,
                DestroyAfterSave = destroyAfterSave
            });
        }

        /// <summary>
        ///     Saves every screen of the page just built. The prefabs they replace get their names marked for
        ///     <see cref="StablePrefabSave"/> in one asset batch. An import of a selection saves the
        ///     screens unconnected in a second batch: no page prefab nests them, and Unity then imports
        ///     all of them once instead of refreshing the database after each.
        /// </summary>
        private static void SaveDeferredScreens(FigmaImportProcessData figmaImportProcessData)
        {
            var saves = figmaImportProcessData.DeferredScreenSaves;
            if (saves.Count == 0) return;
            using (FigmaImportTimer.Measure("Mark replaced screen prefabs (one batch)"))
                StablePrefabSave.MarkExistingPrefabs(saves.Select(save => (save.Root, save.AssetPath)).ToList());

            var batch = figmaImportProcessData.ImportScope != null;
            using (FigmaImportTimer.Measure(batch ? "Save screen prefabs (one batch)" : "Save screen prefabs"))
            {
                if (batch) AssetDatabase.StartAssetEditing();
                try
                {
                    foreach (var save in saves)
                    {
                        if (string.IsNullOrEmpty(save.AssetPath)) continue;
                        WriteScreenPrefab(save, connect: !batch, figmaImportProcessData);
                    }
                }
                finally
                {
                    if (batch) AssetDatabase.StopAssetEditing();
                }
            }

            foreach (var save in saves)
            {
                if (string.IsNullOrEmpty(save.AssetPath)) continue;
                var screenPrefab = batch ? AssetDatabase.LoadAssetAtPath<GameObject>(save.AssetPath) : save.Prefab;
                if (batch && screenPrefab != null) figmaImportProcessData.UnconnectedScreenRoots[save.Root] = save.AssetPath;
                RegisterScreenPrefab(save, screenPrefab, figmaImportProcessData);
                if (save.DestroyAfterSave) Object.DestroyImmediate(save.Root);
            }
            saves.Clear();
        }

        private static void WriteScreenPrefab(DeferredScreenSave save, bool connect, FigmaImportProcessData figmaImportProcessData)
        {
            var screenRectTransform = (RectTransform)save.Root.transform;
            // We want prefab to be stored with a default position, so reset and restore
            var current = screenRectTransform.anchoredPosition;
            screenRectTransform.anchoredPosition = Vector2.zero;
            if (GammaVertexColors.IsNeeded(figmaImportProcessData.Settings))
            {
                var unaware = GammaVertexColors.Apply(screenRectTransform.gameObject);
                if (unaware.Count > 0)
                    Debug.LogWarning($"[FigCraftBridge] {save.Node.name}: shader(s) that ignore Canvas.vertexColorAlwaysGammaSpace " +
                                     $"draw their vertex colour too bright on the screen's gamma canvas: {string.Join(", ", unaware)}");
            }
            // A page prefab (whole-file import) nests the connected screen. Otherwise the instance pass
            // opens every screen prefab and takes the name suffixes off there
            save.Prefab = connect
                ? StablePrefabSave.SaveAsPrefabAssetAndConnect(save.Root, save.AssetPath, InteractionMode.UserAction)
                : StablePrefabSave.SaveAsPrefabAssetDeferringNames(save.Root, save.AssetPath);
            // Restore original position
            screenRectTransform.anchoredPosition = current;
        }

        private static void RegisterScreenPrefab(DeferredScreenSave save, GameObject screenPrefab, FigmaImportProcessData figmaImportProcessData)
        {
            // If we are building the prototype flow, add this to the current flowScreen controller
            if (figmaImportProcessData.Settings.BuildPrototypeFlow)
            {
                figmaImportProcessData.PrototypeFlowController.RegisterFigmaScreen(new FigmaFlowScreen
                {
                    FigmaScreenPrefab = screenPrefab,
                    FigmaNodeId = save.Node.id,
                    FigmaScreenName = FigmaPaths.GetFileNameForNode(save.Node, save.NameCount),
                    // Store the section that this is part of (if applicable)
                    ParentSectionNodeId = save.ParentNode is { type: NodeType.SECTION } ? save.ParentNode.id : string.Empty
                });
            }

            figmaImportProcessData.ScreenPrefabs.Add(screenPrefab);
            var screenPrefabPath = AssetDatabase.GetAssetPath(screenPrefab);
            if (!string.IsNullOrEmpty(screenPrefabPath)) figmaImportProcessData.ScreenPrefabNodes[screenPrefabPath] = save.Node;
        }

        /// <summary>
        ///     Two siblings with one name cannot both be reached by name, so the later one becomes
        ///     Name_1, Name_2, ... in sibling order. Recorded for one summary warning per import.
        /// </summary>
        private static void NumberDuplicateSibling(GameObject nodeGameObject, RectTransform parentTransform, FigmaImportProcessData figmaImportProcessData)
        {
            var baseName = nodeGameObject.name;
            var hasDuplicate = false;
            for (var i = 0; i < parentTransform.childCount; i++)
            {
                var sibling = parentTransform.GetChild(i);
                if (sibling == nodeGameObject.transform) continue;
                if (sibling.name != baseName) continue;
                hasDuplicate = true;
                break;
            }
            if (!hasDuplicate) return;

            var suffix = 1;
            string candidate;
            do
            {
                candidate = $"{baseName}_{suffix++}";
            } while (parentTransform.Find(candidate) != null);

            nodeGameObject.name = candidate;
            figmaImportProcessData.DuplicateSiblingRenames.Add($"{parentTransform.name}/{baseName} -> {candidate}");
        }
        
        /// <summary>
        /// 
        /// </summary>
        /// <param name="node"></param>
        /// <param name="pageGameObject"></param>
        /// <param name="figmaImportProcessData"></param>
        private static void SaveFigmaPageAsPrefab(Node node, GameObject pageGameObject, FigmaImportProcessData figmaImportProcessData)
        {
           
            var pageNameCount = figmaImportProcessData.PagePrefabNameCounter.TryGetValue(node.name, out var value)
                ? value : 0;
            
            // Increment count to ensure no naming collisions
            figmaImportProcessData.PagePrefabNameCounter[node.name] = pageNameCount + 1;

            var pagePrefab = StablePrefabSave.SaveAsPrefabAssetAndConnect(pageGameObject,
                FigmaPaths.GetPathForPagePrefab(node,pageNameCount),InteractionMode.UserAction);
            figmaImportProcessData.PagePrefabs.Add(pagePrefab);
        }





        /// <summary>
        /// Registers a figma section. This is needed for flow controller to properly transition between sections
        /// </summary>
        /// <param name="node"></param>
        /// <param name="figmaImportProcessData"></param>
        private static void RegisterFigmaSection(Node node, FigmaImportProcessData figmaImportProcessData)
        {
            if (figmaImportProcessData.Settings.BuildPrototypeFlow)
            {
                
                // We want to find the default start point for this section
                var prototypeFlowStartNodeId = string.Empty;
                var prototypeFlowStartNodeName = string.Empty;
                // Search through all start points and see if they are a child of this section
                foreach (var flowStartId in figmaImportProcessData.PrototypeFlowStartPoints)
                {
                    var matchingNode = FigmaDataUtils.GetFigmaNodeInChildren(node, flowStartId);
                    if (matchingNode == null) continue;
                    // We've found a match
                    prototypeFlowStartNodeId = flowStartId;
                    prototypeFlowStartNodeName = matchingNode.name;
                }
                
                figmaImportProcessData.PrototypeFlowController.RegisterFigmaSection(new FigmaSection
                {
                    FigmaNodeId = node.id,
                    FigmaPrototypeFlowStartNodeId = prototypeFlowStartNodeId,
                    FigmaPrototypeFlowStartNodeName= prototypeFlowStartNodeName,
                    FigmaNodeName = node.name,
                });
            }
        }
    }

}