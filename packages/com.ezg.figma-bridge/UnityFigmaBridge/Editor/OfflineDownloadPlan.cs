using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityFigmaBridge.Editor.FigmaApi;
using UnityFigmaBridge.Editor.Utils;

namespace UnityFigmaBridge.Editor
{
    /// <summary>
    ///     Offline re-import with files fetched outside Unity. When the Editor has no Figma token (or
    ///     must not hold one), a tool that can reach the REST API asks for the plan, downloads every
    ///     image fill and server render the cached document needs into the paths the plan names,
    ///     then the Editor imports them and rebuilds offline:
    ///     <c>WriteOfflineDownloadPlan</c> → download → <c>ImportOfflineDownloads</c> →
    ///     <c>SyncDocumentOffline</c> → <c>RecordOfflineRenders</c>. No request reaches Figma from Unity.
    /// </summary>
    public static partial class UnityFigmaBridgeImporter
    {
        [Serializable]
        public class OfflinePlan
        {
            public string fileKey;
            public int scale;
            public List<OfflineFill> fills = new();
            public List<OfflineRender> renders = new();
        }

        [Serializable]
        public class OfflineFill
        {
            public string imageRef;
            public string path;
        }

        [Serializable]
        public class OfflineRender
        {
            public string nodeId;
            public string path;
            /// <summary>The REST <c>use_absolute_bounds</c> value: true for the source of a PATTERN fill (its layout box).</summary>
            public bool useAbsoluteBounds;
        }

        private sealed class OfflineContext
        {
            public FigmaFile File;
            public List<string> PageIds;
            public FigmaImportScope Scope;
            public List<ServerRenderNodeData> RenderNodes;
            public HashSet<string> PatternIds;
        }

        /// <summary>
        ///     Write, as JSON at <paramref name="outPath"/>, the image fills and server renders an
        ///     import of the cached document (<c>Assets/FigmaOutput.json</c>) needs that are missing,
        ///     out of date or stale on disk. Returns a one-line summary, or the reason it could not.
        /// </summary>
        public static string WriteOfflineDownloadPlan(string outPath)
        {
            var context = OfflineSetup(out var error);
            if (context == null) return error;
            try
            {
                var plan = new OfflinePlan { fileKey = s_UnityFigmaBridgeSettings.FileId, scale = SERVER_RENDER_SCALE };
                foreach (var imageRef in FigmaDataUtils.GetAllImageFillIdsFromFile(context.File, context.PageIds, context.Scope).Distinct())
                {
                    if (FigmaImageFillNamer.IsUnreachable(imageRef) || FigmaApiUtils.ImageFillIsCurrent(imageRef)) continue;
                    plan.fills.Add(new OfflineFill { imageRef = imageRef, path = FigmaPaths.GetPathForImageFill(imageRef) });
                }

                var cache = ServerRenderCache.Check(FigmaApiUtils.CachedDocumentPath, context.RenderNodes, SERVER_RENDER_SCALE,
                    s_UnityFigmaBridgeSettings, context.PatternIds);
                var seen = new HashSet<string>();
                foreach (var node in cache.StaleNodes)
                {
                    if (!seen.Add(node.SourceNode.id)) continue;
                    plan.renders.Add(new OfflineRender
                    {
                        nodeId = node.SourceNode.id,
                        path = FigmaPaths.GetPathForServerRenderedImage(node.SourceNode.id, context.RenderNodes),
                        useAbsoluteBounds = node.RenderType == ServerRenderType.PatternSource
                    });
                }

                var directory = Path.GetDirectoryName(outPath);
                if (!string.IsNullOrEmpty(directory)) Directory.CreateDirectory(directory);
                File.WriteAllText(outPath + ".tmp", JsonUtility.ToJson(plan, true));
                File.Copy(outPath + ".tmp", outPath, true);
                File.Delete(outPath + ".tmp");
                return $"{plan.fills.Count} image fill(s), {plan.renders.Count} server render(s) of {context.RenderNodes.Count}";
            }
            finally
            {
                ReleaseOffline(context);
            }
        }

        /// <summary>
        ///     Import the files of the plan at <paramref name="planPath"/> that are now on disk, with the
        ///     importer settings a download would give them. Run it before <see cref="SyncDocumentOffline"/>.
        /// </summary>
        public static string ImportOfflineDownloads(string planPath)
        {
            var context = OfflineSetup(out var error);
            if (context == null) return error;
            try
            {
                var plan = JsonUtility.FromJson<OfflinePlan>(File.ReadAllText(planPath));
                var items = plan.fills.Select(fill => new FigmaApiUtils.FigmaDownloadQueueItem
                    {
                        FilePath = fill.path, ImageRef = fill.imageRef,
                        FileType = FigmaApiUtils.FigmaDownloadQueueItem.FigmaFileType.ImageFill
                    })
                    .Concat(plan.renders.Select(render => new FigmaApiUtils.FigmaDownloadQueueItem
                    {
                        FilePath = render.path, NodeId = render.nodeId,
                        FileType = FigmaApiUtils.FigmaDownloadQueueItem.FigmaFileType.ServerRenderedImage
                    }))
                    .ToList();
                var onDisk = items.Count(item => File.Exists(item.FilePath));
                FigmaApiUtils.ImportFilesOnDisk(items, s_UnityFigmaBridgeSettings, FigmaDataUtils.GetTiledImageFillIds(context.File),
                    context.PatternIds);
                return $"{onDisk}/{items.Count} file(s) on disk imported";
            }
            finally
            {
                ReleaseOffline(context);
            }
        }

        /// <summary>
        ///     After the offline import has sliced them, remember the renders of the plan as current,
        ///     so the next online Sync reuses them instead of rendering them again.
        /// </summary>
        public static string RecordOfflineRenders(string planPath)
        {
            var context = OfflineSetup(out var error);
            if (context == null) return error;
            try
            {
                var plan = JsonUtility.FromJson<OfflinePlan>(File.ReadAllText(planPath));
                var ids = plan.renders.Where(render => File.Exists(render.path)).Select(render => render.nodeId).ToList();
                ServerRenderCache.Check(FigmaApiUtils.CachedDocumentPath, context.RenderNodes, SERVER_RENDER_SCALE,
                    s_UnityFigmaBridgeSettings, context.PatternIds).Record(ids);
                return $"{ids.Count} render(s) recorded";
            }
            finally
            {
                ReleaseOffline(context);
            }
        }

        /// <summary>Lets the document of an offline step go before the next step reads it again.</summary>
        private static void ReleaseOffline(OfflineContext context)
        {
            ImportMemory.ReleaseDocument(context.File);
            context.File = null;
            context.Scope = null;
            context.RenderNodes = null;
            ImportMemory.Collect("after an offline step", unloadAssets: false);
        }

        /// <summary>The cached document read the way <c>ImportDocument</c> reads it, up to the render list and the file names.</summary>
        private static OfflineContext OfflineSetup(out string error)
        {
            error = null;
            if (!CheckRequirements(requireToken: false))
            {
                error = OfflineRequirementsFailed;
                return null;
            }

            var figmaFile = FigmaApiUtils.LoadCachedDocument();
            if (figmaFile == null)
            {
                error = $"No cached Figma document at '{FigmaApiUtils.CachedDocumentPath}'.";
                return null;
            }

            // Quiet: the plan, the download import and the record each read the document again
            SubtreeExclusions.Apply(figmaFile, s_UnityFigmaBridgeSettings, false);
            var pages = FigmaDataUtils.GetPageNodes(figmaFile);
            if (s_UnityFigmaBridgeSettings.OnlyImportSelectedPages)
            {
                var enabled = s_UnityFigmaBridgeSettings.PageDataList.Where(p => p.Selected).Select(p => p.NodeId).ToList();
                pages = pages.Where(p => enabled.Contains(p.id)).ToList();
            }

            var pageIds = pages.Select(p => p.id).ToList();
            FigmaPaths.Configure(s_UnityFigmaBridgeSettings, figmaFile.name);
            DuplicateNodeIds.Resolve(figmaFile);
            var scope = s_UnityFigmaBridgeSettings.ImportSelectionOnly
                ? FigmaImportScope.Create(figmaFile, FigmaImportScope.SelectedNodeIds(s_UnityFigmaBridgeSettings, pages))
                : null;
            if (s_UnityFigmaBridgeSettings.NameImageFillsByNodePath)
                FigmaImageFillNamer.Build(figmaFile, pages);
            else
                FigmaImageFillNamer.Clear();

            var external = FigmaDataUtils.FindMissingComponentDefinitions(figmaFile);
            var renderNodes = FigmaDataUtils.FindAllServerRenderNodesInFile(figmaFile, external, pageIds,
                s_UnityFigmaBridgeSettings.ServerRenderTopLevelExports, scope, s_UnityFigmaBridgeSettings.ScreensPageName);
            FigmaImageFillNamer.BuildServerRenders(figmaFile,
                s_UnityFigmaBridgeSettings.NameServerRendersByNodePath
                    ? renderNodes.Where(n => n.RenderType != ServerRenderType.Export).Select(n => n.SourceNode.id)
                    : Enumerable.Empty<string>());
            return new OfflineContext
            {
                File = figmaFile, PageIds = pageIds, Scope = scope, RenderNodes = renderNodes,
                PatternIds = FigmaDataUtils.GetPatternSourceNodeIds(figmaFile, pageIds, scope)
            };
        }
    }
}
