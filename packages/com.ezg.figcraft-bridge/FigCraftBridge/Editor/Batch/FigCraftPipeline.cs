using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using FigCraftBridge.Editor.Skin;
using UnityEditor;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace FigCraftBridge.Editor.Batch
{
    /// <summary>
    ///     One pass in one Unity session: import any number of FigCraft files (their screens), skin the game prefabs
    ///     (<see cref="FigCraftSkin" />), then call one static method (a capture, a check). Two ways in, same request:
    ///     <list type="bullet">
    ///         <item>batch mode: <c>-executeMethod FigCraftBridge.Editor.Batch.FigCraftPipeline.Batch</c>, request at <c>FCB_REQUEST</c>;</item>
    ///         <item>an open Editor: drop <c>Library/FigCraftBridge/requests/&lt;id&gt;.request.json</c>; the Editor runs it when
    ///             idle and writes <c>&lt;id&gt;.result.json</c> next to it (Tools~ scripts do this when the project is open).</item>
    ///     </list>
    /// </summary>
    [InitializeOnLoad]
    public static class FigCraftPipeline
    {
        public const string RequestEnv = "FCB_REQUEST";
        public const string RequestFolder = "Library/FigCraftBridge/requests";
        private const string Log = "[FigCraftPipeline]";
        private const double PollSeconds = 0.5;

        [Serializable]
        public class Request
        {
            /// <summary>Imports in order (one per FigCraft file); each writes its report at its own reportPath.</summary>
            public FigCraftBatch.Options[] imports = Array.Empty<FigCraftBatch.Options>();

            /// <summary>Skin job JSON file (Tools~/figcraft_skin.py writes it); empty = no skin.</summary>
            public string skinJob;

            /// <summary>Static method run last, <c>Namespace.Type.Method</c> (no parameters, or one string: the request path).</summary>
            public string after;

            /// <summary>Where the result goes; default the request path with <c>.result.json</c>.</summary>
            public string result;
        }

        [Serializable]
        public class Result
        {
            public int exitCode;
            public string error;
            public int[] importExit = Array.Empty<int>();
            public float[] importSeconds = Array.Empty<float>();
            public int skinExit = -1;
            public float skinSeconds;
            public int afterExit = -1;
            public float afterSeconds;
            public float seconds;
            public bool batchMode;
            public string finishedUtc;
        }

        private static double s_NextPoll;
        private static bool s_Busy;

        static FigCraftPipeline()
        {
            if (Application.isBatchMode) return;
            EditorApplication.update += Poll;
        }

        #region Public

        /// <summary>Batch entry: runs the request at <c>FCB_REQUEST</c>, writes its result and exits with its code.</summary>
        public static void Batch()
        {
            var path = Environment.GetEnvironmentVariable(RequestEnv);
            if (string.IsNullOrEmpty(path) || !File.Exists(path))
            {
                Debug.LogError($"{Log} {RequestEnv} names no request file: {path}");
                EditorApplication.Exit(2);
                return;
            }
            Start(path, result => EditorApplication.Exit(result.exitCode));
        }

        /// <summary>Runs the request file at <paramref name="path" /> on the Editor update loop; <paramref name="done" /> gets the result.</summary>
        public static void Start(string path, Action<Result> done)
        {
            var watch = Stopwatch.StartNew();
            var result = new Result { batchMode = Application.isBatchMode };
            Request request;
            try
            {
                request = JsonUtility.FromJson<Request>(File.ReadAllText(path));
            }
            catch (Exception e)
            {
                result.exitCode = 2;
                result.error = "unreadable request: " + e.Message;
                Finish(path, null, result, watch, done);
                return;
            }

            var imports = request.imports ?? Array.Empty<FigCraftBatch.Options>();
            result.importExit = new int[imports.Length];
            result.importSeconds = new float[imports.Length];
            var index = 0;

            void Next()
            {
                if (index < imports.Length)
                {
                    var i = index++;
                    var step = Stopwatch.StartNew();
                    FigCraftBatch.Start(imports[i], report =>
                    {
                        result.importExit[i] = report.exitCode;
                        result.importSeconds[i] = (float)step.Elapsed.TotalSeconds;
                        // 2 = could not run (no settings, unknown frame): the skin would work from stale prefabs
                        if (report.exitCode == 2)
                        {
                            result.error = $"import {imports[i].file}: {report.error}";
                            result.exitCode = 2;
                            Finish(path, request, result, watch, done);
                            return;
                        }
                        Next();
                    });
                    return;
                }

                // A failed visual check (a small icon off by a few pixels) still skins, as Tools~/figcraft_skin.py always did
                if (result.importExit.Any(c => c != 0)) result.exitCode = 1;
                if (!string.IsNullOrEmpty(request.skinJob))
                {
                    var step = Stopwatch.StartNew();
                    try
                    {
                        var reports = FigCraftSkin.SkinJson(File.ReadAllText(request.skinJob));
                        result.skinExit = reports.Contains("\"ok\": false") ? 1 : 0;
                    }
                    catch (Exception e)
                    {
                        result.skinExit = 1;
                        result.error = "skin: " + e.Message;
                        Debug.LogError($"{Log} skin: {e}");
                    }
                    result.skinSeconds = (float)step.Elapsed.TotalSeconds;
                    if (result.skinExit != 0) result.exitCode = 1;
                }

                if (!string.IsNullOrEmpty(request.after))
                {
                    var step = Stopwatch.StartNew();
                    result.afterExit = RunAfter(request.after, path, out var error);
                    result.afterSeconds = (float)step.Elapsed.TotalSeconds;
                    if (error != null) result.error = (result.error == null ? "" : result.error + "; ") + "after: " + error;
                    if (result.afterExit != 0) result.exitCode = Math.Max(result.exitCode, 1);
                }
                Finish(path, request, result, watch, done);
            }

            Next();
        }

        #endregion

        #region Private

        private static void Poll()
        {
            if (s_Busy || EditorApplication.timeSinceStartup < s_NextPoll) return;
            s_NextPoll = EditorApplication.timeSinceStartup + PollSeconds;
            if (EditorApplication.isCompiling || EditorApplication.isUpdating || EditorApplication.isPlayingOrWillChangePlaymode) return;
            if (!Directory.Exists(RequestFolder)) return;

            var next = Directory.GetFiles(RequestFolder, "*.request.json").OrderBy(File.GetLastWriteTimeUtc).FirstOrDefault();
            if (next == null) return;

            var running = next.Substring(0, next.Length - ".request.json".Length) + ".running.json";
            try
            {
                File.Move(next, running);
            }
            catch (IOException)
            {
                return;
            }
            s_Busy = true;
            Debug.Log($"{Log} request {Path.GetFileName(next)}");
            Start(running, _ =>
            {
                s_Busy = false;
                try
                {
                    File.Delete(running);
                }
                catch (IOException) { }
            });
        }

        private static int RunAfter(string method, string requestPath, out string error)
        {
            error = null;
            var cut = method.LastIndexOf('.');
            if (cut <= 0)
            {
                error = "not Namespace.Type.Method: " + method;
                return 2;
            }
            var typeName = method.Substring(0, cut);
            var type = AppDomain.CurrentDomain.GetAssemblies().Select(a => a.GetType(typeName, false)).FirstOrDefault(t => t != null);
            var info = type?.GetMethod(method.Substring(cut + 1), BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic);
            if (info == null)
            {
                error = "no static method " + method;
                return 2;
            }
            try
            {
                var args = info.GetParameters().Length == 1 ? new object[] { requestPath } : null;
                var value = info.Invoke(null, args);
                return value is int code ? code : value is bool ok ? ok ? 0 : 1 : 0;
            }
            catch (Exception e)
            {
                error = (e.InnerException ?? e).Message;
                Debug.LogError($"{Log} {method}: {e.InnerException ?? e}");
                return 1;
            }
        }

        private static void Finish(string path, Request request, Result result, Stopwatch watch, Action<Result> done)
        {
            result.seconds = (float)watch.Elapsed.TotalSeconds;
            result.finishedUtc = DateTime.UtcNow.ToString("o");
            var target = !string.IsNullOrEmpty(request?.result) ? request.result : ResultPath(path);
            try
            {
                var dir = Path.GetDirectoryName(target);
                if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                File.WriteAllText(target + ".tmp", JsonUtility.ToJson(result, true));
                if (File.Exists(target)) File.Delete(target);
                File.Move(target + ".tmp", target);
            }
            catch (Exception e)
            {
                Debug.LogError($"{Log} could not write {target}: {e.Message}");
            }
            Debug.Log($"{Log} exit {result.exitCode} in {result.seconds:0.0} s → {target}");
            done?.Invoke(result);
        }

        private static string ResultPath(string requestPath)
        {
            foreach (var suffix in new[] { ".request.json", ".running.json", ".json" })
                if (requestPath.EndsWith(suffix, StringComparison.Ordinal))
                    return requestPath.Substring(0, requestPath.Length - suffix.Length) + ".result.json";
            return requestPath + ".result.json";
        }

        #endregion
    }
}
