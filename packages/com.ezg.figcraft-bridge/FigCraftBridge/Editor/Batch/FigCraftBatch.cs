using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using FigCraftBridge.Editor.FigmaApi;
using FigCraftBridge.Editor.Settings;
using FigCraftBridge.Editor.Utils;
using FigCraftBridge.Editor.Verify;
using UnityEditor;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace FigCraftBridge.Editor.Batch
{
    /// <summary>
    ///     Headless import for agents and CI: read the FigCraft file, import the named screens, run the
    ///     visual check on each, write a JSON report and exit with a code. The settings asset on disk is
    ///     left as it was: every override lives in memory for this run only.
    /// </summary>
    /// <remarks>
    ///     Batch entry: <c>Unity -batchmode -projectPath . -executeMethod FigCraftBridge.Editor.Batch.FigCraftBatch.Import</c>.
    ///     Environment: <c>FCB_FILE</c> (the .figcraft, project-relative; default the settings asset's),
    ///     <c>FCB_SCREENS</c> (frame names, comma separated; empty = every frame of the screens page),
    ///     <c>FCB_ROOT</c> (output root; default the settings asset's), <c>FCB_OFFLINE=1</c> (rebuild from the
    ///     cached document), <c>FCB_CHECK=0</c> (no visual check), <c>FCB_REPORT</c> (report path; default
    ///     <see cref="DefaultReportPath" />). Exit 0 = imported and every check passed; 1 = import error or a
    ///     check below its score; 2 = bad input (no settings asset, unknown screen name).
    ///     In an open Editor (Unity MCP, an agent script) call <see cref="RunAsync" /> instead.
    ///     <c>Tools~/figcraft_import.py</c> wraps this entry: it hashes each screen outside Unity and opens
    ///     Unity only for the screens that changed.
    /// </remarks>
    public static class FigCraftBatch
    {
        public const string DefaultReportPath = "Library/FigCraftBridge/batch-report.json";
        private const string Log = "[FigCraftBatch]";

        [Serializable]
        public class Options
        {
            public string file;
            public List<string> screens = new List<string>();
            public string root;
            public bool offline;
            public bool check = true;
            public string reportPath = DefaultReportPath;
        }

        [Serializable]
        public class ScreenResult
        {
            public string name;
            public string prefab;
            public bool imported;
            public bool checkedVisual;
            public bool passed;
            public float minScore;
            public float checkSeconds;
            public string folder;
            public List<string> failing = new List<string>();
            public string error;
        }

        [Serializable]
        public class Report
        {
            public string bridgeVersion = UnityEditor.PackageManager.PackageInfo
                .FindForAssembly(typeof(FigCraftBatch).Assembly)?.version;
            public string file;
            public bool offline;
            public int exitCode;
            public string error;
            public float readSeconds;
            public float importSeconds;
            public float checkSeconds;
            public List<ScreenResult> screens = new List<ScreenResult>();
            public string finishedUtc;
        }

        /// <summary>Batch entry; reads <see cref="Options" /> from the environment and exits Unity with the report's code.</summary>
        public static void Import()
        {
            var options = new Options
            {
                file = Env("FCB_FILE"),
                screens = SplitList(Env("FCB_SCREENS")),
                root = Env("FCB_ROOT"),
                offline = Env("FCB_OFFLINE") == "1",
                check = Env("FCB_CHECK") != "0",
                reportPath = string.IsNullOrEmpty(Env("FCB_REPORT")) ? DefaultReportPath : Env("FCB_REPORT")
            };
            new Run(options, report => Exit(report.exitCode)).Start();
        }

        /// <summary>Starts an import on the Editor update loop; <paramref name="done" /> gets the report on the main thread.</summary>
        public static void Start(Options options, Action<Report> done)
        {
            new Run(options, done).Start();
        }

        /// <summary>
        ///     Import <paramref name="options" />.screens (all screens when empty), check each and write the report.
        ///     Runs on the Editor update loop; await it from an Editor script.
        /// </summary>
        public static Task<Report> RunAsync(Options options)
        {
            var done = new TaskCompletionSource<Report>();
            new Run(options, report => done.TrySetResult(report)).Start();
            return done.Task;
        }

        private sealed class Run
        {
            private readonly Options m_Options;
            private readonly Action<Report> m_Done;
            private readonly Report m_Report = new Report();
            private readonly Stopwatch m_Watch = new Stopwatch();
            private FigCraftBridgeSettings m_Settings;
            private string m_SettingsPath;
            private byte[] m_SettingsBytes;
            private Task<FigmaFile> m_Read;
            private int m_Stage;

            public Run(Options options, Action<Report> done)
            {
                m_Options = options ?? new Options();
                m_Done = done;
            }

            public void Start()
            {
                try
                {
                    m_Settings = FigCraftBridgeSettingsProvider.FindUnityBridgeSettingsAsset();
                    if (m_Settings == null)
                    {
                        Finish(2, "No FigCraft Bridge settings asset in the project (create one from Project Settings > FigCraft Bridge).");
                        return;
                    }

                    // The importer saves the asset when it refreshes its lists; the run must leave it as git has it.
                    m_SettingsPath = AssetDatabase.GetAssetPath(m_Settings);
                    m_SettingsBytes = File.Exists(m_SettingsPath) ? File.ReadAllBytes(m_SettingsPath) : null;

                    if (!string.IsNullOrEmpty(m_Options.file)) m_Settings.FigCraftFile = m_Options.file;
                    if (!string.IsNullOrEmpty(m_Options.root))
                    {
                        m_Settings.AssetsRootFolder = m_Options.root;
                        m_Settings.ImageFillFolder = m_Options.root.TrimEnd('/') + "/Sprites";
                    }

                    m_Settings.OnlyImportListedScreens = true;
                    m_Settings.ImportSelectionOnly = true;
                    m_Report.file = m_Settings.FigCraftFile;
                    m_Report.offline = m_Options.offline;
                    FigCraftBridgeImporter.SuppressDialogs = true;
                    m_Watch.Start();

                    if (m_Options.offline)
                    {
                        var cached = FigmaApiUtils.LoadCachedDocument();
                        if (cached == null)
                        {
                            Finish(2, $"No cached document at {FigmaApiUtils.CachedDocumentPath}: run once without offline first.");
                            return;
                        }
                        if (!Select(cached)) return;
                        m_Report.readSeconds = 0f;
                        FigCraftBridgeImporter.SyncDocumentOffline();
                        m_Stage = 1;
                    }
                    else
                    {
                        m_Read = FigCraftBridgeImporter.DownloadCurrentDocument();
                        m_Stage = 0;
                    }

                    EditorApplication.update += Tick;
                }
                catch (Exception e)
                {
                    Finish(1, e.ToString());
                }
            }

            private void Tick()
            {
                try
                {
                    if (m_Stage == 0)
                    {
                        if (!m_Read.IsCompleted) return;
                        var document = m_Read.IsFaulted ? null : m_Read.Result;
                        if (document == null)
                        {
                            Finish(1, "Reading the FigCraft file failed: " + FigCraftBridgeImporter.LastImportError);
                            return;
                        }
                        m_Report.readSeconds = Seconds();
                        Debug.Log($"{Log} read {m_Report.readSeconds:0.0} s");
                        if (!Select(document)) return;
                        m_Watch.Restart();
                        FigCraftBridgeImporter.SyncDocument(document);
                        m_Stage = 1;
                        return;
                    }

                    if (m_Stage == 1)
                    {
                        if (FigCraftBridgeImporter.ImportInProgress) return;
                        m_Report.importSeconds = Seconds();
                        if (FigCraftBridgeImporter.LastImportError != null)
                        {
                            Finish(1, "Import failed: " + FigCraftBridgeImporter.LastImportError);
                            return;
                        }
                        Debug.Log($"{Log} import {m_Report.importSeconds:0.0} s ({(m_Options.offline ? "offline" : "file")})");
                        m_Stage = 2;
                        return;
                    }

                    EditorApplication.update -= Tick;
                    m_Watch.Restart();
                    var pass = CheckScreens();
                    m_Report.checkSeconds = Seconds();
                    Finish(pass ? 0 : 1, null);
                }
                catch (Exception e)
                {
                    Finish(1, e.ToString());
                }
            }

            /// <summary>Refresh the lists from the document and tick only the requested screens.</summary>
            private bool Select(FigmaFile document)
            {
                m_Settings.RefreshForUpdatedPages(document);
                m_Settings.RefreshForUpdatedScreens(document);
                m_Settings.RefreshForUpdatedComponents(document);
                var known = new HashSet<string>(m_Settings.ScreenNameOverrides.Select(r => r.FrameName));
                var unknown = m_Options.screens.Where(s => !known.Contains(s)).ToList();
                if (unknown.Count > 0)
                {
                    Finish(2, $"No frame on page '{m_Settings.ScreensPageName}' named: {string.Join(", ", unknown)}");
                    return false;
                }

                var all = m_Options.screens.Count == 0;
                foreach (var row in m_Settings.ScreenNameOverrides)
                {
                    row.ExcludeFromImport = !all && !m_Options.screens.Contains(row.FrameName);
                    if (!row.ExcludeFromImport) m_Report.screens.Add(new ScreenResult { name = row.FrameName });
                }
                Debug.Log($"{Log} {m_Report.screens.Count} screen(s): {string.Join(", ", m_Report.screens.Select(s => s.name))}");
                return true;
            }

            private bool CheckScreens()
            {
                var document = FigmaApiUtils.LoadCachedDocument();
                FigmaPaths.Configure(m_Settings, document.name);
                var frames = FigmaDataUtils.GetScreenNodes(document, m_Settings.ScreensPageName)
                    .GroupBy(n => n.name).ToDictionary(g => g.Key, g => g.First());
                var pass = true;
                foreach (var result in m_Report.screens)
                {
                    if (!frames.TryGetValue(result.name, out var frame))
                    {
                        result.error = "frame not in the cached document";
                        pass = false;
                        continue;
                    }

                    result.prefab = FigmaPaths.GetPathForScreenPrefab(frame, 0);
                    result.imported = !string.IsNullOrEmpty(result.prefab) && File.Exists(result.prefab);
                    if (!result.imported)
                    {
                        result.error = $"no prefab at {result.prefab}";
                        pass = false;
                        continue;
                    }
                    if (!m_Options.check)
                    {
                        result.passed = true;
                        continue;
                    }

                    var watch = Stopwatch.StartNew();
                    try
                    {
                        var check = FigmaVisualCheck.Run(result.prefab, refreshReference: true);
                        result.checkedVisual = true;
                        result.passed = check.passed;
                        result.minScore = check.minScore;
                        result.folder = check.folder;
                        result.failing = check.containers.Where(c => c.score < c.passScore)
                            .OrderBy(c => c.score - c.passScore)
                            .Select(c => $"{c.path} {c.score:0.000}/{c.passScore:0.00}").ToList();
                        Debug.Log($"{Log} check {result.name} {watch.Elapsed.TotalSeconds:0.0} s\n{check}");
                    }
                    catch (Exception e)
                    {
                        result.error = e.Message;
                        Debug.LogError($"{Log} check {result.name}: {e.Message}");
                    }
                    result.checkSeconds = (float)watch.Elapsed.TotalSeconds;
                    pass &= result.passed;
                }
                return pass && m_Report.screens.Count > 0;
            }

            private float Seconds()
            {
                return (float)m_Watch.Elapsed.TotalSeconds;
            }

            private void Finish(int code, string error)
            {
                EditorApplication.update -= Tick;
                FigCraftBridgeImporter.SuppressDialogs = false;
                RestoreSettings();
                m_Report.exitCode = code;
                m_Report.error = error;
                m_Report.finishedUtc = DateTime.UtcNow.ToString("o");
                if (error != null) Debug.LogError($"{Log} {error}");
                try
                {
                    var dir = Path.GetDirectoryName(m_Options.reportPath);
                    if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                    File.WriteAllText(m_Options.reportPath, JsonUtility.ToJson(m_Report, true));
                }
                catch (Exception e)
                {
                    Debug.LogError($"{Log} could not write {m_Options.reportPath}: {e.Message}");
                }
                Debug.Log($"{Log} exit {code} report {m_Options.reportPath}");
                m_Done(m_Report);
            }

            private void RestoreSettings()
            {
                if (m_Settings == null || string.IsNullOrEmpty(m_SettingsPath)) return;
                if (m_SettingsBytes == null) return;
                // A forced import also reloads the in-memory asset, so overrides that were never saved go too
                if (!File.Exists(m_SettingsPath) || !File.ReadAllBytes(m_SettingsPath).SequenceEqual(m_SettingsBytes))
                    File.WriteAllBytes(m_SettingsPath, m_SettingsBytes);
                AssetDatabase.ImportAsset(m_SettingsPath, ImportAssetOptions.ForceUpdate);
            }
        }

        private static string Env(string key)
        {
            return Environment.GetEnvironmentVariable(key);
        }

        private static List<string> SplitList(string value)
        {
            return (value ?? string.Empty).Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries)
                .Select(s => s.Trim()).Where(s => s.Length > 0).ToList();
        }

        private static void Exit(int code)
        {
            if (Application.isBatchMode) EditorApplication.Exit(code);
        }
    }
}
