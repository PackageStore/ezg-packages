// EZG Feature Hub — resolver & 1-click installer cho AI Packs (bộ skill/agent/rule đóng gói sẵn).
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

namespace Ezg.FeatureHub.Editor
{
    public readonly struct AiPackSummary
    {
        public readonly int Total;
        public readonly int Installed;
        public readonly int Missing;
        public readonly int UpdateAvailable;
        public readonly int LocallyModified;

        public AiPackSummary(int total, int installed, int missing, int updateAvailable, int locallyModified)
        {
            Total = total;
            Installed = installed;
            Missing = missing;
            UpdateAvailable = updateAvailable;
            LocallyModified = locallyModified;
        }

        public int Actionable => Missing + UpdateAvailable;
        public bool IsComplete => Total > 0 && Actionable == 0 && LocallyModified == 0;
    }

    public static class FeatureHubAiPacks
    {
        /// <summary>Trả danh sách AiItem theo đúng thứ tự khai báo trong pack.</summary>
        public static List<AiItem> ResolveItems(AiCatalog catalog, AiPack pack)
        {
            var result = new List<AiItem>();
            if (catalog?.items == null || pack?.items == null)
                return result;

            var byId = new Dictionary<string, AiItem>(StringComparer.Ordinal);
            foreach (var item in catalog.items)
            {
                if (item != null && !string.IsNullOrEmpty(item.id))
                    byId[item.id] = item;
            }

            var seen = new HashSet<string>(StringComparer.Ordinal);
            foreach (string id in pack.items)
            {
                if (string.IsNullOrEmpty(id) || !seen.Add(id))
                    continue;
                if (byId.TryGetValue(id, out var found))
                    result.Add(found);
            }
            return result;
        }

        /// <summary>Tổng hợp trạng thái cài đặt của mọi item thuộc pack.</summary>
        public static AiPackSummary Summarize(AiCatalog catalog, AiPack pack)
        {
            var items = ResolveItems(catalog, pack);
            int installed = 0;
            int missing = 0;
            int updateAvailable = 0;
            int modified = 0;

            foreach (var item in items)
            {
                switch (FeatureHubInstallRecord.GetAiStatus(item))
                {
                    case AiItemStatus.Installed: installed++; break;
                    case AiItemStatus.UpdateAvailable: updateAvailable++; break;
                    case AiItemStatus.LocallyModified: modified++; break;
                    default: missing++; break;
                }
            }
            return new AiPackSummary(items.Count, installed, missing, updateAvailable, modified);
        }

        /// <summary>
        /// API công khai để cài trọn 1 AI pack (1-click hoặc gọi từ MCP get_install_steps).
        /// Chỉ cài mục còn thiếu / có bản mới, luôn bỏ qua mục đã sửa local.
        /// </summary>
        public static void InstallPack(
            string packId,
            Action<int, int, string> onProgress,
            Action<bool, string> onDone)
        {
            if (string.IsNullOrEmpty(packId))
            {
                onDone?.Invoke(false, "Thiếu packId.");
                return;
            }

            FeatureHubService.LoadAiCatalog((catalog, error) =>
            {
                if (catalog == null)
                {
                    onDone?.Invoke(false, error ?? "Không tải được AI catalog.");
                    return;
                }

                var pack = catalog.packs?.FirstOrDefault(p =>
                    p != null && string.Equals(p.id, packId, StringComparison.OrdinalIgnoreCase));
                if (pack == null)
                {
                    onDone?.Invoke(false, $"Không tìm thấy AI pack '{packId}'.");
                    return;
                }

                var items = ResolveItems(catalog, pack);
                var queue = new List<AiItem>();
                int skippedModified = 0;

                foreach (var item in items)
                {
                    var st = FeatureHubInstallRecord.GetAiStatus(item);
                    if (st == AiItemStatus.LocallyModified)
                        skippedModified++;
                    else if (st == AiItemStatus.NotInstalled || st == AiItemStatus.UpdateAvailable)
                        queue.Add(item);
                }

                if (queue.Count == 0)
                {
                    string note = skippedModified > 0
                        ? $"Pack '{pack.id}' bỏ qua {skippedModified} mục đã sửa local (chạy /update-ai)."
                        : $"Pack '{pack.id}' đã đủ {items.Count} mục.";
                    onDone?.Invoke(skippedModified == 0, skippedModified > 0 ? note : null);
                    return;
                }

                InstallNext(pack.id, queue, 0, 0, skippedModified, onProgress, onDone);
            });
        }

        private static void InstallNext(
            string packId,
            List<AiItem> queue,
            int index,
            int failed,
            int skippedModified,
            Action<int, int, string> onProgress,
            Action<bool, string> onDone)
        {
            if (index >= queue.Count)
            {
                bool ok = failed == 0 && skippedModified == 0;
                string err = null;
                if (!ok)
                {
                    var parts = new List<string>();
                    if (failed > 0) parts.Add($"{failed} mục lỗi (xem Console)");
                    if (skippedModified > 0) parts.Add($"{skippedModified} mục đã sửa local (chạy /update-ai)");
                    err = $"Pack '{packId}': " + string.Join(", ", parts);
                }
                onDone?.Invoke(ok, err);
                return;
            }

            var item = queue[index];
            onProgress?.Invoke(index + 1, queue.Count, item.name);
            FeatureHubAiInstaller.Install(item, null, (itemOk, itemErr) =>
            {
                if (!itemOk && !string.IsNullOrEmpty(itemErr))
                    Debug.LogWarning($"[FeatureHub] pack {packId} / {item.id}: {itemErr}");
                InstallNext(packId, queue, index + 1, failed + (itemOk ? 0 : 1), skippedModified, onProgress, onDone);
            });
        }
    }
}
