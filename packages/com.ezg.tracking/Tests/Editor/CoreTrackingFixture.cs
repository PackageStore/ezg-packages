using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using NUnit.Framework;
using UnityEngine;

namespace Ezg.Tracking.Tests
{
    /// <summary>Đích gửi, đồng hồ và chỗ nhớ giả; mọi event gửi ra đều được soát theo <c>Schema/core-events.json</c>.</summary>
    public abstract class CoreTrackingFixture
    {
        #region Fields

        private const string SCHEMA_PATH = "Packages/com.ezg.tracking/Schema/core-events.json";
        private const string PARAM_CUSTOM_PREFIX = "custom_";

        protected sealed class SentEvent
        {
            public string Name;
            public Dictionary<string, object> Parameters;

            public object this[string key] => Parameters.TryGetValue(key, out var value) ? value : null;
        }

        private sealed class MemoryStore : ITrackingStore
        {
            private readonly Dictionary<string, object> _values = new Dictionary<string, object>();

            public string GetString(string key) => _values.TryGetValue(key, out var v) ? (string)v : string.Empty;
            public void SetString(string key, string value) => _values[key] = value;
            public int GetInt(string key) => _values.TryGetValue(key, out var v) ? (int)v : 0;
            public void SetInt(string key, int value) => _values[key] = value;
            public void Delete(string key) => _values.Remove(key);
            public void Flush() { }
        }

#pragma warning disable 0649
        [Serializable]
        private sealed class Schema
        {
            public SchemaEvent[] events;
        }

        [Serializable]
        private sealed class SchemaEvent
        {
            public string name;
            public bool allowCustomParams;
            public SchemaParam[] @params;
        }

        [Serializable]
        private sealed class SchemaParam
        {
            public string name;
            public string type;
            public bool required;
            public string[] values;
            public double min = double.NaN;
        }
#pragma warning restore 0649

        private static Schema _schema;

        protected readonly List<SentEvent> Sent = new List<SentEvent>();
        protected double Now;
        protected long Utc;
        protected bool SinkReady;
        private MemoryStore _store;
        private readonly List<string> _schemaErrors = new List<string>();

        #endregion

        #region Setup

        [SetUp]
        public void SetUp()
        {
            _store = new MemoryStore();
            Now = 100;
            Utc = 1_800_000_000;
            SinkReady = true;
            Sent.Clear();
            _schemaErrors.Clear();
            Boot();
        }

        [TearDown]
        public void TearDown()
        {
            CoreTracking.ResetState();
            TrackingService.IsTracking = true;
            CollectionAssert.IsEmpty(_schemaErrors);
        }

        /// <summary>App vừa mở: mọi thứ trong bộ nhớ mất, chỗ nhớ trên đĩa còn.</summary>
        protected void Boot()
        {
            CoreTracking.ResetState();
            TrackingService.IsTracking = true;
            CoreTracking.Verbose = false;
            CoreTracking.Store = _store;
            CoreTracking.Clock = () => Now;
            CoreTracking.UtcNowSeconds = () => Utc;
            CoreTracking.SinkReady = () => SinkReady;
            CoreTracking.Sender = (name, parameters) =>
            {
                // CoreTracking nuốt exception của đích gửi: gom lỗi lại, TearDown mới chốt.
                CheckSchema(name, parameters);
                Sent.Add(new SentEvent { Name = name, Parameters = parameters });
            };
        }

        #endregion

        #region Helpers

        /// <summary>Thời gian trôi khi app đang mở.</summary>
        protected void Play(double seconds)
        {
            Now += seconds;
            Utc += (long)seconds;
            CoreTracking.Tick();
        }

        /// <summary>App vào nền rồi quay lại sau <paramref name="seconds"/> giây.</summary>
        protected void Background(long seconds)
        {
            CoreTracking.OnAppPaused();
            Now += seconds;
            Utc += seconds;
            CoreTracking.OnAppResumed();
        }

        protected SentEvent Single(string name) => Sent.Single(e => e.Name == name);

        protected List<SentEvent> All(string name) => Sent.Where(e => e.Name == name).ToList();

        protected static IEnumerable<string> SchemaEventNames() => LoadSchema().events.Select(e => e.name);

        private void CheckSchema(string name, Dictionary<string, object> parameters)
        {
            var definition = LoadSchema().events.FirstOrDefault(e => e.name == name);
            if (definition == null)
            {
                _schemaErrors.Add($"event '{name}' không có trong schema");
                return;
            }

            foreach (var param in definition.@params)
            {
                var label = $"{name}.{param.name}";
                if (!parameters.TryGetValue(param.name, out var value))
                {
                    if (param.required) _schemaErrors.Add($"{label}: thiếu param bắt buộc");
                    continue;
                }

                var expected = param.type == "string" ? typeof(string) : param.type == "int64" ? typeof(long) : typeof(double);
                if (value.GetType() != expected)
                {
                    _schemaErrors.Add($"{label}: kiểu {value.GetType().Name}, sheet cần {param.type}");
                    continue;
                }

                var text = Convert.ToString(value, CultureInfo.InvariantCulture);
                if (param.values != null && param.values.Length > 0 && !param.values.Contains(text))
                    _schemaErrors.Add($"{label}: '{text}' ngoài danh sách giá trị");
                if (!double.IsNaN(param.min) && Convert.ToDouble(value) < param.min)
                    _schemaErrors.Add($"{label}: {text} nhỏ hơn {param.min}");
            }

            foreach (var key in parameters.Keys.Except(definition.@params.Select(p => p.name)))
                if (!definition.allowCustomParams || !key.StartsWith(PARAM_CUSTOM_PREFIX))
                    _schemaErrors.Add($"{name}: param '{key}' ngoài schema");
        }

        private static Schema LoadSchema()
        {
            return _schema ??= JsonUtility.FromJson<Schema>(
                System.IO.File.ReadAllText(System.IO.Path.GetFullPath(SCHEMA_PATH)));
        }

        #endregion
    }
}
