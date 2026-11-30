using FigCraftBridge.Runtime.UI;
using UnityEngine;
using UnityEngine.UI;

namespace FigCraftBridge.Tests
{
    /// <summary>Controller on the game prefab of <see cref="FigCraftSkinTests" />.</summary>
    public class SkinTestController : MonoBehaviour
    {
        [SerializeField] private Button _close;
        [SerializeField] private Button _newButton;
        [SerializeField] private Button[] _tabs;
        [SerializeField] private GameObject _panel;
        [FigBind("Panel/Missing")] [SerializeField] private Button _missing;

        public Button Close => _close;
        public Button NewButton => _newButton;
        public Button[] Tabs => _tabs;
        public GameObject Panel => _panel;
    }
}
