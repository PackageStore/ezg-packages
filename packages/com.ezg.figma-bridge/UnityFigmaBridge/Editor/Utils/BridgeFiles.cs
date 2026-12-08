using System.IO;
using System.Linq;
using System.Text;

namespace UnityFigmaBridge.Editor.Utils
{
    /// <summary>
    ///     Writes of files the import makes again on every run (image downloads, sidecars, axis intents)
    ///     that leave a file alone when it already holds the same bytes: an unchanged file keeps its time
    ///     and Unity does not import it again.
    /// </summary>
    internal static class BridgeFiles
    {
        /// <summary>Writes <paramref name="bytes"/> unless the file already holds them; true when written.</summary>
        public static bool WriteBytesIfChanged(string path, byte[] bytes)
        {
            if (bytes != null && File.Exists(path) && new FileInfo(path).Length == bytes.Length &&
                File.ReadAllBytes(path).SequenceEqual(bytes))
                return false;
            File.WriteAllBytes(path, bytes ?? new byte[0]);
            return true;
        }

        /// <summary>Writes <paramref name="text"/> as UTF-8 (no BOM, as File.WriteAllText) unless the file already holds it; true when written.</summary>
        public static bool WriteTextIfChanged(string path, string text) =>
            WriteBytesIfChanged(path, new UTF8Encoding(false).GetBytes(text ?? ""));
    }
}
