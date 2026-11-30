using System;

namespace FigCraftBridge.Runtime.UI
{
    /// <summary>
    ///     Marks a serialized field that a FigCraft layer must fill through its <c>bind</c> tag. The skin lists every such
    ///     field it left empty (report <c>unbound</c>). The skin matches any attribute class named <c>FigBindAttribute</c>,
    ///     so a game assembly that does not reference this package can declare its own.
    /// </summary>
    [AttributeUsage(AttributeTargets.Field)]
    public sealed class FigBindAttribute : Attribute
    {
        public FigBindAttribute(string path = null)
        {
            Path = path;
        }

        /// <summary>The game node path the field expects (shown in the report).</summary>
        public string Path { get; }
    }
}
