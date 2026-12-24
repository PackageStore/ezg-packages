// EZG Feature Hub — phần UI "Bộ cài nhanh (1-click Packs)" trong tab AI Feature.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;

namespace Ezg.FeatureHub.Editor
{
    public partial class FeatureHubWindow
    {
        #region UI — AI Packs (1-click)

        private void BuildAiPacksSection()
        {
            var packs = _aiCatalog?.packs;
            if (packs == null || packs.Count == 0)
                return;

            var visiblePacks = packs.Where(MatchSearchAiPack).ToList();
            if (visiblePacks.Count == 0)
                return;

            _listContainer.Add(CategoryHeader("Bộ cài nhanh (1-click)", visiblePacks.Count, LottieLibrary.ARCHIVE));
            foreach (var pack in visiblePacks)
                _listContainer.Add(BuildAiPackCard(pack));
        }

        private bool MatchSearchAiPack(AiPack pack)
        {
            if (pack == null)
                return false;
            if (string.IsNullOrEmpty(_search))
                return true;

            string q = _search.Trim();
            if (ContainsCI(pack.id, q) || ContainsCI(pack.name, q) || ContainsCI(pack.description, q))
                return true;

            return pack.items != null && pack.items.Any(id => ContainsCI(id, q));
        }

        private static bool ContainsCI(string source, string query)
        {
            return !string.IsNullOrEmpty(source) &&
                   source.IndexOf(query, StringComparison.OrdinalIgnoreCase) >= 0;
        }

        private VisualElement BuildAiPackCard(AiPack pack)
        {
            var items = FeatureHubAiPacks.ResolveItems(_aiCatalog, pack);
            var summary = FeatureHubAiPacks.Summarize(_aiCatalog, pack);

            Color statusColor = PackStatusColor(summary);
            string statusText = PackStatusText(summary);
            string statusIcon = PackStatusIcon(summary);

            var detail = DetailContainer();
            detail.Add(DetailRow("Mã bộ", pack.id));
            if (!string.IsNullOrEmpty(pack.description))
                detail.Add(DetailRow("Mô tả", pack.description));
            if (pack.includes != null && pack.includes.Count > 0)
                detail.Add(DetailRow("Bao gồm bộ", string.Join(", ", pack.includes)));
            detail.Add(DetailRow("Số mục", $"{summary.Installed}/{summary.Total} đã cài" +
                (summary.UpdateAvailable > 0 ? $" · {summary.UpdateAvailable} có bản mới" : string.Empty) +
                (summary.LocallyModified > 0 ? $" · {summary.LocallyModified} đã sửa local" : string.Empty)));
            if (pack.totalSize > 0)
                detail.Add(DetailRow("Tổng kích thước", FormatSize(pack.totalSize)));

            var preview = items.Take(12).Select(i => $"{i.id} ({AiStatusText(FeatureHubInstallRecord.GetAiStatus(i))})").ToList();
            if (items.Count > 12)
                preview.Add($"… (+{items.Count - 12} mục nữa)");
            detail.Add(DetailRow("Danh sách mục", string.Join("\n", preview)));

            bool isComplete = summary.IsComplete;
            Color btnColor = isComplete ? C_PILL_OFF : C_ACCENT;
            Color btnText = isComplete ? C_TEXT : Color.white;
            string actionLabel = PackActionText(summary);

            var actions = ActionRow();
            actions.Add(StyledButton(actionLabel, btnColor, btnText, () => RunAiPackInstall(pack, items, summary), 108));

            string subtitle = string.IsNullOrEmpty(pack.description)
                ? $"{summary.Total} mục · 1-click cài vào .claude/"
                : Short($"{summary.Total} mục · {pack.description}", 96);

            return ExpandableCard(
                pack.name ?? pack.id,
                subtitle,
                statusIcon,
                statusColor,
                StatusPill(statusText, statusColor, isComplete),
                actions,
                detail);
        }

        private void RunAiPackInstall(AiPack pack, List<AiItem> items, AiPackSummary summary)
        {
            if (_busy || items == null || items.Count == 0)
                return;

            var statuses = items.ToDictionary(i => i, FeatureHubInstallRecord.GetAiStatus);
            var queue = summary.Actionable > 0
                ? items.Where(i => statuses[i] == AiItemStatus.NotInstalled || statuses[i] == AiItemStatus.UpdateAvailable).ToList()
                : items.Where(i => statuses[i] != AiItemStatus.LocallyModified).ToList();

            if (queue.Count == 0)
            {
                if (summary.LocallyModified > 0)
                {
                    if (EditorUtility.DisplayDialog(
                            "Có mục đã sửa local",
                            $"Bộ '{pack.name}' còn {summary.LocallyModified} mục project đã sửa local.\n\n" +
                            $"Chạy {EzgBaseLock.UPDATE_COMMAND} trong Claude Code để cập nhật an toàn.",
                            $"Copy {EzgBaseLock.UPDATE_COMMAND}", "Đóng"))
                    {
                        EditorGUIUtility.systemCopyBuffer = EzgBaseLock.UPDATE_COMMAND;
                        SetStatus($"Đã copy {EzgBaseLock.UPDATE_COMMAND}.");
                    }
                }
                else
                {
                    SetStatus($"Bộ '{pack.name}' đã đủ mọi mục.");
                }
                return;
            }

            string skippedNote = summary.LocallyModified > 0
                ? $"\n\nBỏ qua {summary.LocallyModified} mục đã sửa local — dùng {EzgBaseLock.UPDATE_COMMAND} cho các mục đó."
                : string.Empty;
            string verb = summary.Actionable > 0 ? "cài / cập nhật" : "cài lại";

            if (!EditorUtility.DisplayDialog(
                    $"1-click: {pack.name}",
                    $"Sẽ {verb} {queue.Count}/{items.Count} mục vào .claude/ ở gốc project.{skippedNote}\n\nTiếp tục?",
                    "Cài trọn bộ", "Hủy"))
                return;

            SetBusy(true);
            RunAiQueue(queue, 0);
        }

        private static string PackStatusText(AiPackSummary s)
        {
            if (s.IsComplete) return $"Đã đủ ({s.Total})";
            if (s.LocallyModified > 0 && s.Actionable == 0) return $"{s.LocallyModified} sửa local";
            if (s.UpdateAvailable > 0 && s.Missing == 0) return $"Cập nhật ({s.UpdateAvailable})";
            return $"Thiếu {s.Actionable}/{s.Total}";
        }

        private static Color PackStatusColor(AiPackSummary s)
        {
            if (s.IsComplete) return C_SUCCESS;
            if (s.LocallyModified > 0 && s.Actionable == 0) return C_DANGER;
            if (s.UpdateAvailable > 0) return C_WARN;
            return C_MUTED;
        }

        private static string PackStatusIcon(AiPackSummary s)
        {
            if (s.IsComplete) return LottieLibrary.CHECK2;
            if (s.LocallyModified > 0 && s.Actionable == 0) return LottieLibrary.ALERT;
            if (s.UpdateAvailable > 0) return LottieLibrary.UPDATE;
            return LottieLibrary.DOWNLOAD;
        }

        private static string PackActionText(AiPackSummary s)
        {
            if (s.IsComplete) return "Cài lại bộ";
            if (s.UpdateAvailable > 0 && s.Missing == 0) return "Cập nhật bộ";
            return "Cài trọn bộ";
        }

        #endregion
    }
}
