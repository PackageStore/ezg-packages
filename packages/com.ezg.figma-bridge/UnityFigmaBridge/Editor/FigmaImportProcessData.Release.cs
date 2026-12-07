namespace UnityFigmaBridge.Editor
{
    public partial class FigmaImportProcessData
    {
        /// <summary>
        ///     Drops everything the import collected once its prefabs are saved: the lookups over the
        ///     document's nodes, the scope, the lists of prefabs and records. A reference to this object
        ///     that outlives the import (a post-processor's field, a callback) then holds nothing large.
        /// </summary>
        public void Release()
        {
            SourceFile = null;
            ImportScope = null;
            ComponentData = null;
            FontMap = null;
            ServerRenderNodes?.Clear();
            PagePrefabs?.Clear();
            ScreenPrefabs?.Clear();
            ScreenPrefabNodes?.Clear();
            SelectedPagesForImport?.Clear();
            NodeLookupDictionary?.Clear();
            NodeParentLookup?.Clear();
            InstanceSources?.Clear();
            ShapeOnlyNodes?.Clear();
            ShapeOnlyPendingRoots?.Clear();
            ScreenNodeIds?.Clear();
            PrototypeFlowStartPoints?.Clear();
            DuplicateSiblingRenames?.Clear();
        }
    }
}
