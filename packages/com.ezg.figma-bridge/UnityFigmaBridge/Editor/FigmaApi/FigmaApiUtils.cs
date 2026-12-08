using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Threading.Tasks;
using Newtonsoft.Json;
using UnityEditor;
using UnityEngine;
using UnityEngine.Networking;
using UnityFigmaBridge.Editor.Settings;
using UnityFigmaBridge.Editor.Utils;

namespace UnityFigmaBridge.Editor.FigmaApi
{
    /// <summary>
    /// Lỗi HTTP từ Figma API kèm status code (0 = lỗi kết nối / timeout phía client).
    /// </summary>
    public class FigmaApiRequestException : Exception
    {
        public long StatusCode { get; }

        public FigmaApiRequestException(long statusCode, string message) : base(message)
        {
            StatusCode = statusCode;
        }

        /// <summary>5xx hoặc lỗi kết nối — lỗi tạm thời phía server, thử lại / chia nhỏ batch có thể qua.</summary>
        public bool IsTransient => StatusCode == 0 || StatusCode >= 500;
    }


    /// <summary>
    /// Reason for server rendering
    /// </summary>
    public enum ServerRenderType
    {
        Substitution, // We want to replace a complex node with an image
        Export, // We want to export this image
        PatternSource // The node a PATTERN fill repeats; rendered once, imported with wrap Repeat and tiled
    }
        
    /// <summary>
    /// Encapsulates server render node data
    /// </summary>
    public class ServerRenderNodeData
    {
        public ServerRenderType RenderType = ServerRenderType.Substitution;
        public Node SourceNode;
    }
    
    public static class FigmaApiUtils
    {
        private static string WRITE_FILE_PATH = "FigmaOutput.json";

        /// <summary>Where the last downloaded document is cached; the offline re-import reads it back.</summary>
        public static string CachedDocumentPath => Path.Combine("Assets", WRITE_FILE_PATH).Replace('\\', '/');

        private const string DOCUMENT_DOWNLOAD_FOLDER = "Temp/FigmaBridge";

        private static readonly JsonSerializerSettings s_DocumentJsonSettings = new JsonSerializerSettings
        {
            // Ignore missing members and null fields that sometimes come from Figma
            DefaultValueHandling = DefaultValueHandling.Include,
            MissingMemberHandling = MissingMemberHandling.Ignore,
            NullValueHandling = NullValueHandling.Ignore,
        };

        /// <summary>Deserialize the cached document, or null when there is none or it does not parse.</summary>
        public static FigmaFile LoadCachedDocument() => LoadCachedDocument(true);

        /// <inheritdoc cref="LoadCachedDocument()"/>
        /// <param name="reportIgnored">Log the [ignore] nodes skipped; off for a reader that loads the document once per screen.</param>
        public static FigmaFile LoadCachedDocument(bool reportIgnored)
        {
            var path = CachedDocumentPath;
            if (!File.Exists(path)) return null;
            try
            {
                return ReadDocument(path, reportIgnored);
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[FigmaApiUtils] Cached document '{path}' did not parse: {e.Message}");
                return null;
            }
        }

        /// <summary>
        ///     One line naming the HTTP status and, for rate limiting, the headers that say how long
        ///     to wait and which quota tier applied. Figma folds every failure into a generic
        ///     "check your token" otherwise.
        /// </summary>
        internal static string DescribeFailure(UnityWebRequest request)
        {
            var line = $"HTTP {request.responseCode} {request.error}";
            var retryAfter = request.GetResponseHeader("retry-after");
            if (!string.IsNullOrEmpty(retryAfter)) line += $"; retry-after {retryAfter}s";
            var rateLimitType = request.GetResponseHeader("x-figma-rate-limit-type");
            if (!string.IsNullOrEmpty(rateLimitType)) line += $"; rate-limit-type {rateLimitType}";
            var planTier = request.GetResponseHeader("x-figma-plan-tier");
            if (!string.IsNullOrEmpty(planTier)) line += $"; plan-tier {planTier}";
            return line;
        }
        
        /// <summary>
        /// Encapsulate download data
        /// </summary>
        public class FigmaDownloadQueueItem
        {
            public enum FigmaFileType
            {
                ImageFill,
                ServerRenderedImage
            }

            public FigmaFileType FileType;
            public string Url;
            public string FilePath;
            /// <summary>Figma imageRef for ImageFill items; null for server renders.</summary>
            public string ImageRef;
            /// <summary>Figma node id for ServerRenderedImage items; null for image fills.</summary>
            public string NodeId;
            /// <summary>Set by DownloadFiles once the file is written and imported with its sprite settings.</summary>
            public bool Succeeded;
        }
        
        


        /// <summary>
        /// Get Figma File Id from document Url
        /// </summary>
        /// <param name="url"Document Url</param>
        /// <returns>File Id</returns>
        public static (bool, string) GetFigmaDocumentIdFromUrl(string url)
        {
            // Legacy Format is https://www.figma.com/file/{DOC_ID}/{NAME}?node-id={NODE}
            // New format is https://www.figma.com/design/{DOC_ID}/{NAME}?node-id={NODE}
            
            var legacyInitialSection = "https://www.figma.com/file/";
            var modernInitialSection = "https://www.figma.com/design/";

            var legacyInitialSectionIndex = url.IndexOf(legacyInitialSection, StringComparison.Ordinal);
            var modernInitialSectionIndex = url.IndexOf(modernInitialSection, StringComparison.Ordinal);
            
            // If neither found, it's invalid
            if ( legacyInitialSectionIndex!= 0 && modernInitialSectionIndex!=0) return (false, "");
            // Select best fit
            var targetSectionToUse = legacyInitialSectionIndex == 0 ? legacyInitialSection : modernInitialSection;
            
            var remainder = url.Substring(targetSectionToUse.Length);
            var nextSeperatorIndex = remainder.IndexOf('/');
            if (nextSeperatorIndex == -1) return (false, "");
            return (true, remainder.Substring(0, nextSeperatorIndex));
        }

        /// <summary>
        /// Download a Figma doc from server and deserialize
        /// </summary>
        /// <param name="fileId">Figma File Id</param>
        /// <param name="accessToken">Figma Access Token</param>
        /// <param name="writeFile">Optionally write this file to disk</param>
        /// <returns>The deserialized Figma file</returns>
        /// <exception cref="Exception"></exception>
        public static async Task<FigmaFile> GetFigmaDocument(string fileId, string accessToken, bool writeFile)
        {
            FigmaImportTimer.Begin("Document JSON download (Figma API)");
            Directory.CreateDirectory(DOCUMENT_DOWNLOAD_FOLDER);
            var pageListPath = $"{DOCUMENT_DOWNLOAD_FOLDER}/document-pages.json";
            var mergedPath = $"{DOCUMENT_DOWNLOAD_FOLDER}/document.json";
            var parts = new List<FigmaDocumentDownload.Part>();
            try
            {
                // A top-level node deleted after the page list was read comes back null in its part:
                // the file changed during the download, so it is read once more before nodes are left out
                for (var attempt = 1; ; attempt++)
                {
                    var pageList = await FigmaDocumentDownload.PageList(fileId, accessToken, pageListPath, DOWNLOAD_PROGRESS_TITLE);
                    await FigmaDocumentDownload.Parts(fileId, accessToken, pageList,
                        index => $"{DOCUMENT_DOWNLOAD_FOLDER}/document-part-{index}.json", DOWNLOAD_PROGRESS_TITLE, parts);

                    FigmaImportTimer.Begin("Document JSON decode and cache write");
                    EditorUtility.DisplayProgressBar(DOWNLOAD_PROGRESS_TITLE, "Decoding file", 1);
                    List<string> goneNodeIds;
                    try
                    {
                        var ignoredNames = FigmaDocumentDownload.IgnoredNames(pageList);
                        foreach (var part in parts) part.Path = Strip(part.Path, ignoredNames);
                        FigmaDataUtils.ReportIgnored(ignoredNames);
                        goneNodeIds = FigmaDocumentMerge.Write(pageList, parts, mergedPath);
                    }
                    catch (Exception e)
                    {
                        throw new Exception($"Problem decoding Figma document JSON {e.ToString()}");
                    }
                    if (goneNodeIds.Count == 0) break;

                    var goneNodes = FigmaDocumentMerge.DescribeTopLevelNodes(pageList, goneNodeIds);
                    if (attempt > 1)
                    {
                        Debug.LogWarning($"[FigmaBridge] The Figma file changed again during the download. {goneNodes} " +
                                         "no longer exist and are left out of this import. Import again once nobody is editing the file.");
                        break;
                    }
                    Debug.LogWarning($"[FigmaBridge] The Figma file changed during the download: {goneNodes} no longer exist. Downloading it again.");
                    foreach (var part in parts) File.Delete(part.Path);
                    parts.Clear();
                }

                FigmaFile figmaFile;
                try
                {
                    figmaFile = ReadDocument(mergedPath);
                }
                catch (Exception e)
                {
                    throw new Exception($"Problem decoding Figma document JSON {e.ToString()}");
                }
                Debug.Log($"Figma file downloaded, name {figmaFile.name}, {parts.Count} part(s)");
                if (writeFile) File.Copy(mergedPath, CachedDocumentPath, true);
                return figmaFile;
            }
            finally
            {
                foreach (var path in parts.Select(part => part.Path).Append(pageListPath).Append(mergedPath)) File.Delete(path);
            }
        }

        /// <returns>The stripped copy; the downloaded file is deleted.</returns>
        private static string Strip(string downloadPath, List<string> ignoredNames)
        {
            var strippedPath = downloadPath + ".stripped";
            try
            {
                ignoredNames.AddRange(FigmaDocumentStrip.Write(downloadPath, strippedPath));
            }
            catch
            {
                File.Delete(strippedPath);
                throw;
            }
            finally
            {
                File.Delete(downloadPath);
            }
            return strippedPath;
        }

        /// <summary>Decodes a document file with the shared JSON settings and prunes ignored nodes and nodes with no geometry; used by the REST download and the Bridge source.</summary>
        internal static FigmaFile ReadDocument(string path, bool reportIgnored = true)
        {
            using var reader = new JsonTextReader(File.OpenText(path));
            var figmaFile = JsonSerializer.Create(s_DocumentJsonSettings).Deserialize<FigmaFile>(reader);
            FigmaDataUtils.PruneIgnoredNodes(figmaFile, reportIgnored);
            FigmaDataUtils.PruneNodesWithoutGeometry(figmaFile);
            return figmaFile;
        }

        /// <summary>
        /// Requests a server-side rendering of nodes from a document, returning list of urls to download
        /// </summary>
        /// <param name="fileId">Figma File Id</param>
        /// <param name="accessToken">Figma Access Token</param>
        /// <param name="serverNodeCsvList">Csv List of nodes to render</param>
        /// <param name="serverRenderImageScale">Scale to render images at</param>
        /// <param name="useAbsoluteBounds">
        ///     True crops the image to the layout box. False keeps what draws outside it (outside
        ///     strokes, shadows), matching the node's <c>absoluteRenderBounds</c>.
        /// </param>
        /// <returns>List of urls to access the rendered images</returns>
        /// <exception cref="Exception"></exception>
        public static async Task<FigmaServerRenderData> GetFigmaServerRenderData(string fileId, string accessToken,
            IEnumerable<string> nodeIds, int serverRenderImageScale, bool useAbsoluteBounds)
        {
            FigmaServerRenderData figmaServerRenderData = null;
            // Instance sublayer ids carry ';', which must not reach the query string raw
            var serverNodeCsvList = string.Join(",", nodeIds.Select(Uri.EscapeDataString));
            // Execute server-side rendering. Sending this webRequest will return a list of all images to download
            var serverRenderUrl =
                $"https://api.figma.com/v1/images/{fileId}?ids={serverNodeCsvList}&scale={serverRenderImageScale}" +
                $"&use_absolute_bounds={(useAbsoluteBounds ? "true" : "false")}";
            var webRequest = UnityWebRequest.Get(serverRenderUrl);
            webRequest.SetRequestHeader("X-Figma-Token", accessToken);

            await webRequest.SendWebRequest();
            if (webRequest.result == UnityWebRequest.Result.ProtocolError ||
                webRequest.result == UnityWebRequest.Result.ConnectionError)
            {
                // Mang theo status code để importer phân biệt 5xx/timeout (chia nhỏ batch) với 4xx (dừng)
                throw new FigmaApiRequestException(webRequest.responseCode,
                    $"{DescribeFailure(webRequest)}\nError downloading FIGMA Server Rendered Images, url - {serverRenderUrl}");
            }

            try
            {
                figmaServerRenderData =
                    JsonConvert.DeserializeObject<FigmaServerRenderData>(webRequest.downloadHandler.text);
            }
            catch (Exception e)
            {
                throw new Exception($"Problem decoding server render JSON {e.ToString()}");
            }

            return figmaServerRenderData;
        }

        /// <summary>
        /// Downloads image fill data for a Figma document
        /// </summary>
        /// <param name="fileId">Figma File Id</param>
        /// <param name="accessToken">Figma Access Token</param>
        /// <returns>List of image fills for the document</returns>
        /// <exception cref="Exception"></exception>
        public static async Task<FigmaImageFillData> GetDocumentImageFillData(string fileId, string accessToken)
        {
            FigmaImageFillData imageFillData;
            // Download a list all the image fills container in the Figma document
            var imageFillUrl = $"https://api.figma.com/v1/files/{fileId}/images";

            var webRequest = UnityWebRequest.Get(imageFillUrl);
            webRequest.SetRequestHeader("X-Figma-Token", accessToken);

            await webRequest.SendWebRequest();

            if (webRequest.result is UnityWebRequest.Result.ProtocolError or UnityWebRequest.Result.ConnectionError)
            {
                throw new Exception($"{DescribeFailure(webRequest)}\nError downloading FIGMA Image Fill Data, url - {imageFillUrl}");
            }
            try
            {
                imageFillData = JsonConvert.DeserializeObject<FigmaImageFillData>(webRequest.downloadHandler.text);
            }
            catch (Exception e)
            {
                throw new Exception($"Problem decoding image fill JSON {e.ToString()}");
            }

            return imageFillData;
        }


        /// <summary>
        /// Retrieves specific nodes from specific files
        /// </summary>
        /// <param name="fileId">Figma File Id</param>
        /// <param name="accessToken">Figma Access Token</param>
        /// <param name="nodeIds">List of Node Ids to process</param>
        /// <returns></returns>
        /// <exception cref="Exception"></exception>
        public static async Task<FigmaFileNodes> GetFigmaFileNodes(string fileId, string accessToken,List<string> nodeIds)
        {
            FigmaFileNodes fileNodes;
            var externalComponentsJoined = string.Join(",",nodeIds);
            var componentsUrl = $"https://api.figma.com/v1/files/{fileId}/nodes/?ids={externalComponentsJoined}";
            
            // Download the FIGMA Document
            var webRequest = UnityWebRequest.Get(componentsUrl);
            webRequest.SetRequestHeader("X-Figma-Token",accessToken);
            await webRequest.SendWebRequest();

            if (webRequest.result is UnityWebRequest.Result.ProtocolError or UnityWebRequest.Result.ConnectionError)
            {
                throw new Exception($"{DescribeFailure(webRequest)}\nError downloading components, url - {componentsUrl}");
            }
            try
            {
                fileNodes = JsonConvert.DeserializeObject<FigmaFileNodes>(webRequest.downloadHandler.text);
                File.WriteAllText("ComponentNodes.json", webRequest.downloadHandler.text);
            }
            catch (Exception e)
            {
                throw new Exception($"Problem decoding Figma components JSON {e.ToString()}");
            }

            return fileNodes;
        }


        /// <summary>
        /// Generates a standardised list of files to download 
        /// </summary>
        /// <param name="imageFillData"></param>
        /// <param name="foundImageFills"></param>
        /// <param name="serverRenderData"></param>
        /// <param name="serverRenderNodes"></param>
        /// <returns></returns>
        public static List<FigmaDownloadQueueItem> GenerateDownloadQueue(FigmaImageFillData imageFillData,List<string> foundImageFills,List<FigmaServerRenderData> serverRenderData,List<ServerRenderNodeData> serverRenderNodes)
        {
            // Check if each image fill file has already been downloaded. If not, add to download list
            //Dictionary<string, string> filteredImageFillList = new Dictionary<string, string>();
            List<FigmaDownloadQueueItem> downloadList = new List<FigmaDownloadQueueItem>();
            foreach (var keyPair in imageFillData.meta.images)
            {
                // Only download if it is used in the document and not already downloaded.
                // A fill only an excluded or unselected frame reaches has no owner, so it would be
                // written as an unreferenced asset under a hash name.
                if (FigmaImageFillNamer.IsUnreachable(keyPair.Key)) continue;

                if (foundImageFills.Contains(keyPair.Key) && !ImageFillIsCurrent(keyPair.Key))
                {
                    downloadList.Add(new FigmaDownloadQueueItem
                    {
                        Url=keyPair.Value,
                        FilePath = FigmaPaths.GetPathForImageFill(keyPair.Key),
                        FileType = FigmaDownloadQueueItem.FigmaFileType.ImageFill,
                        ImageRef = keyPair.Key
                    });
                }
            }

            // If required, process server render images
           foreach (var serverRenderDataEntry in serverRenderData)
            {
                foreach (var keyPair in serverRenderDataEntry.images)
                {
                    if (string.IsNullOrEmpty(keyPair.Value))
                    {
                        // if the url is invalid...
                        Debug.Log($"Can't download image for Server Node {keyPair.Key}");
                    }
                    else
                    {
                        // Only renders the ServerRenderCache found stale were requested, so each one overwrites
                        downloadList.Add(new FigmaDownloadQueueItem
                        {
                            Url = keyPair.Value,
                            FilePath = FigmaPaths.GetPathForServerRenderedImage(keyPair.Key, serverRenderNodes),
                            FileType = FigmaDownloadQueueItem.FigmaFileType.ServerRenderedImage,
                            NodeId = keyPair.Key
                        });
                    }
                }
            }

            return downloadList;
        }

        /// <summary>
        ///     A fill named after its node keeps that name when the node gets new art, and a name can
        ///     move to another fill, so an existing file may hold art the document no longer shows.
        ///     Figma's imageRef is the SHA-1 of the image bytes: the file is current only when they match.
        ///     A file named by its imageRef is current whenever it exists.
        /// </summary>
        internal static bool ImageFillIsCurrent(string imageRef)
        {
            var path = FigmaPaths.GetPathForImageFill(imageRef);
            if (!File.Exists(path)) return false;
            if (!FigmaImageFillNamer.TryGetRelativeName(imageRef, out _)) return true;

            using var sha1 = SHA1.Create();
            using var stream = File.OpenRead(path);
            var hash = BitConverter.ToString(sha1.ComputeHash(stream)).Replace("-", "");
            return string.Equals(hash, imageRef, StringComparison.OrdinalIgnoreCase);
        }


        /// <summary>
        /// Download required files and process
        /// </summary>
        /// <param name="downloadItems"></param>
        /// <param name="settings">Sprite import settings come from here (mipmaps, compression).</param>
        /// <param name="tiledImageRefs">
        ///     Image fills some node draws with scale mode TILE; only those import with wrap mode
        ///     Repeat. Everything else clamps, so a stretched sprite never bleeds its opposite edge.
        /// </param>
        /// <param name="repeatNodeIds">
        ///     Server-rendered nodes that are the source of a PATTERN fill; they tile, so they import
        ///     with wrap mode Repeat like a TILE image fill. Other server renders clamp.
        /// </param>
        public static async Task DownloadFiles(List<FigmaDownloadQueueItem> downloadItems, UnityFigmaBridgeSettings settings,
            HashSet<string> tiledImageRefs = null, HashSet<string> repeatNodeIds = null)
        {
            var downloadCount = downloadItems.Count;
            var fillCount = downloadItems.Count(item => item.FileType == FigmaDownloadQueueItem.FigmaFileType.ImageFill);
            var countsDetail = $"{downloadCount} files: {fillCount} image fills, {downloadCount - fillCount} server renders";
            FigmaImportTimer.SetDetail(DOWNLOAD_PHASE, countsDetail);
            if (downloadCount == 0) return;

            FigmaImportTimer.Begin(DOWNLOAD_PHASE);
            var writtenItems = new List<FigmaDownloadQueueItem>();
            long downloadedBytes = 0;
            var nextIndex = 0;
            var finishedCount = 0;
            EditorUtility.DisplayProgressBar(DOWNLOAD_PROGRESS_TITLE, $"Downloading Server Image 0/{downloadCount}", 0);

            // The request awaiter resumes on the main thread, so the shared counters and lists need no lock
            async Task DownloadWorker()
            {
                while (nextIndex < downloadCount)
                {
                    var downloadItem = downloadItems[nextIndex++];
                    try
                    {
                        using var request = UnityWebRequest.Get(downloadItem.Url);
                        await request.SendWebRequest();
                        if (request.result != UnityWebRequest.Result.Success)
                        {
                            LogDownloadFailure(downloadItem, DescribeFailure(request));
                        }
                        else
                        {
                            var imageBytes = request.downloadHandler.data;
                            downloadedBytes += imageBytes?.Length ?? 0;
                            var directoryPath = Path.GetDirectoryName(downloadItem.FilePath);
                            if (!Directory.Exists(directoryPath)) Directory.CreateDirectory(directoryPath);
                            // Same bytes as on disk: the file keeps its time and is not imported again
                            Utils.BridgeFiles.WriteBytesIfChanged(downloadItem.FilePath, imageBytes);
                            writtenItems.Add(downloadItem);
                        }
                    }
                    catch (Exception e)
                    {
                        LogDownloadFailure(downloadItem, e.ToString());
                    }
                    finishedCount++;
                    EditorUtility.DisplayProgressBar(DOWNLOAD_PROGRESS_TITLE, $"Downloading Server Image {finishedCount}/{downloadCount}",
                        (float)finishedCount / downloadCount);
                }
            }

            await Task.WhenAll(Enumerable.Range(0, Math.Min(MAX_CONCURRENT_DOWNLOADS, downloadCount)).Select(_ => DownloadWorker()));
            var failedCount = downloadCount - writtenItems.Count;
            FigmaImportTimer.SetDetail(DOWNLOAD_PHASE, $"{countsDetail}, {(downloadedBytes / 1048576.0).ToString("0.0", CultureInfo.InvariantCulture)} MB" +
                                                       (failedCount > 0 ? $", {failedCount} failed" : string.Empty));

            FigmaImportTimer.Begin(TEXTURE_IMPORT_PHASE);
            ImportDownloadedTextures(writtenItems, settings, tiledImageRefs, repeatNodeIds);
        }

        private const string DOWNLOAD_PHASE = "Image download (network)";
        private const string TEXTURE_IMPORT_PHASE = "Image import into Unity (AssetDatabase)";
        private const string DOWNLOAD_PROGRESS_TITLE = "Importing Figma Document";
        private const int MAX_CONCURRENT_DOWNLOADS = 6;

        /// <summary>
        ///     Imports the written files as two AssetDatabase batches instead of a Refresh per file.
        ///     A new file has no TextureImporter until its first import, so the first batch imports
        ///     every file (new bytes, current settings) and the second applies the sprite settings,
        ///     reimporting only the files whose settings changed.
        /// </summary>
        /// <summary>
        ///     Import image files another tool wrote at the paths an import would download them to,
        ///     with the importer settings a download gets (wrap mode, sprite settings, slicing border).
        /// </summary>
        internal static void ImportFilesOnDisk(List<FigmaDownloadQueueItem> items, UnityFigmaBridgeSettings settings,
            HashSet<string> tiledImageRefs, HashSet<string> repeatNodeIds) =>
            ImportDownloadedTextures(items.Where(item => File.Exists(item.FilePath)).ToList(), settings, tiledImageRefs, repeatNodeIds);

        private static void ImportDownloadedTextures(List<FigmaDownloadQueueItem> writtenItems, UnityFigmaBridgeSettings settings,
            HashSet<string> tiledImageRefs, HashSet<string> repeatNodeIds)
        {
            if (writtenItems.Count == 0) return;
            EditorUtility.DisplayProgressBar(DOWNLOAD_PROGRESS_TITLE, $"Importing {writtenItems.Count} images", 1);
            var newCount = writtenItems.Count(item => AssetImporter.GetAtPath(item.FilePath) == null);

            AssetDatabase.StartAssetEditing();
            try
            {
                foreach (var item in writtenItems) AssetDatabase.ImportAsset(item.FilePath);
            }
            finally
            {
                AssetDatabase.StopAssetEditing();
            }
            // Safety net for a file ImportAsset did not register (e.g. inside a folder this download created)
            if (writtenItems.Any(item => AssetImporter.GetAtPath(item.FilePath) == null)) AssetDatabase.Refresh();

            var reimportCount = 0;
            AssetDatabase.StartAssetEditing();
            try
            {
                foreach (var item in writtenItems)
                {
                    try
                    {
                        if (AssetImporter.GetAtPath(item.FilePath) is not TextureImporter textureImporter)
                        {
                            LogDownloadFailure(item, "no TextureImporter after import");
                            continue;
                        }
                        if (ApplySpriteImportSettings(textureImporter, settings, GetWrapMode(item, tiledImageRefs, repeatNodeIds),
                                item.FileType == FigmaDownloadQueueItem.FigmaFileType.ImageFill))
                        {
                            textureImporter.SaveAndReimport();
                            reimportCount++;
                        }
                        item.Succeeded = true;
                    }
                    catch (Exception e)
                    {
                        LogDownloadFailure(item, e.ToString());
                    }
                }
            }
            finally
            {
                AssetDatabase.StopAssetEditing();
            }
            FigmaImportTimer.SetDetail(TEXTURE_IMPORT_PHASE,
                $"{writtenItems.Count} files ({newCount} new), {reimportCount} reimported for sprite settings");
        }

        /// <param name="clearBorder">
        ///     For an image fill: a border left on the importer was measured on the art this download
        ///     replaced. The 9-slice pass sets it again when a slice grid uses the fill.
        /// </param>
        /// <returns>True when the importer changed and needs a reimport.</returns>
        private static bool ApplySpriteImportSettings(TextureImporter importer, UnityFigmaBridgeSettings settings, TextureWrapMode wrapMode,
            bool clearBorder)
        {
            var borderChanged = clearBorder && importer.spriteBorder != Vector4.zero;
            if (borderChanged) importer.spriteBorder = Vector4.zero;
            var mipmaps = settings != null && settings.SpriteMipmaps;
            var compression = settings != null && settings.SpriteCompression == SpriteCompressionMode.Compressed
                ? TextureImporterCompression.Compressed
                : TextureImporterCompression.Uncompressed;
            var changed = importer.textureType != TextureImporterType.Sprite ||
                          importer.spriteImportMode != SpriteImportMode.Single ||
                          !importer.alphaIsTransparency ||
                          importer.mipmapEnabled != mipmaps ||
                          importer.textureCompression != compression ||
                          !importer.sRGBTexture ||
                          importer.wrapModeU != wrapMode ||
                          importer.wrapModeV != wrapMode;
            importer.textureType = TextureImporterType.Sprite;
            importer.spriteImportMode = SpriteImportMode.Single;
            importer.alphaIsTransparency = true;
            importer.mipmapEnabled = mipmaps;
            importer.textureCompression = compression;
            importer.sRGBTexture = true;
            importer.wrapMode = wrapMode;
            return SpritePlatformOverride.Apply(importer, settings) || changed || borderChanged;
        }

        private static TextureWrapMode GetWrapMode(FigmaDownloadQueueItem item, HashSet<string> tiledImageRefs, HashSet<string> repeatNodeIds)
        {
            switch (item.FileType)
            {
                case FigmaDownloadQueueItem.FigmaFileType.ImageFill:
                    // Only a fill drawn in "tile" mode needs a repeating texture
                    var isTiled = tiledImageRefs != null && item.ImageRef != null && tiledImageRefs.Contains(item.ImageRef);
                    return isTiled ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
                case FigmaDownloadQueueItem.FigmaFileType.ServerRenderedImage:
                    // Server renders clamp, except the source of a PATTERN fill which is tiled
                    var isPatternSource = repeatNodeIds != null && item.NodeId != null && repeatNodeIds.Contains(item.NodeId);
                    return isPatternSource ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
                default:
                    return TextureWrapMode.Clamp;
            }
        }

        private static void LogDownloadFailure(FigmaDownloadQueueItem item, string reason) =>
            Debug.LogWarning($"Error downloading image file '{item.Url}' of type {item.FileType} for path {item.FilePath}: {reason}");

    
        /// <summary>
        /// Checks that existing assets are in the correct format
        /// </summary>
        public static void CheckExistingAssetProperties(UnityFigmaBridgeSettings settings = null)
        {
            CheckImageFillTextureProperties(settings);
        }

        /// <summary>
        ///     Every png under the image fill folder imports as a sprite. Fills and renders named by node path sit in
        ///     sub-folders, so the folder is walked to the bottom. A png another tool wrote there (an offline fetch, a copy)
        ///     keeps the Default texture importer, and a fill whose file is current is never downloaded again: the node pass
        ///     would load no Sprite from it and save the Image with none, a flat white box where the art is. Such a png gets
        ///     the settings a download gives it (clamped: a tiled fill is set to repeat again when it is next downloaded).
        /// </summary>
        private static void CheckImageFillTextureProperties(UnityFigmaBridgeSettings settings)
        {
            if (!Directory.Exists(FigmaPaths.FigmaImageFillFolder)) return;
            var madeSprites = new List<string>();
            AssetDatabase.StartAssetEditing();
            try
            {
                foreach (var file in Directory.GetFiles(FigmaPaths.FigmaImageFillFolder, "*.png", SearchOption.AllDirectories))
                {
                    var filePath = file.Replace('\\', '/');
                    if (AssetImporter.GetAtPath(filePath) is not TextureImporter textureImporter) continue;
                    if (textureImporter.textureType != TextureImporterType.Sprite)
                    {
                        ApplySpriteImportSettings(textureImporter, settings, TextureWrapMode.Clamp, false);
                        textureImporter.SaveAndReimport();
                        madeSprites.Add(filePath);
                        continue;
                    }
                    // Previous versions may not have sRGB set
                    if (textureImporter.sRGBTexture) continue;
                    textureImporter.sRGBTexture = true;
                    textureImporter.SaveAndReimport();
                }
            }
            finally
            {
                AssetDatabase.StopAssetEditing();
            }
            if (madeSprites.Count > 0)
                Debug.LogWarning($"[FigmaBridge] {madeSprites.Count} png(s) in the image fill folder were not sprites (written outside an import?), " +
                                 $"imported as sprites: {string.Join(", ", madeSprites.Take(20))}{(madeSprites.Count > 20 ? ", ..." : "")}");
        }
    }
}