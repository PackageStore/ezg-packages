# Code game trong asmdef gọi module UI Motion

Module UI Motion nằm trong **Assembly-CSharp** (không có asmdef, vì DOTween Modules ở `Assembly-CSharp-firstpass`). Code
của game nằm trong một asmdef (vd `Game.UI`, `Game.Features`) **không thấy** class của module: assembly có asmdef không tham
chiếu được Assembly-CSharp. Quy chuẩn mục 6 luật 25.

Đừng: chép code module vào asmdef, thêm asmdef cho module, hay `Reflection` gọi tên class mỗi lần. Làm theo ba phần dưới.

## 1. Hook trong asmdef của game

Một class tĩnh giữ delegate, **có đường lùi** khi chưa gán (test, scene chạy riêng, project chưa cài module): game vẫn chạy,
chỉ không có motion.

```csharp
namespace Game.UI
{
    /// <summary>Cửa gọi motion UI cho code trong asmdef này. Bridge ở Assembly-CSharp gán delegate lúc boot.</summary>
    public static class GameUiMotion
    {
        public static System.Action<GameObject, bool, System.Action> SetActiveHook;
        public static System.Action<RectTransform> PunchHook;
        public static System.Action<RectTransform> ShakeHook;
        public static System.Action<RectTransform, int, float> StaggerHook;   // container, order (0 con / 1 tâm / 2 đọc), delay

        public static void SetActive(GameObject go, bool on, System.Action done = null)
        {
            if (SetActiveHook != null) { SetActiveHook(go, on, done); return; }
            go.SetActive(on);                 // lùi: bật / tắt thẳng
            done?.Invoke();
        }

        public static void Punch(RectTransform r) => PunchHook?.Invoke(r);
        public static void Shake(RectTransform r) => ShakeHook?.Invoke(r);
        public static void Stagger(RectTransform container, int order, float delay = 0f) => StaggerHook?.Invoke(container, order, delay);
    }
}
```

Chỉ mở đúng những việc game cần (bật / tắt có motion, nảy, rung, đếm số, hiện lần lượt, chọn tab…). Kiểu tham số là kiểu của
Unity / .NET (không dùng enum của module trong chữ ký: asmdef không thấy enum đó).

## 2. Bridge ở Assembly-CSharp, ngoài folder module

File thường đặt ở `Assets/<…>/UIMotionBridge/` (Assembly-CSharp, NGOÀI folder module — module thay nguyên folder khi nâng bản).

```csharp
using Assets._Project.Core.Modules.UIMotion;
using UnityEngine;

public static class GameUiMotionBridge
{
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
    private static void Install()
    {
        Game.UI.GameUiMotion.SetActiveHook = (go, on, done) => UIMotion.SetActiveAnimated(go, on, done);
        Game.UI.GameUiMotion.PunchHook = r => UIMotion.Punch(r);
        Game.UI.GameUiMotion.ShakeHook = r => UIMotion.Shake(r);
        Game.UI.GameUiMotion.StaggerHook = (c, order, delay) =>
        {
            var list = c.GetComponent<UIMotionLayoutTransition>();
            if (list != null) { list.Order = (UIMotionStaggerOrder)order; list.Delay = delay; list.Show(); }
        };
    }
}
```

- Hiện lần lượt: ưu tiên gắn component List (có `Order`) rồi gọi `Show()`; cần tự lệch thì lấy nhịp bằng
  `UIMotionLayoutTransition.StaggerSteps(container, items, order, steps)` — đừng viết lại thuật toán lệch.
- Sự kiện module → game (haptic, tiếng riêng của nút trong UI này): nghe `UIMotionFeedback.Emitted` trong bridge, lọc theo
  nguồn thuộc UI của game.
- Feature cần một dịch vụ của module (vd coin bay về thanh tiền): khai **interface** trong asmdef của feature, adapter ở
  Assembly-CSharp implement và tự gán lúc boot.

## 3. Gắn component vào prefab

Component motion (Panel, Backdrop, Button, Tabs, List…) vẫn gắn lên prefab như thường — prefab không biết asmdef. Gắn bằng
**editor tool của project** (Assembly-CSharp-Editor: gọi `UIMotionBinder` hoặc `AddComponent` theo luật của project), được builder
UI của game gọi khi dựng prefab, kèm menu "gắn lại cho prefab đang có". Không gắn tay: merge / dựng lại prefab là mất, và phải
gắn lại được bằng một lệnh (quy chuẩn 6 luật 26).

## Kiểm

- Tắt bridge (comment `Install`) → game vẫn chạy, popup bật / tắt thẳng: đường lùi đúng.
- Gate trên folder UI của game sạch; ghi tên hook + bridge + tool gắn vào `ProjectSettings/UIMotionProject.md`.
