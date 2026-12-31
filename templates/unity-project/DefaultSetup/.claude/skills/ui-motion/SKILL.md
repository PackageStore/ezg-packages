---
name: ui-motion
description: "Motion, VFX UI, sfx và màn diễn theo kịch bản cho UI Unity (uGUI) bằng module UI Motion và quy chuẩn đi kèm, dùng cho mọi project. Dùng khi làm, hỏi, duyệt motion / hiệu ứng / sfx của screen, popup, nút, list, toggle, tab, card, slider, sheet, toast, tooltip, counter, badge, timer; màn cần diễn như mở rương, gacha, lên cấp, mở khoá, ghép / nâng cấp, thắng / thua, quà mỗi ngày, vòng quay, chào bán gói IAP, mua gói, nhận thưởng (tự đề xuất kịch bản, không hỏi ý tưởng); quét sáng nút, viền sáng, coin bay; UIRole, Profile, theme Casual / Funny / Serious, RoleMap, Settings, đóng screen, gate M-1 … M-14; khảo sát project, đưa module vào hoặc nâng bản, quét và gắn prefab, kể cả khi user không nhắc quy chuẩn. Triggers: 'add UI motion', 'button feedback', 'popup animation', 'UI juice', 'UI VFX', 'chest opening', 'gacha reveal', 'level up screen', 'victory screen', 'IAP offer popup', 'starter pack', 'retrofit UI motion'. Không dùng cho animation nhân vật, quái, VFX trong thế giới game."
argument-hint: [việc cần làm] [prefab / screen]
---

# UI Motion: làm theo quy chuẩn, ở mọi project

Skill này **không chứa thông tin riêng của project nào**. Có ba nguồn, mỗi nguồn giữ một loại:

| Nguồn | Giữ gì | Ở đâu |
|---|---|---|
| Quy chuẩn của module | Luật chung: role, motion mặc định, sfx, quy tắc kỹ thuật, gate | `<module>/Docs/UIMotion_QuyChuan.md`; skill mang sẵn bản chép cùng bản ở `<skill>/docs/` (kèm `README.md`, `CHANGELOG.md`, `Samples/`) cho project chưa có module |
| File riêng của project | Điều chỉ đúng cho project đang làm: class tự có motion, audio manager, chỗ đóng screen, thói quen đặt tên, quyết định, bẫy | `ProjectSettings/UIMotionProject.json` (luật máy đọc) và `ProjectSettings/UIMotionProject.md` (ghi chú) |
| Script của skill | Khảo sát project, sinh hai file trên, kiểm file luật, cài module | `scripts/uimotion.mjs` (Node 18+, không cần cài gì) |

Luật polish dùng chung (rule `game-polish`, `.claude/docs/PolishRules.md` §6 feedback / juice / nhịp giữ – loé – bay, §9.4
popup, §9.9 input) áp song song: quy chuẩn module thắng ở chỗ hai bên cùng nói, PolishRules bổ sung chỗ module chưa nói.

**Project sinh từ EZG template không có sẵn module.** Motion mặc định của template là `UITransition` (mở / đóng màn,
preset `TransitionAnimationObject`) + `JumpInJumpOut` / `TweenAnimation` (tween Inspector của template, thay `DOTweenAnimation`
vì template không có DOTween Pro) trên `button_template` — xem `refactor-ui` §5 và
`.claude/docs/ui-designer-pass.md` D5. Chưa cài module thì làm theo các đường đó; số trong quy chuẩn module **chỉ** áp khi
module đã vào project (§1 "Chưa có module": hỏi user trước khi đưa vào). Đưa module vào rồi thì nó thay các đường trên ở
những role nó phủ — khai class tự có motion của template (`UITransition`, `JumpInJumpOut`, `TweenAnimation`, `ShowingObjectController`)
vào `componentRules` để tool không gắn chồng.

Số px trong quy chuẩn module tính trên canvas **1080×1920**. Canvas chuẩn EZG là **1080×2400** cùng bề ngang 1080, nên
quãng trượt / offset cố định của quy chuẩn (tính bằng px) giữ nguyên; chuyển động "từ mép màn" thì neo theo mép thật của
canvas, không chép số px dọc của canvas 1920.

Điều về project đang làm chỉ lấy từ file riêng của nó hoặc từ chính project (khảo sát, đọc code). **Không dùng trí nhớ về
project khác**: tên class, số, keyword của project A sai ở project B. Thiếu thì khảo sát rồi hỏi user, rồi ghi vào file
riêng của project. Không ghi thông tin project vào skill này, cũng không ghi vào folder module.

`<skill>` dưới đây là folder chứa file này. Lệnh chạy từ gốc project Unity hoặc truyền `--project <gốc>`.

## 1. Định vị

```bash
node <skill>/scripts/uimotion.mjs survey --project <gốc project>
```

In: Unity, module UI Motion (đường dẫn, bản), quy chuẩn, asset của project (có nằm trong folder module không), file riêng,
ứng viên (class tự có motion, class bấm được, audio manager), bẫy môi trường. Báo cáo đủ: `Logs/UIMotionSurvey.md`
(ghi đè mỗi lần chạy, không sửa tay). Project lớn mất vài chục giây. Chỉ đọc file, chạy được khi Unity đang mở project.

- **Chưa có module**: hỏi user có đưa module vào không, rồi làm theo `reference/retrofit.md`.
- **Asset nằm trong folder module** (bản 0.3 trở về trước): dời ra trước khi làm gì khác (`reference/retrofit.md`, bước 3).
- **Bản quy chuẩn lệch bản module** (`Phiên bản` đầu quy chuẩn ≠ `UIMotionDefaults.Version`): báo user, tài liệu và code không cùng bản.

## 2. File riêng của project

- **Đã có** `UIMotionProject.md`: đọc hết (ngắn). Có `UIMotionProject.json`: đọc. Survey báo "ứng viên mới chưa có trong
  file luật" hay "file luật nhắc class không còn" thì nêu ra với user.
- **Chưa có**: `node <skill>/scripts/uimotion.mjs init`. Script ghi vào file luật: dòng class của project đã có trong RoleMap
  (tuning đang chạy) và ứng viên độ tin cao; dòng RoleMap mang class không có trong project thì vào `componentRulesRemove`;
  còn lại đưa vào mục "Cần xác nhận" của ghi chú. Đọc lại cùng user những gì script đã ghi, đi qua mục "Cần xác nhận" (mỗi
  dòng có bằng chứng), sửa file luật, kiểm: `node <skill>/scripts/uimotion.mjs check-rules`. Rồi áp vào Unity: menu
  **Tools/UI Motion/Áp luật riêng của project** (hoặc batch `UIMotionBatch.ApplyProjectRulesBatch` trên bản chép, xem
  `reference/unity-batch.md`).
- Schema, ai ghi gì, khi nào cập nhật: `reference/project-files.md`. Đọc trước khi sửa một trong hai file.

## 3. Đọc quy chuẩn

1. Quy chuẩn: project có module thì đọc `<module>/Docs/UIMotion_QuyChuan.md` (đúng bản module của project; survey in
   đường dẫn). Project chưa có module: đọc bản đi kèm skill, `<skill>/docs/UIMotion_QuyChuan.md` (cùng bản với skill;
   `README.md`, `CHANGELOG.md`, `Samples/` cũng ở đó). `docs/` là bản chép `Docs` của module, không sửa ở đây. Không thấy
   ở đâu thì dừng và báo user, không làm theo trí nhớ.
2. Đọc từ đầu tới hết mục 0: phiên bản, phần "Đổi so với", năm nguyên tắc gốc.
3. Grep `^#{2,3} ` lấy danh sách mục kèm số dòng. Chọn **mọi** mục dính tới việc (một cái nút dính role, keyword, luật gắn,
   motion mặc định, sfx, gate), đọc bằng Read với offset / limit. Gặp dẫn chéo ảnh hưởng tới việc thì đọc luôn.
4. Việc lớn (đưa module vào project, duyệt cả game, thêm role mới cho module): đọc hết file.
5. Người ghép UI cần các bước ngắn: `README.md` cùng thư mục. Thay đổi từng bản: `CHANGELOG.md`.

## 4. Làm

- Luật chung theo quy chuẩn, ghi số mục ("theo 6.6", "gate M-11"). Điều riêng của project theo file riêng, ghi rõ
  ("theo UIMotionProject.md: đóng popup ở UIManager.ClosePopup").
- Chỉ dùng cơ chế phía Unity của module (component, RoleMap, Profile, Settings, menu Tools/UI Motion, batch). Không viết
  tween tay cho từng screen khi module đã có role / component cho việc đó.
- **Không sửa folder module trong project game**: module thay nguyên folder khi nâng bản, sửa tay là mất. Cần module làm
  khác thì sửa ở nguồn module (repo phát triển module), tăng bản, rồi cài lại.
- **Màn người chơi ngồi xem** (mở rương, gacha, lên cấp, mở khoá, ghép, kết quả trận, quà ngày, vòng quay, chào gói IAP, mua gói, nhận
  thưởng, và màn tương tự): làm theo `reference/ceremony.md`. Tự chọn một kịch bản trong quy chuẩn 12.1 (không có thì viết theo năm nhịp ở 12.4), nói một
  câu, dựng, gửi GIF. **Không hỏi người dùng ý tưởng, không đưa nhiều phương án để họ chọn.**
- Hiệu ứng ánh sáng / hạt trên UI thường (nút chính quét sáng, viền ô đang trang bị, tia khi nhận, coin có vệt sáng, sóng lan từ chỗ ngón chạm): quy chuẩn mục
  13; bật có chủ đích, một màn một khối tự quét sáng, không trong item của list.
- Game art khối / pixel muốn popup / screen hiện có viền vỡ ô vuông thay vì chỉ mờ dần: component tuỳ chọn `UIMotionPixelEdge`
  trên khung (quy chuẩn mục 4, đoạn "Viền ô vuông"). Cell theo lưới art của chính game, Edge theo lời user; ghi khung nào có và
  hai số đó vào `UIMotionProject.md`, không ghi vào skill / module.
- Thanh tab dạng tấm (bottom nav: tab đang chọn là tấm lớn trượt qua lại, tab là Button, game quyết định tab): một
  `indicator` đứng trước các tab, UI Motion Tabs bật Match Width + Punch Selected, tắt Follow Clicks; game gọi
  `UIMotionTabs.Select(i)` sau khi nhận đổi tab (quy chuẩn mục 4, đoạn "Thanh tab dạng tấm"). Không viết ở code game việc
  gửi lại `Select` mỗi frame hay tự kéo indicator về: module đã lo (từ 0.7.1).
- Lưới / hàng hiện lần lượt: chọn `Order` trên component List — lan từ tâm cho khối đặt giữa màn (thẻ thưởng, rương), thứ tự
  đọc cho lưới người chơi đọc từng ô (kho đồ, ô ghép); mặc định thứ tự con (quy chuẩn mục 4, "Thứ tự hiện của List"). Không viết
  lại thuật toán lệch ở code game: gọi `UIMotionLayoutTransition.StaggerSteps`.
- List cuộn tái dùng ô (EnhancedScroller, LoopScrollRect…): module tự bỏ qua cả nhánh (từ 0.8.0). Class tái dùng ô riêng của
  project: luật Component `skipChildren: true` trong file luật (quy chuẩn 3.4).
- CTA chính "thở": bật **Thở lúc nghỉ** trên `UIMotionButton`, không tween thở bằng code game trên chính nút (nút sẽ mất nhấn).
  Chỉ một CTA mỗi màn, không trong list (quy chuẩn mục 4, "CTA thở").
- Số Profile dev đã duyệt (thời lượng coin bay…): Ghi đè của project + `profile.params` trong file luật, không sửa list ghi đè
  của preset (quy chuẩn 2.1). Áp preset không làm mất các số này.
- HUD trong trận (số bay theo hitstop, toast / banner theo nhịp lượt): để code game lo, khai class "Đã có motion"; ScreenFx bật
  Theo thời gian game nếu rung / loé phải dừng theo hitstop (quy chuẩn mục 4, "HUD trong trận").
- Code UI của game nằm trong **asmdef** (không thấy module ở Assembly-CSharp): hook + bridge theo `reference/asmdef-bridge.md`
  (quy chuẩn 6 luật 25). Không chép code module vào asmdef, không thêm asmdef cho module.
- Code riêng của project (sink sfx nối audio manager, chỗ đóng screen) đặt trong code của project. Mẫu sink và cách map:
  `reference/sfx-sink.md`.
- Điều mới về project (class mới tự có motion, keyword theo cách đặt tên, quyết định lệch quy chuẩn, bẫy môi trường): luật
  máy đọc vào `UIMotionProject.json` rồi áp lại; ghi chú, quyết định kèm ngày vào `UIMotionProject.md`.
- Muốn làm khác quy chuẩn: nói lệch mục nào và vì sao, để user quyết, ghi quyết định vào `UIMotionProject.md`. Không lặng
  lẽ làm khác. Thấy quy chuẩn tự mâu thuẫn hoặc lệch code module: nói ra, không tự chọn một bên.

## 5. Kiểm trước khi trả lời xong

- Màn diễn: chạy hết bảng kiểm mục 5 của `reference/ceremony.md`.
- Gắn / sửa motion cho prefab, screen: soát rule gate liên quan; chạy được thì chạy gate (Tools/UI Motion/Kiểm tra (gate),
  hoặc batch `UIMotionLint.RunCli` / `UIMotionBatch.ScanReportBatch` trên bản chép — `reference/unity-batch.md`).
- Quay GIF để duyệt motion trong Editor: tween chạy theo giờ thật, cách quay cho đúng nhịp — `reference/unity-batch.md`, mục
  "Quay GIF kiểm motion".
- Sửa file luật: `check-rules` sạch, nhắc áp lại trong Unity.
- **Sau khi merge nhánh khác về** (có đụng prefab UI): chạy lại tool gắn của project (menu gắn UI Motion / builder) rồi gate cho
  folder UI — merge có thể đè prefab bằng bản chưa có component motion (popup bật / tắt cụt, không lỗi nào báo). Quy chuẩn 6
  luật 26.
- Thêm role / component cho module (ở nguồn module): soát mục Định nghĩa "xong" của quy chuẩn.
- Cuối câu trả lời một dòng: phiên bản quy chuẩn, các mục đã áp, file riêng của project đã đọc / sửa.

## Script

| Lệnh | Làm gì |
|---|---|
| `survey [--out <folder>] [--json]` | Khảo sát, ghi `Logs/UIMotionSurvey.md` + `.json`, in tóm tắt |
| `init [--force]` | Sinh `UIMotionProject.json` + `.md` nếu chưa có; `--force` ghi bản `.new` bên cạnh để so, không ghi đè |
| `check-rules [--file <json>]` | Kiểm file luật như module sẽ đọc: khoá, kiểu, tên role theo enum UIRole của module trong project |
| `install-module --to <Assets/…/UIMotion> [--from <folder module>] [--data-to <Assets/…>]` | Chép / thay module; asset của project còn nằm trong module thì dời ra trước (giữ `.meta`) |
| `install-skill [--to <folder>]` | Cài skill này vào `~/.claude/skills/ui-motion`, ghi `install.json` (nguồn module) |
| `selftest [--keep]` | Tự kiểm script trên project giả |

Khảo sát đọc regex trên file text (`.cs`, `.prefab`, `.unity`, `.meta`), không biên dịch: mọi kết quả là **ứng viên kèm bằng
chứng**, không phải sự thật. Cách đọc và bẫy: `reference/survey.md`.
