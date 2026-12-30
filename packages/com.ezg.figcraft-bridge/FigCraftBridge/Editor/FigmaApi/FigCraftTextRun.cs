namespace FigCraftBridge.Editor.FigmaApi
{
    /// <summary>One FigCraft style run: code points [start, end) and the family it sets (empty = the layer's).</summary>
    public class FigCraftTextRun
    {
        public int start;
        public int end;
        public string fontFamily;
    }
}
