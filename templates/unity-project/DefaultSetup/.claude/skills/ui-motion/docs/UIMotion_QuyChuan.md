# Quy chuẩn UI Motion

Phiên bản 0.9 · 2026-12-31 · Khớp module `UIMotionDefaults.Version` = 0.9.4.
Áp dụng cho UI uGUI trong Unity (prefab, scene), ghép tay hay sinh bằng tool; mọi cơ chế chạy phía Unity. Dùng được cho mọi
project: quy chuẩn và module chỉ chứa luật chung, điều riêng của từng project nằm trong file riêng của project đó (mục 2.4).

Người đọc: người ghép UI, tech art giữ 3 asset kiểm soát, dev. Mục nào có chữ **[DEV]** là việc của dev, còn lại thao tác
trong Unity. Bắt đầu nhanh: `README.md`. Claude làm việc này qua skill `ui-motion` (folder `Skill~/ui-motion` của module).

**Đổi so với 0.8** (màn diễn và VFX UI): màn người chơi ngồi xem (rương, gacha, lên cấp, mở khoá, ghép, kết quả, quà ngày, vòng
quay, chào gói, mua gói, nhận thưởng) có kịch bản sẵn, dựng khung bằng menu, tool tự bỏ qua, gate **M-14** soát ráp thiếu (mục 12); hiệu ứng hạt và ánh
sáng cho UI hằng ngày, bật có chủ đích (mục 13).

**Đổi so với 0.7** (rút từ một game đã dựng xong UI meta trên module): list cuộn tái dùng ô tự bỏ qua cả nhánh (mục 3.4);
List chọn được thứ tự hiện — thứ tự con / lan từ tâm / thứ tự đọc (mục 4); CTA "thở" do module chạy, nhấn vẫn co (mục 4);
Profile có **Ghi đè của project** không bị preset xoá, khai được trong file luật (`profile.params`, mục 2.1, 2.4); ScreenFx theo
thời gian game cho HUD trận (mục 4); code game trong asmdef gọi module qua hook, sau merge gắn lại + chạy gate (mục 6, luật
25–26).

**Đổi so với 0.6** (viền ô vuông): component tuỳ chọn **Pixel Edge** — khung hiện ra thì lõi fade như thường, dải viền vỡ ô
vuông rồi lấp dần, cho game art khối / pixel (mục 4, đoạn "Viền ô vuông"; mục 9).

**Đổi so với 0.5** (theme): preset Profile theo tông cảm xúc **Casual / Funny / Serious**; Profile mang được kiểu hiện / ẩn
theo role, thứ tự ưu tiên component → theme → RoleMap; tham số **Squash** (squash & stretch, mặc định 0) (mục 2.1, 2.2).

**Đổi so với 0.4** (chung sống với code game, rút từ QA một game thật đã áp module): component chỉ trả về thứ chính nó đã
đổi, không nhận giá trị giữa chừng làm gốc, nhường kênh mà code game đang tween (mục 6, luật 5 và 20–24). Lớp phủ màn không
nhấn co; nút đang co vẫn giữ vùng chạm cũ. Luật gắn lúc chạy không dựa vào trạng thái nhất thời; class của game "sở hữu node
tham chiếu" (mục 2.4, 3.4). Gắn khi save prefab và Timer chuyển sang **tắt** mặc định (mục 2.3).

Lịch sử các bản trước: `CHANGELOG.md`.

---

## 0. Năm nguyên tắc gốc

1. **Motion đi theo ROLE, không đi theo screen.** Một object là Button thì có motion của Button, ở screen nào cũng
   vậy. Ngoại lệ duy nhất: màn người chơi ngồi xem (mở rương, gacha, lên cấp…) đi theo kịch bản, mục 12.
2. **Có UI là có motion.** Tool gắn component, không phải người. Ba điểm gắn: Quét và gắn, lúc save prefab, lúc chạy game.
3. **Một chỗ kiểm soát.** Ba asset Profile, RoleMap, Settings. Không mở từng screen để chỉnh cảm giác.
4. **Không phá cái đang chạy.** Component tự có motion (screen controller, nút, list animator của project khai trong file luật
   riêng; Animator, DOTweenAnimation…) không bị gắn chồng. Tool chỉ thêm cái còn thiếu, không ghi đè chỉnh tay. Lúc chạy cũng
   vậy: component của module chỉ trả về thứ chính nó đổi, và nhường kênh (scale, màu, alpha) mà code game đang tween.
5. **Thiếu thì không qua gate.** Vi phạm phải sửa hoặc ghi nợ kèm lý do.

---

## 1. Thuật ngữ

| Từ | Nghĩa |
|---|---|
| Template | Một hàm motion dùng chung trong `UIMotion` (PopIn, PopSoftIn, SlideIn, RiseIn, Punch, CountUp…). |
| Component element | Component gắn lên object theo role (Panel, Backdrop, Button, Counter, List, Toggle, Tabs, Card, Slider… — bảng mục 3.1). Đọc RoleMap + Profile, có dropdown ghi đè. |
| Role | Vai trò của object: Screen, Popup, Button, List… (enum `UIRole`). Quyết định motion nào chạy. |
| Resolver | Bộ suy role: gắn tay → component → keyword tên → cấu trúc. Dùng chung cho tool, hook save, AutoBind, gate. |
| RoleMap | Asset: role nào chạy motion gì, sfx gì, có loop không; component nào báo role gì; keyword nào ra role gì; tên prefab nào là item / khuôn. |
| Profile | Asset 5 trục cảm giác sinh ra mọi thời lượng, ease, biên độ. Profile mặc định: **Team**. |
| Settings | Asset bật tắt cơ chế, phạm vi tự gắn, folder quét, gate, reduce motion, âm thanh. |
| AutoBind | Lưới an toàn lúc chạy: tự gắn motion cho object chưa có (không lưu prefab). |
| Gate | Rule M-1 … M-14 kiểm thiếu motion, pivot lệch, màn diễn ráp thiếu. Chạy ở cửa sổ Kiểm tra, lúc build, CLI. |
| Prefab hỏng | Prefab có script mất, script không còn class, prefab lồng / gốc variant mất. Unity không cho lưu nên tool không gắn được. |
| Nợ | Vi phạm được chấp nhận có lý do, gate bỏ qua. |
| File luật riêng | `ProjectSettings/UIMotionProject.json`: điều chỉ đúng cho một project (class tự có motion, keyword, folder quét, sink sfx). Mục 2.4. |
| Ghi chú của project | `ProjectSettings/UIMotionProject.md`: audio manager, chỗ đóng screen, bẫy môi trường, quyết định của project. |
| Màn diễn | Màn chạy theo kịch bản, một component (`UIMotionCeremony`) điều khiển mọi khối. Mục 12. |
| Feedback hub | `UIMotionFeedback`: kênh sự kiện motion (show, press, click…) để sfx / haptic bám vào. |

---

## 2. Ba asset kiểm soát

Tạo bằng **Tools/UI Motion/Tạo asset mẫu (Profile, RoleMap, Settings)**. Mỗi project một bộ, nằm trong một folder
`…/Resources/UIMotion/` của project, **ngoài folder module** (chỗ asset đang có; chưa có thì `dataFolder` của file luật riêng;
không ghi thì `Assets/Resources/UIMotion`). Folder module chỉ có code, tài liệu, skill: chép bản module mới đè nguyên folder
không mất tuning. Project cài bản 0.3 trở về trước (asset trong module): **Tools/UI Motion/Dời asset của project ra khỏi folder
module** (giữ GUID). Thiếu asset thì module dùng bản mặc định trong code.

### 2.1 Profile — cảm giác cả game

| Trục | 0 | 1 | Kéo theo |
|---|---|---|---|
| Tempo | chậm | nhanh | mọi thời lượng, stagger, chu kỳ pulse và float, tốc độ gõ chữ, nhịp thanh HP |
| Bounce | mềm | nảy | họ ease (Sine, Cubic, Back / Expo / Bounce), overshoot, scale bắt đầu của pop |
| Impact | nhẹ | mạnh | punch, shake, press, nudge, khoảng trượt / rơi / nổi, emphasize, bump thanh HP, haptic, sfx |
| Liveliness | tĩnh | sống | biên độ pulse, float, sóng chữ lúc nghỉ |
| Softness | sắc | mềm | fade nhiều hay ít, đóng nhanh hơn mở bao nhiêu, dim khi emphasize, ease morph |

Preset là điểm xuất phát. **Áp preset thay cả 5 trục, danh sách ghi đè lẫn kiểu theo role.** Có hai nhóm: preset theo
**thể loại game** (Action, Midcore, Puzzle, Cozy, Team) và **theme** theo tông cảm xúc (Casual, Funny, Serious, từ 0.6).

| Preset | Tempo | Bounce | Impact | Liveliness | Softness | Ghi đè |
|---|---|---|---|---|---|---|
| Action | 0.90 | 0.85 | 0.90 | 0.50 | 0.10 | không |
| Midcore | 0.55 | 0.60 | 0.55 | 0.50 | 0.40 | không |
| Puzzle | 0.60 | 0.50 | 0.35 | 0.40 | 0.50 | không |
| Cozy | 0.20 | 0.10 | 0.10 | 0.80 | 0.90 | không |
| **Team** | 0.60 | 0.78 | 0.55 | 0.50 | 0.40 | 6 số + 2 ease, bảng dưới |
| **Casual** | 0.60 | 0.65 | 0.45 | 0.55 | 0.45 | Overshoot 1.4, PressScale 0.93 |
| **Funny** | 0.70 | 0.95 | 0.80 | 0.90 | 0.20 | PopDuration 0.42, Squash 0.35; ease Show OutElastic, Drop OutBounce; kiểu: Popup pop nảy, Toast rơi xuống |
| **Serious** | 0.55 | 0.10 | 0.20 | 0.10 | 0.70 | Overshoot 1.0, PunchScale 0.03; ease Show / ShowSoft OutQuart |

**Theme** chọn theo tông của game, không theo thể loại:

| Theme | Cảm giác | Hợp với |
|---|---|---|
| Casual | nảy vừa (popup 0.72 → 1 vượt nhẹ), nút lún nhẹ, list nổi lần lượt; dễ chịu, không lố | casual, puzzle, idle |
| Funny | pop từ ~0.6 đàn hồi rõ, squash & stretch, punch to, popup pop nảy, toast rơi nảy, trang trí lắc nhiều | game hài, trẻ em, party |
| Serious | không vượt đích, popup phóng nhẹ 0.92 → 1 + fade, nút lún 0.96, số đếm gần như không nảy | chiến thuật, mô phỏng, giá trị cao |

Theme Funny đổi cả **kiểu** motion: Profile có tab **Kiểu theo role** (role → kiểu hiện / ẩn). Thứ tự ưu tiên khi chọn kiểu:
dropdown trên chính component → kiểu theo role của Profile đang dùng → dòng RoleMap. "Theo RoleMap" = giữ RoleMap. Nhờ vậy
một file Profile mang trọn một theme, đổi `UIMotion.Profile` lúc chạy là đổi cả số lẫn kiểu. Project chỉ dùng một theme mà
muốn kiểu đó là luật lâu dài thì có thể sửa thẳng RoleMap; hai cách cho cùng kết quả.

**Squash** (tham số, 0 → 1, không trục nào kéo, mặc định 0): pop bắt đầu dáng cao hơn rộng (`SquashPopRatio`), nhấn bẹt ra
ngang (`SquashPressRatio`), punch giãn dọc. Luôn kết thúc ở scale nghỉ đều; zoom (từ to về) và reduce motion không squash.
Squash 0 cho đúng scale đều như các bản trước.

**Nhấn nút** (từ 0.8.1, ba tham số riêng của nút, không đụng popup / pop-in): `PressScaleY` (scale trục dọc lúc nhấn giữ,
`PressScale` là trục ngang; dọc co nhiều hơn ngang = nút bẹp xuống như bị đè), `PressReleaseDuration` (thời lượng nhả),
`PressOvershoot` (độ nảy lúc nhả khi ease Show là OutBack). Không ghi đè thì đi theo tham số gốc sau ghi đè: PressScaleY =
PressScale, nhả = PressDuration × `PressReleaseRatio` (2), PressOvershoot = Overshoot, nên nút y như các bản trước. Squash
cộng thêm lên cả hai trục. Vùng chạm nới theo trục co nhiều hơn (`UIMotion.PressMinScale`).

**Profile Team** là cảm giác chuẩn, mặc định của module (calibrate trên UI mobile thật đang chạy):

| Cảm giác | Team cho ra |
|---|---|
| Screen / popup mở ("jump in" mềm) | PopSoft: scale 0.80 → 1 + fade, OutExpo, 0.29 s |
| Screen / popup đóng | ngược lại, InQuad, 0.2 s (HideSpeedRatio 0.667, ghi đè) |
| Nền dim | Backdrop fade 0.29 s tới alpha đặt trên Image |
| Pop in | scale 0 → 1 (PopFromScale 0, ghi đè), OutBack overshoot 1.70 |
| Slide | 240 px, 0.29 s (ghi đè), Move = OutCubic (ghi đè) |
| Stagger list | 0.06 s |
| Rơi nảy | 318 px, OutBounce, 0.56 s |
| Nổi lên + fade + pop | 74 px, scale 0.90, 0.29 s |
| Nhấn nút | PressScale 0.9, nhấn 0.1 s, nhả 0.2 s (ghi đè) |

Nhấn 0.1 s là quyết định có chủ ý: chạm nhanh trên mobile vẫn thấy nút lún đủ. Khoảng cách px tính theo canvas tham chiếu
**1080 × 1920**. Test `UIMotionProfileTeamTests` giữ các số này.

**Project cũ có cảm giác riêng** (screen cũ tự jump in bằng số khác): chỉnh Profile của project (5 trục + ghi đè) cho screen
mới giống screen cũ; không sửa preset trong code. Skill `ui-motion` liệt kê số tween đang dùng trong code của project để làm
việc này; số đã chọn ghi vào ghi chú của project.

**Ghi đè của project** (tab Ghi đè của Profile, list thứ ba): số dev đã duyệt trên UI thật (vd thời lượng coin bay) đặt ở đây,
không ở list ghi đè của preset. Áp preset thay 5 trục + ghi đè của preset nhưng **không** đụng list này, và list này thắng ghi
đè của preset. Áp preset mà list ghi đè của preset có dòng không thuộc preset nào (dev thêm tay / sửa số) thì dòng đó tự chuyển
sang ghi đè của project, Console ghi lại. Khai thêm trong file luật riêng (`profile.params`, mục 2.4) để tạo lại asset vẫn giữ số.

### 2.2 RoleMap — role nào chạy gì

Inspector 3 tab.

**Tab Role** — mỗi role một dòng:

| Cột | Ghi chú |
|---|---|
| Hiện | kiểu hiện (bảng mục 4); Profile đang dùng có kiểu theo role cho role này thì Profile thắng (mục 2.1) |
| Ẩn | Ngược của Hiện = đi ngược đường lúc hiện, nhanh hơn theo HideSpeedRatio |
| Feedback | Press, Punch, Shake, Nudge, Emphasize, Count, Không |
| Cho loop | chỉ role được phép loop |
| Thời lượng / Ease | 0 / Unset = theo Profile |
| Sfx theo sự kiện | mỗi sự kiện một dòng: kéo AudioClip (player kèm sẵn), Key (audio manager riêng), âm lượng |
| Ghi chú | |

**Tab Component** — component nào (hoặc lớp con) báo role gì; tick **Đã có motion** nghĩa là component đó tự lo motion, tool
không gắn chồng. Thứ tự = ưu tiên. Tên class không có trong project thì dòng đó vô hại. Bảng mặc định chỉ có component của
module, DOTween, Unity, TMP (trên xuống); class riêng của project (screen controller, nút, list animator, chấm đỏ…) vào từ
file luật riêng và đứng trên cùng (mục 2.4):

| Component | Role | Đã có motion |
|---|---|---|
| UIMotionBar | Bar | có |
| UIDamageTextSpawner | DamageText | có |
| UIMotionPlayer | (giữ role) | có |
| DG.Tweening.DOTweenAnimation | (giữ role) | có |
| UnityEngine.Animator | (giữ role) | có |
| UnityEngine.Animation | (giữ role) | có |
| Dropdown, TMP_Dropdown | Dropdown | không |
| InputField, TMP_InputField | InputField | không |
| Toggle | Toggle | không |
| ToggleGroup | Tab (thanh tab) | không |
| Slider | Slider | không |
| Scrollbar | Scrollbar | không |
| Button (gồm lớp con) | Button | không |
| ScrollRect | List (item trong Content) | không |
| Text, TMP_Text | Label (keyword đổi được) | không |

**Tab Keyword** — mục 3.3. Có ô **Gõ thử tên object** hiện cách tách từ và role ra được. Cuối tab: **Từ nhận prefab item**
(mặc định item, cell, slot, row, entry, element, card) và **Từ nhận prefab khuôn** (template, layout, tpl) — luật 3.4.

**Cập nhật theo bản module mới.** RoleMap nhớ bản module đã gộp bảng mặc định. Chép module mới vào project mà asset còn
cũ thì Inspector hiện nút **Cập nhật theo bản module mới** (cũng có ở menu Tools/UI Motion, Console nhắc một lần mỗi phiên).
Nút này thêm role, sự kiện sfx, luật component, keyword còn thiếu theo đúng thứ tự ưu tiên. Keyword bản mới đổi role hoặc
bỏ thì chỉ sửa khi dòng đó vẫn y như mặc định cũ. Không bỏ dòng Component nào: dòng bản cũ có mà bản mới không còn trong mặc
định (0.4 bỏ class của project khỏi mặc định) vẫn giữ, coi như luật riêng. Clip, kiểu hiện / ẩn, feedback, keyword riêng của
project giữ nguyên, có Undo. Console liệt kê từng thay đổi.

### 2.3 Settings — bật tắt cơ chế

| Mục | Mặc định | Ghi chú |
|---|---|---|
| Gắn khi save prefab | **tắt** | chỉ khi save trong Prefab Mode. Bật là ai save prefab (UI artist) cũng nướng component vào prefab mà không biết; muốn lưu thì chạy Quét và gắn có chủ đích |
| AutoBind lúc chạy | bật | lưới an toàn, không lưu prefab |
| Folder quét | `Assets` | nên thu về folder UI của project (file luật riêng, `settings.scanFolders`) |
| Bỏ qua path chứa | /3rdParty/, /ThirdParty/, /Plugins/, /Samples/, /Sample/, /Demo/, /Demos/, /Examples/, /Models/ | UI pack bên thứ ba, sample, model 3D; folder pack riêng của project thêm trong file luật riêng |
| Phạm vi: Button | bật | họ nút, chỉ object tự bấm được: Button, Toggle, Card, thanh tab, Dropdown |
| Phạm vi: Counter | bật | label số ngoài list |
| Phạm vi: Screen / Popup | bật | gốc screen / popup / sheet / toast / tooltip chưa có jump in/out, + nền dim |
| Phạm vi: List | bật | list chưa có motion |
| Phạm vi: Panel con | **tắt** | bật là đổi cảm giác mở của screen cũ |
| Phạm vi: Slider, Badge, Icon, Ô nhập, Loading | bật | ngoài list / prefab item |
| Phạm vi: Timer | **tắt** | đỏ + nảy + sfx mỗi giây lúc sắp hết là quyết định thiết kế của từng đồng hồ, tên node không nói được: gắn tay |
| Phạm vi: Scrollbar, Tiêu đề, Trang trí | **tắt** | bật là screen cũ đổi cảm giác (thanh cuộn mờ đi, chữ chạy, trang trí chuyển động) |
| Gate | Cảnh báo | Tắt / Cảnh báo / Chặn build |
| Reduce motion | tắt | game đặt lúc chạy qua `UIMotionSettings.ReduceMotionOverride` **[DEV]** |
| Hệ số tốc độ | 1 | thử nhanh / chậm cả game |
| Cảnh báo SetActive thẳng | bật | Editor và bản development |
| Phát sfx, mixer group, âm lượng | bật, trống, 1 | player kèm sẵn |
| Sink sfx | player kèm sẵn | dropdown liệt kê class implement `IUIMotionSfxSink` **[DEV]** |

Phạm vi tự gắn đồng thời là chính sách của gate: thứ gì không nằm trong phạm vi thì không bị coi là thiếu.

### 2.4 Luật riêng của project — `ProjectSettings/UIMotionProject.json`

Module chỉ giữ luật chung. Điều chỉ đúng cho một project nằm trong file JSON của project đó (vào VCS, không vào build), áp
vào RoleMap / Settings bằng **Tools/UI Motion/Áp luật riêng của project** (nút cùng tên trên Inspector RoleMap; batch
`UIMotionBatch.ApplyProjectRulesBatch` **[DEV]**). Chưa có file: **Tools/UI Motion/Tạo file luật riêng mẫu**, hoặc để skill
`ui-motion` khảo sát project rồi sinh (kèm `ProjectSettings/UIMotionProject.md` ghi chú của project).

| Khoá | Nghĩa |
|---|---|
| `componentRules` | `type` (tên class, khớp cả lớp con), `role` (tên trong `UIRole`; `Unknown` = giữ role), `ownMotion` (class tự lo motion → không gắn chồng), `ownReferenced` (object class này tham chiếu qua field serialize — chữ số, icon, chấm đỏ, đồng hồ, thường là con — cũng do nó điều khiển → không gắn lên), `skipChildren` (không gắn gì vào nhánh dưới object có class này — list cuộn tái dùng ô của project), `note`. Đứng trên bảng mặc định, theo thứ tự trong file |
| `componentRulesRemove` | bỏ dòng Component theo tên |
| `keywords.add` / `.remove` | `word`, `role`, `before` (tên role hoặc keyword; không có = cuối bảng); bỏ keyword |
| `prefabWords.item` / `.template` | thay danh sách từ nhận prefab item / khuôn (luật 3.4) |
| `settings.scanFolders` / `.excludePathContains` / `.sfxSinkType` | thay folder quét, chuỗi loại trừ; chọn sink sfx |
| `dataFolder` | folder asset của project khi chưa có asset nào |
| `profile.params` | `{ "TênThamSố": số }` theo tên trong `UIMotionParam` → ghi đè của project trên Profile đang dùng (mục 2.1); tham số không có trong file giữ nguyên |

Khoá thiếu = giữ nguyên asset. Áp lại không đổi gì thêm. RoleMap nhớ dấu file đã áp: file đổi mà chưa áp thì Inspector và
Console nhắc. **Khôi phục bảng mặc định** xoá luật của project: áp lại file. Chỉ ghi `ownMotion` cho class đã kiểm (tween
chạy trên chính object đó lúc hiện / ẩn / bấm): ghi sai là object đó mất motion của module mà gate vẫn pass.

---

## 3. Role

### 3.1 Danh sách role (`UIRole`, số cố định, chỉ thêm ở cuối)

| Số | Role | Là gì | Component motion (tool gắn) |
|---|---|---|---|
| 0 | Unknown | chưa rõ | — |
| 1 | None | cố ý không motion, phải có lý do | — |
| 2 | Screen | màn hình toàn phần | UIMotionPanel |
| 3 | Popup | hộp thoại nổi | UIMotionPanel (+ UIMotionBackdrop) |
| 4 | Backdrop | nền dim sau popup | UIMotionBackdrop |
| 5 | Panel | khối con hiện ẩn riêng | UIMotionPanel (khi bật phạm vi) |
| 6 | Button | nút bấm | UIMotionButton |
| 7 | List | chứa nhiều item giống nhau | UIMotionLayoutTransition |
| 8 | ListItem | item trong list | (List lo) |
| 9 | Counter | số đổi giá trị | UIMotionCounter; coin bay về: UIMotionFlyTo (gắn tay) |
| 10 | Bar | thanh HP / XP / tiến độ | UIMotionBar (gắn tay) |
| 11 | Label | chữ tĩnh | — (đi cùng cha) |
| 12 | Toggle | công tắc | UIMotionToggle |
| 13 | Slider | thanh kéo | UIMotionSlider |
| 14 | Tab | thanh tab | UIMotionTabs (trên thanh), từng tab: UIMotionToggle / UIMotionButton |
| 15 | Dropdown | menu thả | UIMotionDropdown |
| 16 | Scrollbar | thanh cuộn | UIMotionScrollbar (khi bật phạm vi) |
| 17 | Sheet | bottom sheet / drawer | UIMotionSheet |
| 18 | Toast | thông báo tự tắt | UIMotionToast |
| 19 | Tooltip | chú thích nổi | UIMotionTooltip |
| 20 | Card | thẻ chọn được | UIMotionCard |
| 21 | Title | tiêu đề | UIMotionTitle (khi bật phạm vi) |
| 22 | Icon | ảnh đổi / lật | UIMotionIcon |
| 23 | Badge | chấm đỏ | UIMotionBadge |
| 24 | Timer | đếm ngược | UIMotionTimer |
| 25 | Spinner | loading | UIMotionSpinner |
| 26 | DamageText | số bay | UIDamageTextSpawner (gắn tay) |
| 27 | Decoration | trang trí được loop | UIMotionDecoration (khi bật phạm vi) |
| 28 | ScreenFx | shake / flash toàn màn | UIMotionScreenFx (gắn tay, gọi từ code / OnClick) |
| 29 | InputField | ô nhập | UIMotionInputField |

Chuỗi nhiều element (mở rương, lên cấp, mua thành công, báo lỗi) không phải role. Cả một màn: **màn diễn**
(mục 12). Khối nhỏ trong screen đang mở: `UIMotionRecipes`, gọi từ code **[DEV]**.
Scene **Role Sandbox**, trang Bảng role, có một ô demo cho từng dòng bảng trên.

### 3.2 Thứ tự suy role

1. `UIMotionRole` gắn tay (khác Chưa rõ). Thắng tất cả. Tick **Bỏ qua cả con cháu** thì tool không đụng nhánh đó.
2. Bảng Component của RoleMap, theo thứ tự bảng.
3. Keyword trong tên. Chữ (Text / TMP) chỉ được đổi từ Label sang Counter / Title / Timer / Badge / DamageText. Nút (Button)
   chỉ được đổi sang Card / Tab.
4. Cấu trúc:
   - gốc prefab UI, hoặc con trực tiếp của canvas gốc, kéo giãn kín, bên trong có nút hoặc chữ → **Screen**; nếu con đầu là
     nền dim và có khung → **Popup**;
   - con đầu kéo giãn kín, Image tối hơi trong suốt, còn anh em phía sau → **Backdrop**;
   - LayoutGroup có item có nội dung, ít nhất 2 item cùng tên (bỏ số đuôi) hoặc 3 item cùng bộ component → **List**.
5. Bấm được (EventTrigger, handler tự viết) mà vẫn chưa ra role → **chưa rõ**: gate M-10, người ghép chọn role. Đây là việc tay duy nhất.

Keyword so nguyên từ, không phân biệt hoa thường; tên tách theo khoảng trắng, `_`, `-`, `.`, CamelCase và ranh giới chữ / số:
`BtnBuy`, `btn_buy`, `Btn-Buy`, `BTN_BUY` đều ra `btn`, `buy`. Hai từ liền nhau ghép lại cũng khớp (`TopBar` khớp `topbar`).

### 3.3 Keyword mặc định

Seed từ tên object thật của các project UI cũ (`button_close_sheet`, `BtnNext`, `text_value`, `scroll_view`,
`TxtValueTimeToUnlock`…). Thứ tự = ưu tiên; sửa trong RoleMap (thói quen đặt tên riêng của một project: file luật riêng,
mục 2.4), không sửa code.

| Thứ tự | Role | Keyword |
|---|---|---|
| 1 | Button | btn, button, nut |
| 2 | Panel | topbar, bottombar, sidebar, header, footer, panel |
| 3 | Popup | popup, dialog, modal, hopthoai |
| 4 | Backdrop | backdrop, dim, overlay, blocker |
| 5 | Decoration | fullscreen |
| 6 | Screen | screen |
| 7 | Sheet | sheet, drawer |
| 8 | Toast | toast, snackbar |
| 9 | Tooltip | tooltip, tip, hint |
| 10 | Tab | tab |
| 11 | List | list, scroll, grid |
| 12 | ListItem | item, cell, slot |
| 13 | Card | card |
| 14 | Badge | badge, reddot, noti, notification, notify |
| 15 | Timer | timer, countdown, clock, time |
| 16 | Counter | coin, gem, gold, diamond, cash, money, score, count, amount, value, num, profit |
| 17 | Bar | progress, hp, mp, xp, exp, energy, stamina, health, bar |
| 18 | Title | title, heading, head |
| 19 | Spinner | loading, loader, spinner |
| 20 | Icon | icon, ico, avatar |
| 21 | Decoration | deco, glow, sparkle, shine, fx, vfx |

Cố ý **không** có: `view`, `page`, `row` (project đặt cho item, cho chữ, cho khối tuỳ thói quen), `bg`, `content`, `fade`
(quá chung), `price` (giá đặt một lần lúc mở screen, không phải số đổi giá trị), `dot` (`star_1/dot`, `spacing_dot` hay là
chấm trang trí). Lý do thứ tự:

- Nút đứng đầu vì `button_close_sheet` là nút chứ không phải sheet.
- `fullscreen` đứng trước `screen` vì `_bg_Pattern_FullScreen_Dark` và `glow_fullScreen` là nền / trang trí.
- Badge đứng trước Timer / Counter vì `notification_count` là chấm đỏ có số.
- Timer đứng trước Counter vì `TxtValueTimeToUnlock` là đồng hồ.
- Spinner đứng trước Icon vì `loading_icon` là ảnh xoay loading.

### 3.4 Luật gắn (rút từ pilot trên project cũ)

Role đúng chưa đủ: binder còn xét chỗ đứng của object. Các luật dưới đây có test giữ.

| Luật | Vì sao |
|---|---|
| Họ nút (Button, Toggle, Card, Tab, Dropdown) chỉ gắn lên object **tự bấm được** (có Selectable hoặc handler pointer) | Gắn lên phần hình con (`btn_rim`, `btn_shadow`) giành mất pointer: OnClick của nút cha không chạy |
| Prefab Variant được quét; gốc variant nhận component dạng override, phần thừa kế gắn ở prefab gốc | Không tạo override chồng chéo |
| Prefab **dùng chung** (lồng trong prefab khác, làm gốc variant, tên có từ nhận prefab khuôn: template / layout / tpl): không gắn hiện / ẩn cấp screen | Screen dùng nó tự lo hiện / ẩn; gắn thêm là chạy hai lần |
| Prefab **item** (tên có từ nhận prefab item của RoleMap: item, cell, slot, row, entry, element, card): coi như trong list, không gắn Counter / Icon / Badge / Slider | List pool (scroll tái dùng dòng) dùng item cho dòng khác |
| Screen / Popup / Sheet / Toast / Tooltip không phải gốc: chỉ gắn khi là lớp phủ thật (tắt sẵn trong prefab hoặc có nền dim riêng) | Khối con luôn hiện không phải popup |
| Backdrop chỉ gắn khi cha là screen / lớp phủ | Nền tối trang trí giữa screen không phải nền dim |
| List chỉ gắn khi có ScrollRect / LayoutGroup và không nằm trong item | Tránh list lồng trong item |
| **List cuộn tái dùng ô** (EnhancedScroller, LoopScrollRect, LoopListView2, LoopGridView, RecyclableScrollRect…; class riêng của project khai luật Component bật `skipChildren`): role None, không gắn List, bỏ qua cả nhánh dưới — class plugin quen thuộc nhận bằng code, không cần dòng RoleMap | Ô được dời sang dòng khác mỗi lần nạp / cuộn: List trên Content thấy con đổi chỗ nên trượt ô cũ sang chỗ mới (~0.5 s diễn lỗi mỗi lần mở bảng); motion gắn vào ô thì chạy lại trên dòng khác |
| **Màn diễn** (`UIMotionCeremony`) và khối của nó (thẻ, dòng chỉ số, ô ngày, lớp hiệu ứng): role None, bỏ qua cả nhánh, kể cả khi gốc có role gắn tay; chỉ nút thật bên trong được gắn nhấn. Nhận bằng code, không cần dòng RoleMap | Kịch bản đặt vị trí, scale, alpha của khối mỗi khung: motion gắn thêm sẽ giành nhau |
| Counter chờ 0,25 s sau khi bật; không gắn trong badge | Screen nạp số lúc mở không bị đếm từ 0; số trên chấm đỏ do Badge lo |
| Icon chỉ gắn khi sprite trống trong prefab hoặc tên có avatar; **lúc chạy** (AutoBind) chỉ theo tên | Icon tĩnh vẽ sẵn không bao giờ đổi ảnh; lúc chạy sprite trống hay không tuỳ code đã điền chưa, mỗi lần chơi gắn một khác |
| Popup / tooltip nhúng **lúc chạy** chỉ nhận theo nền dim riêng, không theo "đang tắt" | Đang tắt hay bật tuỳ lúc AutoBind quét |
| Họ nút không gắn lên **lớp hứng chạm phủ màn**: nền dim, rect phủ ≥ 90 % canvas (bấm-ra-ngoài-để-đóng, "chạm để tiếp tục"). Button kiểm lại lúc nhấn | Co lớp phủ màn là lộ mép màn |
| Object được class khai `ownReferenced` tham chiếu qua field: không gắn gì, ghi chú "Đã có motion" | Game điều khiển node con qua `[SerializeField]` (số tiền tự tween, chấm đỏ tự nhún); luật component chỉ phủ chính object mang class |
| List trong layout lồng (cha có LayoutGroup / ContentSizeFitter, item tự có LayoutGroup): item hiện / ẩn bằng scale + alpha, không trượt về chỗ | Layout lồng xếp qua nhiều lượt; ghi vị trí đọc lúc đầu là đè vị trí cũ lên LayoutGroup (thẻ chồng nhau) |
| Spinner chỉ gắn lên ảnh lá (không có con nào có hình) | Xoay cả khối loading là xoay luôn chữ |
| Keyword tab chỉ ra thanh tab khi bên trong có Toggle / con tên tab | `AchievementTab` lẻ chứa nút là một nút |
| Prefab hỏng: báo "Prefab hỏng", bỏ qua; gate đánh dấu không sửa bằng nút | Unity không cho lưu prefab có script / prefab lồng mất |

### 3.5 Quy chuẩn Pivot khi co / nảy / xoay (`UIMotionPivot`)

Các hiệu ứng nhấn (`Press`), nảy (`Punch`, `Pop`, `Rise`), squash & stretch và xoay loading chạy `DOScale` / `DORotate` trực tiếp quanh `RectTransform.pivot`. Nếu dựng layout bằng pivot góc `(0, 1)`, `(0, 0)` để tính toạ độ cho tiện rồi giữ nguyên, khi bấm hoặc khi list hiện lần lượt phần tử sẽ bị co giật chéo về một góc.

| Nhóm phần tử | Pivot chuẩn | Ngoại lệ hợp lệ |
|---|---|---|
| `Button`, `Toggle`, `Card`, `Dropdown`, `Badge`, `Icon` động, khung `Popup`, và từng item con trực tiếp của `List` (`UIMotionLayoutTransition`) | **Tâm `(0.5, 0.5)`** — co / nảy cân 4 phía, squash ngang-dọc không lệch khung | — |
| `Tab` lẻ hoặc nút điều hướng trong thanh tab / dock sát mép | **Tâm `(0.5, 0.5)`** hoặc **giữa cạnh đang bám khít mép thanh / khung cha** (`≤ 18 px`) | Chân-giữa `(0.5, 0)` cho tab đứng trên rail hoặc ô dock sát đáy màn hình (nhún không hở khe dưới chân); đỉnh-giữa `(0.5, 1)` cho tab treo mép trên; `(0, 0.5)` / `(1, 0.5)` cho tab bám cạnh trái / phải. **Cấm pivot góc chéo** `(0, 0)`, `(0, 1)`, `(1, 0)`, `(1, 1)` hoặc pivot cạnh nhưng nằm lơ lửng giữa hàng |
| `Spinner` (loading xoay 360°) | **Bắt buộc tâm `(0.5, 0.5)`** | Không có (lệch tâm sẽ quay đảo vòng) |
| Container `List` (`ScrollRect.content`), thanh `UIMotionTabs`, `Bar` fill, `Slider`, `Scrollbar`, chữ (`Counter`, `Timer`, `Title`), `Backdrop`, `Tooltip` | Không ép (giữ theo layout / căn lề) | `ScrollRect.content` cần pivot đỉnh `(0.5, 1)` để cuộn; `UIMotionTooltip` tự dời tạm pivot về hướng nút neo lúc mọc rồi trả lại |

- **Đổi pivot không xê dịch vị trí (`UIMotionPivot.SetKeepPlace`)**: trong Editor, khi `UIMotionBinder.Apply` gắn component mới hoặc khi bấm **Sửa** ở cửa sổ Gate (`M-13`), module tự đổi `pivot` về chuẩn và bù `anchoredPosition` (xử lý đúng cả anchor điểm, anchor kéo giãn `anchorMin != anchorMax`, scale và góc xoay) để khung hiển thị đứng yên tuyệt đối từng pixel. Lúc chạy game (`AutoBind`) không tự đổi `pivot` để tránh ảnh hưởng code game đọc `anchoredPosition`.
- **Gate `M-13` xét cái gì**: object đã gắn hoặc sắp gắn motion co / nảy / xoay, khung (Content) của popup, item con trực tiếp của list. Không xét nhánh list cuộn tái dùng ô và nhánh bật Bỏ qua con cháu (mục 3.4), item kéo giãn kín, object Role None. Object thuộc prefab lồng thì báo và sửa ở prefab gốc của nó, không ghi override ở prefab đang chứa.

---

## 4. Motion mặc định theo role

Bảng Role mặc định của RoleMap. Số liệu lấy từ Profile. "—" = đi cùng cha, không có motion hiện / ẩn riêng.

| Role | Hiện | Ẩn | Feedback | Sfx | Loop |
|---|---|---|---|---|---|
| Screen | Pop mềm | ngược | — | show, hide | không |
| Popup | Pop mềm | ngược | — | show, hide | không |
| Backdrop | Fade | ngược | — | — | không |
| Panel | Trượt từ cạnh gần nhất | ngược | — | show, hide | không |
| Button | — | — | Press | press, click | CTA chính: thở (tuỳ chọn) |
| List | Nổi lên + fade + pop, lần lượt (thứ tự con / lan từ tâm / thứ tự đọc) | ngược, nhanh hơn | — | show | không |
| ListItem | Pop (item thêm lúc chạy) | ngược | Emphasize | change | **cấm** |
| Counter | — | — | Count | increase, decrease, arrive | không |
| Bar | — | — | (UIMotionBar) | increase, decrease, low | thở khi thấp |
| Label | — | — | — | — | không |
| Toggle | — | — | Press + check pop, knob trượt, nền đổi màu | change | không |
| Tab | — | — | Press; indicator trượt, tab chọn nảy, nội dung trượt vào | change | không |
| Dropdown | — | — | Press; danh sách giãn dọc + item lần lượt | show, hide | không |
| Card | — | — | Press; nổi lên khi chọn, Flip lật | click, change | không |
| Slider | — | — | handle nhún khi kéo, thanh đuổi theo giá trị code, tick | change | không |
| Scrollbar | — | — | hiện khi cuộn, mờ khi nghỉ | — | không |
| Sheet | Trượt từ dưới | ngược | kéo xuống để đóng (tuỳ chọn) | show, hide | không |
| Toast | Trượt từ trên | ngược | tự ẩn, chờ lượt, chạm để tắt (tuỳ chọn) | show | không |
| Tooltip | Pop (mọc từ phía nút neo) | ngược | — | show | không |
| Title | — | — | chữ hiện lần lượt; sóng / nhảy nếu chọn | — | được |
| Icon | — | — | đổi sprite: Pop / Flip / Fade; Spin / Pulse / Float nếu chọn | change | được |
| Badge | Pop | ngược | Punch khi số tăng; ẩn khi về 0 (tuỳ chọn) | show, increase | không |
| Timer | — | — | ≤ 10 s: nhịp + đổi màu mỗi giây | low, complete | được |
| Spinner | Fade | ngược | xoay (reduce motion: thở alpha) | — | được |
| DamageText | — | — | (UIDamageTextSpawner) | hit, crit | không |
| Decoration | — | — | Float / Pulse / Spin / Glow / Sway | — | được |
| ScreenFx | — | — | Shake / Flash / Hit / Crit theo lệnh | shake, flash, hit, crit | không |
| InputField | — | — | chọn ô nổi nhẹ + gạch chân; ShowError rung + đỏ | focus, error | không |

"Ngược" của từng kiểu: Fade → fade ra; Pop / Pop mềm / Zoom → thu về + fade; Trượt từ X → trượt ra X; Rơi → bay lên;
Nổi lên → chìm xuống.

**List và Delay.** Delay trên component List áp cho từng item: chờ Delay rồi mới hiện lần lượt (dùng để các item vào sau khi
popup chứa nó gần mở xong). List bật lúc chưa có item mà game dựng item ngay sau đó (Instantiate trong `Start`, trong 3 frame
đầu) thì các item đó tính vào lần hiện này — có Delay và lần lượt; item tới muộn hơn mới là "item thêm vào" (dòng ListItem).

**Thứ tự hiện của List** (`Order` trên component List). **Thứ tự con** (mặc định, như trước 0.8): theo hierarchy — list dọc,
hàng ngang. **Lan từ tâm**: ô gần tâm khối trước, cách tâm bằng nhau thì cùng nhịp (lưới 3×3: giữa → 4 cạnh → 4 góc) — lưới /
hàng đặt giữa màn để nhìn tổng thể (thẻ thưởng, rương, hàng chọn). **Thứ tự đọc**: ô trên-trái trước, trong hàng trái → phải,
hàng dưới sau hàng trên một nhịp — lưới người chơi đọc từng ô (kho đồ, ô ghép, bảng nhiệm vụ). List cuộn lan từ tâm khung nhìn.
Nhịp đo theo vị trí thật sau khi layout xếp; tổng lệch vẫn theo Tổng lệch tối đa; ẩn đi ngược nhịp hiện. Code game tự lệch item
(hiệu ứng riêng, bridge) thì gọi `UIMotionLayoutTransition.StaggerSteps(container, items, order, steps)` để cùng một luật.

**CTA "thở" lúc nghỉ.** Chỉ CTA chính của màn (một nút) được thở; bật **Thở lúc nghỉ** trên `UIMotionButton` (code:
`SetBreathing(bool)`, vd chỉ thở khi đủ tiền). Module chạy nhịp thở (biên độ / chu kỳ pulse của Profile) nên nhấn vẫn co / nảy và
có tiếng; nhấn thì ngưng thở, nảy xong thở lại; nút khoá không thở. **Đừng** để code game tự tween thở trên chính nút: theo luật
"một kênh một chủ" (mục 6 luật 21) nút nhường hẳn — không co khi nhấn, không tiếng nhấn. Code game buộc phải tự thở thì thở trên
gốc nút và trỏ **Phần co lại** (`Target`) vào một lớp "mặt" con (khung + chữ): nhấn co lớp mặt, thở vẫn chạy ở gốc. Nút thở
trong item của list là vi phạm M-8.

**HUD trong trận.** Nhịp HUD trận thường do vòng trận quyết định: số bay chạy theo hitstop / slow-mo, toast / banner có thời lượng
theo lượt, loé màn là ảnh vignette. `UIMotionScreenFx` có **Theo thời gian game** (rung / loé theo `Time.timeScale`: hitstop dừng,
slow-mo chậm theo) và **Ảnh loé** (sprite cho lớp loé thay màu phẳng). Phần còn lại (số bay, toast / banner của trận, mốc bám vật
3D) để code game tự lo, khai class đó **Đã có motion** + `ownReferenced` trong file luật — không ép Toast / DamageText của module
vào nhịp trận. Nút trong HUD vẫn dùng `UIMotionButton`.

**Viền ô vuông (Pixel Edge, tuỳ chọn).** Game art khối / pixel muốn khung (popup, screen, panel) hiện ra không chỉ mờ dần: gắn
`UIMotionPixelEdge` lên khung (Content của Panel). Lõi khung fade như thường; dải viền dày **Edge** × cạnh ngắn (mặc định 15 %) vỡ
thành ô vuông cạnh **Cell** (đơn vị canvas) và lấp dần — ô sát lõi trước, mép ngoài cùng sau, lệch ngẫu nhiên; hiện xong khung
nguyên vẹn. Tiến độ theo alpha của CanvasGroup đang fade nên đi được với mọi kiểu hiện có fade, không đổi thời lượng hay ease đã
chỉnh. Chọn Cell là bội số lưới art của game (ô lệch lưới trông như lỗi), Edge vừa đủ đọc được ô (quá dày thì cả khung lỗ chỗ).
Không tự gắn: project chọn khung nào có (thường là popup), ghi ở file luật riêng. Ẩn mặc định giữ fade thường (Play On = Show);
popup thời lượng hiện rất ngắn (dưới ~0.25 s) thì ô chỉ kịp vài khung hình.

**Thanh tab dạng tấm (bottom nav kiểu game).** Tab đang chọn là một tấm lớn (nền + viền, có thể nhô lên trên mép thanh và
chạy xuống dải thanh home) thay cho gạch chân, trượt sang tab mới. Dựng như sau:

- **Một** tấm chọn cho cả thanh, tên `indicator`, là con trực tiếp của object mang `UIMotionTabs` và đứng **trước** các tab
  trong hierarchy (vẽ dưới icon / chữ của tab). Anchor x min = max (vd 0), pivot x 0.5, kéo giãn dọc theo thanh; phần nhô lên
  / chạy xuống đặt bằng offset dọc. Module chỉ đổi trục ngang (vị trí x, bề rộng), không đụng độ cao. Thanh có LayoutGroup thì
  tấm gắn `LayoutElement.ignoreLayout`. Graphic của tấm tắt `raycastTarget` (không giành cú chạm của tab).
- Hình tấm (9-slice) là **con** của indicator, thụt vào hai bên bằng offset: indicator khớp ô tab, hình hở khe giữa các tab.
- `UIMotionTabs` trên gốc thanh: **Indicator** = tấm đó (trống thì tự tìm theo tên), **Match Width** bật (khớp bề ngang ô tab;
  tắt = khối cỡ cố định, vd ô chọn vuông của thanh phân loại), **Punch Selected** bật. Thời lượng, easing lấy từ Profile
  (`SlideDuration`, ease Move): mọi thanh tab trong game cùng một cảm giác, không chỉnh riêng từng thanh.
- Tab là Button và **game quyết định** tab (tab có thể khoá, bấm phải qua kiểm tra của game): tắt **Follow Clicks**, game gọi
  `UIMotionTabs.Select(i)` sau khi đã nhận đổi tab; cú bấm bị từ chối không kéo tấm đi. Icon / chữ của tab đổi trạng thái
  ngay lúc bấm là việc của game, tấm trượt tới sau. `Select` gọi lúc thanh chưa bật (chọn tab mặc định trong `Awake` của cha)
  hay đang tắt (thanh ẩn trong trận) vẫn đúng: thanh bật lên thì tấm đặt thẳng vào tab đó, không trượt. Code game không cần
  gửi lại `Select` mỗi frame hay tự kéo tấm về.

Reduce motion: hiện / ẩn chỉ còn fade ngắn; knob, indicator, thanh, icon nhảy ngay tới trạng thái mới; loop đứng yên (spinner
thở alpha); thanh cuộn luôn hiện rõ; ScreenFx không loé (chống chói); coin không bay (xong ngay). Sự kiện sfx vẫn bắn.

---

## 5. Sfx và feedback

- Mọi component bắn sự kiện qua `UIMotionFeedback`: role, sự kiện, cường độ. Không gọi sfx UI bằng tay ở screen.
- Sự kiện: show, hide, press, release, click, change, increase, decrease, low, error, complete, hit, crit, shake, flash,
  focus (chọn ô nhập), arrive (mỗi coin bay tới đích).
- Key cho audio manager: `ui.<role>.<event>`, chữ thường (`ui.popup.show`, `ui.button.click`).
- **Player kèm sẵn**: kéo AudioClip vào RoleMap, chọn mixer group trong Settings. Không cần code. Cùng clip bắn dồn trong
  0.04 s chỉ kêu một lần.
- **Project có audio manager** **[DEV]**: class implement `IUIMotionSfxSink` (constructor rỗng), chọn trong Settings; hoặc gán
  `UIMotionFeedback.Sink` lúc boot. Haptic / analytics: nghe `UIMotionFeedback.Emitted`.
- Màn diễn bắn key riêng `ui.ceremony.<mốc>` (mục 12.3, luật 8).
- Sfx riêng cho một object: danh sách Sfx riêng trên component đó, thắng RoleMap.
- **Cẩn thận tiếng kép**: project mà code đã tự phát tiếng nút (vd component nút của project tự gọi audio manager) thì đừng
  gán clip trùng vai trò trong RoleMap, hoặc tắt tiếng cũ. Mẫu sink: `Docs/Samples/UIMotionSfxSink.cs.txt` (chép vào code
  của project, không đặt trong module).

---

## 6. Quy tắc kỹ thuật **[DEV]**

1. **Đối xứng.** Có hiện thì có ẩn. Ẩn = hiện × HideSpeedRatio.
2. **Ngắt được giữa chừng.** Hiện khi đang ẩn thì tiếp từ trạng thái hiện tại; chỉ khi đứng yên mới đặt trạng thái đầu.
3. **Feedback hoàn tất, không kill.** Punch, Shake, Nudge, Press mang id riêng.
4. **`SetUpdate(true)`** trên mọi tween.
5. **Tắt giữa motion thì trả trạng thái nghỉ — chỉ những gì chính nó đã đổi.** Motion của component đang chạy thì `Complete`
   cho về đích của nó; không chạy gì thì không đụng. Không ép scale / alpha / màu / cờ CanvasGroup chụp lúc gắn hay lúc
   OnEnable: game hay đổi chúng sau đó (cỡ theo cấp, lật, nhuộm, chạm xuyên). Ẩn bằng CanvasGroup; không SetActive(false)
   trong lúc tween.
6. **Ẩn rồi mới tắt.** Đóng screen qua `UIMotion.SetActiveAnimated(go, false)` hoặc `UIMotionPanel.Hide()`. SetActive(false)
   thẳng lên object có UIMotionPanel là vi phạm M-11, Console cảnh báo một lần kèm stack trace.
7. **Nối template bằng `OnComplete`**, không `Sequence.Append`. Dọn dẹp nội bộ đi qua `AppendCallback`.
8. **Loop tự dừng** khi object tắt; cấm loop trên ListItem (M-8).
9. **Không hardcode số cảm giác.** Tham số mới thêm cuối `UIMotionParam` + một dòng `Derive`.
10. **Enum lưu trong asset / prefab chỉ thêm ở cuối, không đổi số**: `UIRole`, `UIMotionShow`, `UIMotionHide`, `UIFeedbackKind`,
    `UIMotionEvent`, `UIMotionParam`, `UIMotionEase`, `UIMotionGenre`, `UIMotionGateMode`, `UIMotionPlayer.MotionType`,
    `UITextMotion.Mode`. Class của project nối vào module (`IUIMotionHideable`, hub feedback) giữ cùng luật cho enum của nó.
11. **Tool gắn idempotent.** Chỉ thêm khi thiếu; chạy lại không gắn trùng; chỉ sửa object thuộc chính prefab (không tạo override
    cho prefab lồng / phần của prefab gốc trong variant); component tool gắn mang dấu `AutoBound` để gỡ được.
12. **Không Instantiate / Destroy trong motion** (trừ ghost morph cũ); dùng pool.
13. **Odin không bắt buộc.** Component mới dùng Header / Tooltip của Unity; Inspector riêng của module vẽ giống nhau khi có và
    không có Odin.
14. **Tương thích ngược.** Không đổi field, enum, tên class đã có trong prefab.
15. **Test Play mode**: `yield return new EnterPlayMode()` đặt ngay trong hàm `[UnityTest]` (yield từ hàm con thì runner bỏ qua,
    Play mode không bật, test treo tới hết giờ). Phần sau `EnterPlayMode` chạy trong coroutine riêng (vào Play mode là reload
    domain; biến bị lambda bắt tạo closure từ đầu hàm sẽ mất → NullReference).
16. **Tween đi theo object.** Cửa `UIMotion.Show` / `Hide` và feedback (punch, shake, nudge, press, flash) gắn tween vào GameObject
    (`SetLink`): game Destroy object giữa chừng thì tween tự dừng, DOTween không báo lỗi. Element hoàn tất feedback / flash của
    mình trong OnDisable. Template mới chạy trên một object thì làm y vậy.
17. **Chỉ đổi phần hiển thị, không đổi logic game.** Slider không đổi `slider.value`, Tabs không tự chuyển tab (tab Button mà
    game có thể từ chối đổi: tắt Follow Clicks, indicator chỉ theo `Select()` của game), Dropdown không tự chọn, Toast không
    Destroy, Counter / Badge / Timer chỉ đọc text code đã gán. Listener gắn lúc chạy (`AddListener`), không lưu vào prefab.
18. **Không đặt tên hàm riêng trùng message của Unity** (`Start`, `Update`, `OnEnable`… có tham số): Unity báo lỗi hoặc gọi nhầm.
    Test `Components_DoNotMisuseUnityMessageNames` giữ.
19. **Test Play mode chờ frame thật.** Game giới hạn FPS (`targetFrameRate`) thì một lần `yield return null` có thể chưa qua
    frame nào: chờ `Time.frameCount` đổi (helper `Frame()`), chờ thời gian bằng đồng hồ thật.
20. **Không nhận giá trị giữa chừng làm gốc.** Chụp scale / alpha / màu nghỉ ngay trước mỗi lần đổi, khi target đứng yên; đang có
    tween trên target thì giữ gốc cũ (chưa có thì giá trị chuẩn, vd scale 1).
21. **Một kênh một chủ.** Code game đang tween kênh đó trên cùng target (`UIMotion.HasForeignTweenOn`) thì component nhường:
    không co / punch / flash / hiện-ẩn chồng, vẫn bắn sự kiện. Muốn được nhận ra là của module, tween của component tạo trên
    RectTransform / Graphic / CanvasGroup phải mang id của module: bọc `UIMotion.Own(tween)` (template của `UIMotion` tự
    mang). `UIMotion.HasFeedbackOn` cho biết feedback của module đang chạy (để OnDisable chỉ trả khi chính nó đổi).
22. **Không nuốt click của cha.** Component implement `IPointerClickHandler` mà lần đó không dùng cú chạm (tính năng chạm đang
    tắt) thì `UIMotionClickPass.ToParent` trả click cho handler cha — EventSystem chỉ gọi handler click gần nhất.
23. **Co phần nhận chạm thì giữ vùng chạm.** Nhấn co object có Graphic nhận raycast thì nới `raycastPadding` bằng phần co
    (`UIMotionHitArea`), nhả / thoát / tắt trả lại padding cũ.
24. **Code chạy mỗi nhịp không cấp phát.** AutoBind không `FindObjectsByType` mỗi nhịp (`UIMotionCanvasRoots`), không tạo
    closure mỗi lượt, không suy lại role của object đã xét (`Options.ResolveCache`). Chữ do code ghi thì component chỉ ghi
    chữ ở LateUpdate sau khi đã đọc chữ code vừa gán (Counter).
25. **Code game trong asmdef gọi module qua hook.** Module nằm trong Assembly-CSharp (không asmdef, vì DOTween Modules ở
    firstpass); assembly có asmdef không tham chiếu ngược được Assembly-CSharp. Feature trong asmdef khai một class tĩnh giữ
    delegate (`SetActiveHook`, `PunchHook`, `StaggerHook`…) có đường lùi khi chưa gán (bật / tắt thẳng, không motion); một file
    bridge ở Assembly-CSharp, NGOÀI folder module, gán delegate trong `[RuntimeInitializeOnLoadMethod(BeforeSceneLoad)]`. Gắn
    component vào prefab thì đi bằng editor tool của project (gọi binder / `AddComponent` theo tên type), không gắn tay. Mẫu:
    skill `ui-motion` → `reference/asmdef-bridge.md`.
26. **Sau merge thì gắn lại + chạy gate.** Merge nhánh khác về có thể đè prefab bằng bản chưa có component motion (popup bật / tắt
    cụt, không ai báo). Sau mỗi lần merge có đụng prefab UI: chạy lại tool gắn của project (idempotent, luật 11) rồi gate cho
    folder UI; component motion luôn gắn bằng tool / builder để gắn lại được, không gắn tay rồi quên.

---

## 7. Quy trình

### 7.1 Screen mới

1. Ghép UI như bình thường.
2. Save prefab trong Prefab Mode → component motion tự gắn theo role (Ctrl+Z được).
3. Nút đóng: Button OnClick → `UIMotionPanel.Hide`. Code đóng: `UIMotion.SetActiveAnimated` **[DEV]**.
4. Muốn khác mặc định: đổi dropdown trên component. **▶ Xem hiện / ▶ Xem ẩn** xem ngay trong Scene View.

### 7.2 Project cũ

1. **Khảo sát** (skill `ui-motion`: `uimotion.mjs survey` rồi `init`): class tự có motion, class bấm được, audio manager,
   chỗ đóng screen, thói quen đặt tên → `ProjectSettings/UIMotionProject.json` (luật đã chắc) + `.md` (ghi chú, mục cần xác
   nhận). Người giữ project xác nhận các mục chưa chắc. Không dùng skill: tự lập file luật (mục 2.4).
2. Chép **một folder module** vào project (đã có stub Odin bên trong, tự tắt khi có Odin). Đã có module bản cũ: dời asset ra
   khỏi folder module trước (mục 2), rồi thay nguyên folder; folder stub Odin riêng mà bản cũ dặn chép kèm thì xoá.
3. **Tools/UI Motion/Tạo asset mẫu** → **Áp luật riêng của project**. Đã có module bản cũ: bấm **Cập nhật theo bản module
   mới** trên RoleMap.
4. **Tools/UI Motion/Quét và gắn motion…** → Quét (không đổi gì) → đọc báo cáo, bỏ tick → Gắn. Sai nhiều ở một loại object
   thì sửa luật riêng, áp lại, quét lại. Dev có thể xuất báo cáo bằng batch `ScanReportBatch` trước **[DEV]**. Dòng "Prefab
   hỏng": sửa prefab (Remove Missing Scripts, nối lại prefab lồng) rồi quét lại.
5. Dev đổi chỗ đóng screen sang `SetActiveAnimated` **[DEV]**. Không có manager thì chạy game, đọc cảnh báo trong Console.
6. Sfx: kéo clip vào RoleMap, hoặc sink riêng trong code của project **[DEV]** (mục 5).
7. **Tools/UI Motion/Kiểm tra (gate)…**: sửa bằng Gắn, hoặc Bỏ qua kèm lý do. Sạch thì Settings > Gate = Chặn build.

### 7.3 Ba việc tay, không cần chuyên môn

| Tình huống | Làm gì |
|---|---|
| Gate báo chưa rõ role (M-10) | Gắn `UI Motion Role (gắn tay)`, chọn role |
| Object này muốn khác mặc định | Đổi dropdown trên component đã gắn |
| Cố ý không motion | `UI Motion Role` = Không motion, ghi lý do |

### 7.4 Người bảo trì

Sửa Profile, RoleMap và file luật riêng của project. Xem cửa sổ Kiểm tra. Role mới (sửa ở nguồn module, không sửa folder
module trong project game): thêm cuối `UIRole`, một dòng RoleMap, một luật binder, một rule gate, một ô trong Bảng role (mục
11). Không mở từng screen. Thử cảm giác: scene Role Sandbox (project phát triển module), trang Bảng role.

---

## 8. Gate

### 8.1 Rule

| # | Rule | Điều kiện pass | Sửa bằng một nút |
|---|---|---|---|
| M-1 | Screen / sheet / toast / tooltip có hiện / ẩn | có UIMotionPanel / UIMotionSheet / UIMotionToast / UIMotionTooltip, hoặc component tự có motion | có |
| M-2 | Popup có Panel và nền dim có Backdrop | như trên | có |
| M-3 | Button có press | có UIMotionButton, hoặc tự có motion (component nút của project khai "Đã có motion", Animator…) | có |
| M-4 | List có hiện lần lượt | có UIMotion List, hoặc list animator của project khai "Đã có motion" | có |
| M-5 | Toggle / Tab / Card / Dropdown có motion | có UIMotionToggle / UIMotionTabs (trên thanh tab) / UIMotionCard / UIMotionDropdown; tab lẻ là nút: UIMotionButton | có |
| M-6 | Label số (ngoài list) có Counter | có UIMotionCounter | có |
| M-7 | Sfx của role đã gán clip | mọi sự kiện sfx trong RoleMap có clip (khi dùng player kèm sẵn; có sink riêng thì bỏ qua) | không |
| M-8 | Không loop trong item của list | không UIMotionPlayer pulse / float, UITextMotion / Title lặp, Spinner, Decoration, Icon loop, nút bật Thở lúc nghỉ, `UIMotionFx` tự quét sáng dưới list (viền sáng thì được) | không |
| M-9 | Role None có lý do | UIMotionRole = None có ghi lý do | không |
| M-10 | Không object bấm được mà chưa rõ role | resolver ra được role | không |
| M-11 | Ẩn đã route | lúc chạy: UIMotionPanel không bị SetActive(false) thẳng (Console) | không |
| M-12 | Slider / badge / timer / icon / ô nhập / loading / scrollbar / tiêu đề / trang trí có motion | có component tương ứng (mục 3.1), chỉ trong phạm vi đang bật | có |
| M-13 | Object co / nảy / xoay có pivot cân tâm (hoặc cạnh bám) | tâm `(0.5, 0.5)`, hoặc giữa cạnh đang bám khít mép thanh / khung cha (tab, dock); `Spinner` luôn `(0.5, 0.5)` (mục 3.5) | có |
| M-14 | Màn diễn ráp đủ khối | có nền tối nhận chạm nằm dưới màn, đủ lớp hiệu ứng, đủ khối bắt buộc (mục 12.2), không component motion / Animator trên khối kịch bản điều khiển, nút không gắn thẳng lên `Actions` | không |

Chỉ object nằm trong **phạm vi tự gắn** (mục 2.3) mới bị coi là thiếu. Vi phạm nằm trong **prefab hỏng** ghi thêm "prefab hỏng
(…): sửa prefab trước" và không sửa bằng nút Gắn được. Sửa prefab, hoặc ghi nợ kèm lý do.

### 8.2 Chạy ở đâu

| Nơi | Hành vi |
|---|---|
| **Tools/UI Motion/Kiểm tra (gate)…** | bảng vi phạm theo rule; Chọn → tới prefab; Gắn → sửa; Bỏ qua… → ghi nợ; tab Nợ đã ghi |
| Build | Tắt / Cảnh báo (build vẫn chạy) / Chặn build (còn vi phạm là fail) |
| CLI **[DEV]** | `-executeMethod Assets._Project.Core.Modules.UIMotion.Editor.UIMotionLint.RunCli`; mã 1 khi còn vi phạm và gate = Chặn build, hoặc có `-uimotionStrict` |

### 8.3 Nợ

`ProjectSettings/UIMotionDebt.json` (riêng từng project, vào VCS, không vào build): prefab / scene / RoleMap, đường dẫn object,
rule, lý do, người, ngày. Gate trừ nợ trước khi chấm. Nợ quá 30 ngày tô vàng trong cửa sổ Kiểm tra.

---

## 9. Hiệu năng

- Loop chỉ cho Decoration, Spinner, Title, Bar khi thấp, Timer khi thấp.
- Chữ chạy từng ký tự chỉ cho title, tên item, thông báo; không dùng trong list dài.
- List: tổng lệch không quá 0.6 s (chia đều khi list dài), stagger tối đa 40 item; trượt về chỗ chỉ khi list ≤ 50 item.
- AutoBind quét nửa giây một lần, chỉ canvas có object mới (`hierarchyCount` đổi), mỗi object xét một lần; role của object
  đã xét được nhớ (quét lại một canvas không suy lại cả cây). Danh sách canvas gốc chỉ tìm lại khi scene nạp / gỡ, số object
  gốc đổi, cây gốc chứa canvas màn hình đổi, và 5 s một lượt dự phòng. Nhịp bình thường không cấp phát.
- Counter, Badge, Timer theo dõi chữ bằng so chuỗi mỗi frame; Icon so tham chiếu sprite; Slider, Scrollbar so giá trị (chỉ
  khi đang bật).
- Icon đổi sprite dồn dập (quá 3 lần trong 0,15 s — ảnh động bằng code) thì tự thôi motion đổi ảnh.
- Pool cho damage text, sfx voice, coin bay (tối đa 24 đồng một lượt).
- Pixel Edge: chỉ lúc khung đang hiện mới đổi material (một material mỗi canvas, Graphic con vẫn gộp batch như cũ); mỗi khung chỉ
  ghi 3 tham số material, không dựng lại mesh. Đứng yên thì trả material cũ — không tốn gì. Shader thêm vài phép tính mỗi điểm
  ảnh, không texture, không render ra texture riêng.

---

## 10. Phân phối và phiên bản

- Module = **một folder** (đặt ở đâu trong `Assets` cũng được): code, `Docs/`, `OdinStubs/` (tự tắt khi có Odin), `Skill~/`
  (skill `ui-motion`, Unity bỏ qua). Không chứa asset hay luật của project nào: chép bản mới đè nguyên folder. Không sửa
  file trong folder module ở project game; cần khác thì sửa ở nguồn module và tăng bản.
- Của project, nằm ngoài folder module: asset RoleMap / Settings / Profile (mục 2), `ProjectSettings/UIMotionProject.json`
  (mục 2.4), `ProjectSettings/UIMotionProject.md`, `ProjectSettings/UIMotionDebt.json` (mục 8.3), sink sfx và code nối vào
  module (`IUIMotionHideable`…).
- Skill `ui-motion`: `node Skill~/ui-motion/scripts/uimotion.mjs install-skill` cài vào `~/.claude/skills/ui-motion` (mở
  project nào cũng có); `install-module` chép / nâng module vào project khác.
- Phiên bản: `UIMotionDefaults.Version` và `Docs/CHANGELOG.md`.
- Define tự bật khi mở Editor, ghi cho mọi nền tảng build; gỡ package thì define tự gỡ. Menu: **Tools/UI Motion/Đồng bộ
  define**.

  | Define | Bật khi có | Thiếu thì mất |
  |---|---|---|
  | `UIMOTION_TMP` | TextMeshPro | overload TMP (Counter, Title… vẫn chạy với Text) |
  | `UIMOTION_UNITASK` | UniTask | `ShowAsync` / `HideAsync` |
  | `UIMOTION_UIEFFECT` | UIEffect (assembly Coffee.UIEffect) | template `Dissolve`, sandbox cũ |
  | `UIMOTION_UIEXTENSIONS` | UI Extensions (assembly UnityUIExtensions) | template `MorphSquircle`, sandbox cũ |

- Yêu cầu: Unity 2021.3+, DOTween, uGUI. Tuỳ chọn: TextMeshPro, UniTask, Odin, UIEffect, UI Extensions, Test Framework.
  Đã chạy thật: Unity 6000.3; Unity 6000.2 + Odin.
- Chép bản mới vào project đã có module: RoleMap bấm Cập nhật theo bản module mới (mục 2.2), rồi Áp luật riêng của project;
  Settings giữ nguyên, phạm vi mới lấy mặc định.
- Không asmdef (DOTween Modules nằm ở firstpass). Test bọc `#if UNITY_INCLUDE_TESTS`.

---

## 11. Định nghĩa "xong" cho một role hoặc component mới

- [ ] Có dòng trong RoleMap mặc định (mục 4); đổi bảng mặc định thì `UpgradeDefaults` gộp được vào asset cũ (có test)
- [ ] Resolver nhận diện được (mục 3)
- [ ] Binder biết gắn gì, có phạm vi trong Settings, theo luật chỗ đứng (mục 3.4)
- [ ] Có rule gate nếu là role bắt buộc (mục 8)
- [ ] Có ô trong trang Bảng role của Role Sandbox (test `RoleGallery_HasEveryRole_AndEveryButtonRuns` đỏ nếu thiếu)
- [ ] Có test Play mode: kịch bản chính, ngắt giữa chừng, reduce motion
- [ ] Chỉ đổi phần hiển thị; OnDisable chỉ trả thứ chính nó đổi; nhường kênh game đang tween; tween `SetLink` theo object và
  mang id của module (`UIMotion.Own`) (mục 6)
- [ ] Có kịch bản chung sống với code game: game đổi giá trị sau lúc gắn, game tween cùng target, tắt giữa chừng
- [ ] Có mục trong CHANGELOG
- [ ] Không thêm class / tên / số của một project cụ thể vào code hay bảng mặc định: thứ đó vào file luật riêng của project

---

## 12. Màn diễn theo kịch bản

Có những màn người chơi **ngồi xem**: mở rương, gacha, lên cấp, kết quả trận. Motion theo role ở đây ra một loạt khối cùng nảy
vào, không có chờ đợi, không có cao trào. Những màn này dùng **màn diễn** (`UIMotionCeremony`): một kịch bản có nhịp, một đồng
hồ điều khiển mọi khối, hiệu ứng, tiếng.

### 12.1 Chọn kịch bản

Gặp một trong các tình huống dưới đây thì **lấy luôn kịch bản của dòng đó, không hỏi người dùng ý tưởng**. Nói một câu kịch bản
đang dùng, dựng khung, quay GIF gửi duyệt.

| Tình huống | Kịch bản | Component | Gọi |
|---|---|---|---|
| **Nhận thưởng**: nhận nhiệm vụ, thư, mốc, treo máy, đổi quà, kết quả gộp ("Chúc mừng nhận được") | Dải băng bung: vệt sáng xé ngang màn, mở thành dải băng **tràn hai mép**, vật trang trí và tiêu đề nhô khỏi mép băng, quà bật ra từng ô; chạm thì băng khép, tài nguyên bay về ví | `UIMotionClaimCeremony` | `Play(rewards, onClosed)`; `Leaving` + `SlotOf(i)` cho tài nguyên bay |
| Mở rương, hộp quà, túi mù một món | Rương không giữ nổi: rơi vào, phồng và nắp bật hé rồi sập lại, khe nắp hé màu độ hiếm, khựng, bật tung, bóng đen món đồ bay lên rồi sáng mặt, tên đập xuống | `UIMotionChestCeremony` | `Play(reward, onClosed)` |
| Gacha, quay thẻ, mở nhiều món | Thẻ úp chia ra lưới, lật từ thường tới hiếm, thẻ huyền thoại bay ra giữa màn diễn trọn rồi về chỗ | `UIMotionGachaCeremony` | `Play(rewards, onClosed)`; một món thì chỉ thẻ giữa màn |
| Lên cấp người chơi, lên hạng, qua chương | Tràn thanh: thanh dâng đầy, số cũ bị ép nhỏ, sáng quét từ đáy lên đỉnh, số mới đập xuống | `UIMotionLevelUpCeremony` | `Play(from, to, fromProgress, toProgress, rewards, onClosed)` |
| Mở khoá nhân vật, tính năng, khu vực | Bẻ khoá: khoá giằng từng cú, càng bật văng, món sáng mặt | `UIMotionUnlockCeremony` | `Play(item, onClosed)` |
| Ghép, tiến hoá, nâng cấp đồ | Hút nhau: lùi lấy đà, lao vào tâm, biến trong ánh sáng, món mới hiện, chỉ số cũ sang mới | `UIMotionMergeCeremony` | `Play(sources, result, stats, onClosed)` |
| Kết quả trận | Thắng: sao đóng từng cái, cái sau nặng hơn, điểm chạy, quà vào hàng. Thua: cùng thứ tự, tiêu đề sụp, lạnh và im | `UIMotionResultCeremony` | `Play(win, stars, score, rewards, onClosed)`; `score` âm = ẩn dòng điểm |
| Quà mỗi ngày, điểm danh, thẻ tháng | Đóng dấu hôm nay: chỉ ô hôm nay nhô lên, quà bật ra rồi về, dấu đập xuống, ô mai sáng nhẹ | `UIMotionDailyCeremony` | `Play(days, today, onClosed)`; `today` đếm từ 0 |
| Vòng quay may mắn | Lấy đà ngược, quay, chậm dần, kim gõ từng nan, nan trúng sáng, quà bay ra | `UIMotionWheelCeremony` | `Play(slices, index, onClosed)` |
| **Chào gói** (IAP): gói khởi đầu, gói nhiều ngày, thẻ tháng, gói nhiều mức, cửa hàng gói | Mở quầy: bảng trồi lên, vật chính vọt khỏi mép bảng, giá và nút đóng có ngay, tiêu đề đập xuống, quà bật từng món, nhãn giá trị đóng dấu mạnh nhất, vệt sáng qua nút giá rồi yên (12.5) | `UIMotionOfferCeremony` | `Play(offer, onClosed)` hoặc `Play(offers, index, onClosed, quick)` |
| Mua gói thành công | Giao tận tay: gói rơi và mở ngay, món bay ra, món quý nhất cuối, dấu Đã nhận | `UIMotionPurchaseCeremony` | `Play(packName, items, onClosed)` |

Ranh giới với hai cách khác:

- **Nhận thưởng không làm thành popup hộp.** Không khung nền bo góc giữa màn, không header, không nút X, không cú phóng to của role
  Popup. Người chơi chỉ cần đọc "được gì" trong một giây rồi chơi tiếp: dải băng tràn ngang, màn đang chơi vẫn thấy mờ phía sau, chạm
  đâu cũng đóng. Gate M-14 báo khi băng bị thu lại thành hộp.
- **Popup thật** thì theo role (Panel + List + `UIMotionFlyTo`): có việc phải chọn hoặc đọc kỹ (chọn 1 trong 3 quà, xem thư, xác nhận).
- **Một, hai tài nguyên lặt vặt** ngay trên màn đang mở (nhặt xu, thu hoạch): không mở màn nào, `UIMotionFlyTo` bay thẳng về ví.
- **`UIMotionRecipes`** (mở rương, lên cấp, mua thành công kiểu một dòng): chỉ cho khối nhỏ nằm trong một screen đang mở, hoặc
  project chưa có art cho cả màn. Đã dựng cả một màn thì dùng màn diễn.

### 12.2 Dựng

1. Đã có popup cũ cho màn này: dựng khung mới làm gốc riêng, chuyển hình và chữ sang rồi **bỏ hẳn khối cũ** (nền tối, rương, tên),
   không để hai nền tối. Popup kế thừa class tự phóng to lúc mở thì ghi đè cho màn này chỉ bật object, không thì cú phóng to chạy
   chồng lên màn diễn.
2. Chọn Canvas hoặc screen phủ kín màn, menu **GameObject/UI Motion/Màn diễn/…**. Khung ra đủ khối, đúng thứ tự vẽ, đã nối
   field. Từ code editor: `UIMotionCeremonyScaffold.Create(UIMotionCeremonyKind.Gacha, parent, art)`; `art` map tên hình ra
   sprite, gán font, gắn component vùng an toàn của project.
3. Thay hình và chữ bằng đồ của game. Giữ thứ tự con, giữ khối `Visual`; bỏ khối không dùng thì để trống field đó (gate M-14 nói
   khối nào bắt buộc). Khối `SafeArea` gắn component vùng an toàn của project; nền tối và hiệu ứng vẫn tràn màn.
4. Tạo **UI Motion/Ceremony Config** nếu muốn đổi nhịp, màu độ hiếm, prefab hiệu ứng, tiếng; gán vào field Config. Trống thì chạy
   số mặc định. Một game một config.
5. Tắt object. `Play` tự bật, đóng thì tự tắt (field **Hide On Close**; tắt field này thì game phải tự ẩn màn, không thì nền tối
   chặn hết cú chạm).
6. **[DEV]** Gọi:

```csharp
inventory.Add(reward); save.Flush();                       // cộng và lưu TRƯỚC, màn diễn chỉ để xem
chestCeremony.Play(new UIMotionReward(icon, "Tên món", UIMotionTier.Legendary, true, 1), () => OpenNextScreen());
```

Khung mỗi màn (con theo thứ tự vẽ). Mọi màn đều có: `Dim` (nền tối, nhận chạm), `FxBack`, … , `FxFront`, `SafeArea/Hint`.

| Màn | Khối riêng | Bắt buộc |
|---|---|---|
| Nhận thưởng | `Board` (neo ngang kín màn, cao tự tính theo số hàng) gồm `Crest` (sau băng), `Band` (`Foot` dải tối dưới băng, `Bg`, `Pattern`), `FxSlots`, `Slots` (ô vuông, kịch bản tự xếp và căn giữa), `Title` (neo mép trên), `Hint` (trên `Foot`) | Board, Band, Title, ô quà |
| Rương | `Shadow`; `Chest` (tâm xoay ở đáy) gồm `LidOpen`, `Interior`, `FxInside`, `Body`, `LidClosed`, `Seam`; `Item`; `NewBadge`; `Name` | Chest, hai nắp, Seam, Item |
| Gacha | `DealFrom`; `Cards` (thẻ, mỗi thẻ `Visual` gồm `Back`, `Face`); `HeroDim`; `FxHero`; `HeroCard`; `Name`; `SafeArea/BtnSkip` | HeroCard; từ hai lượt: thẻ lưới, DealFrom, BtnSkip |
| Lên cấp | `Emblem` gồm `Core` (Mask, chứa `FxInside`), `Frame`, `Number`; `ExpBar`; `Title`; `Rewards` | Emblem, Number |
| Mở khoá | `Item`; `Seam`; `Lock` gồm `Shackle` (tâm xoay ở chân trái), `Body`; `NewBadge`; `Name` | Item, Lock, Body, Shackle, Seam |
| Ghép | `Sources` (thẻ, kịch bản tự xếp vòng); `Result`; `Name`; `Stat1…` | Sources, Result |
| Kết quả | `Stars` (ô trống trước, sao sáng sau); `TitleWin`; `TitleLose`; `Score`; `Rewards`; `SafeArea/Actions` | hai tiêu đề |
| Quà ngày | `Panel` chứa các ô (`Visual` gồm nền, `Content`, `Ring`, `Stamp`); `Hero` | ô, Hero |
| Vòng quay | `Board` gồm `Wheel` (nan 0 ở đỉnh, đếm theo chiều kim đồng hồ), `Shade`, `Hub`, `Pointer`; `HeroDim`; `FxHero`; `Hero`; `Name` | Wheel, icon từng nan, Hero |
| Chào gói | `Board` gồm `Hero`, `FxHero`, `Panel`, `Title`, `Body/Content` (ô quà, cột ngày, dòng quyền lợi), `Timer`, `Buy` (`Visual` gồm `FxGlow`, `BtnBuy`), `Value`; `SafeArea/Close`. Kệ thẻ: nhiều thẻ mua thay cho `Body` và `Buy` | Board, Close, chỗ mua; bố cục một nút giá: Body, Content và ít nhất một loại ruột |
| Mua gói | `Package` (tâm xoay ở đáy) gồm `Inside`, `Mouth`, `Body`, `Lid`, `Receipt`; `Items`; `Name` | Package, Mouth, Items |

Hình cần có (cỡ theo canvas 1080, xuất gấp đôi nếu cần nét). Các lớp cùng một vật xuất **cùng khung, cùng cỡ** để chồng khít:

| Màn | Hình | Cỡ khung |
|---|---|---|
| Nhận thưởng | `claim_band` (9 mảnh theo chiều dọc, kéo ngang), `claim_pattern` (hoạ tiết lặp, mép trong suốt), `claim_crest` (linh vật, rương…), `cell`, `cell_ring` | băng 64 × 240, viền 48; ô lặp 160 × 160; trang trí 340 × 398, 140 đáy bị băng che; ô quà 184 × 184 |
| Rương | `chest_body`, `chest_lid` (nắp đóng), `chest_lid_open` (nắp mở), `chest_interior` (lòng rương); `shadow` | 640 × 640, bản lề nắp ở 53 % chiều cao tính từ đáy; bóng 660 × 120 |
| Gacha, thẻ thưởng | `card_back`, `card_frame` (trắng xám, nhuộm theo độ hiếm), `card_inner` | thẻ lưới 232 × 323, thẻ lớn 560 × 779, một bộ hình dùng chung |
| Lên cấp | `level_core` (cũng là mặt nạ), `level_frame`; `bar_bg`, `bar_fill`; `ribbon` | 560 × 560; thanh 744 × 72; dải 860 × 210 |
| Mở khoá | `lock_body`, `lock_shackle` | 364 × 448 |
| Kết quả | `star_slot`, `star_full`; `ribbon`, `ribbon_gray`; `panel` | sao 280 × 280 |
| Quà ngày | `popup`, `cell`, `cell_ring`, `tick` | 9 mảnh; dấu 120 × 120 |
| Vòng quay | `wheel_disc`, `wheel_rim`, `wheel_shade`, `wheel_hub`, `wheel_pointer` | 940 × 940, tâm 200, kim 138 × 184 |
| Chào gói | `offer_hero` (nền trong), `popup`, `ribbon`, `btn`, `btn_gray`, `offer_value` (nhãn), `offer_close`, `offer_arrow`, `offer_clock`, `offer_spinner`, `cell`, `tick`; nhiều mức thêm `offer_backdrop`; kệ thẻ thêm `offer_strip`, `badge` | vật chính 1080 × 1080, phần chân bị bảng che; nhãn 304 × 304; nút 512 × 148; nền tràn màn |
| Mua gói | `pack_body`, `pack_inside`, `pack_lid`, `stamp` | 600 × 525, dấu 420 × 170 |

- Game có hơn ba bậc độ hiếm thì gộp: các bậc hay ra → Thường, bậc giữa → Hiếm, bậc cao nhất → Huyền thoại. Màu đổi trong config.
- Nhận thưởng: tối đa 5 ô một hàng, 1–3 món thì ô to hơn, khung sẵn 10 ô. Hơn 10 loại thì gộp loại trùng, còn dư thì dùng gacha hoặc
  popup có cuộn. Băng tươi, ô quà có viền đậm để không chìm. Muốn có nút xác nhận hoặc nhân đôi thì thêm khối `Actions` vào
  `Board`, cách mép dưới băng 40 (nút gọi `Leave()`): lời nhắc và dải tối `Foot` tự ẩn, chạm nền không đóng nữa.
- Rương ra nhiều món: rương diễn món quý nhất, `onClosed` mở màn nhận thưởng liệt kê đủ món. Muốn xem từng món thì dùng gacha
  nhiều lượt với chỗ chia thẻ đặt ở miệng rương.

### 12.3 Luật

1. **Kết quả có trước, màn diễn chỉ kể lại.** Game quay, cộng, lưu xong mới gọi `Play`. `onClosed` chỉ để chuyển màn: màn bị tắt
   giữa chừng thì `onClosed` không chạy, phần thưởng để ở đó là mất. Không dàn cảnh "suýt trúng".
2. **Luôn bỏ qua được.** Chạm một lần tới cao trào (món sáng mặt, sao cuối, vòng dừng), chạm lần nữa tới cảnh cuối, cảnh cuối
   chạm là đóng; màn có khối `Actions` (kết quả) thì đóng bằng nút. Bỏ qua không được làm mất thông tin: cảnh cuối phải đủ món, đủ số. Nhận thưởng, quà ngày, mua gói: chạm một lần tới cảnh
   cuối. Gacha nhiều lượt: chạm = món kế, nút Bỏ qua = thẻ huyền thoại kế.
3. **Hiếm hơn thì chờ lâu hơn, sáng hơn.** Đồ thường đi thẳng, đồ hiếm mới có nhịp giằng và hé màu: chính nhịp thêm đó báo trước là
   đồ quý. Món quý nhất luôn ra cuối.
4. **Màn gặp nhiều thì nhẹ.** Thứ tự lượng hiệu ứng (Fx Amount trong config), không màn nào được vượt màn đứng sau nó:

   | Nhận thưởng | Quà ngày | Chào gói, mua gói | Ghép, lên cấp | Vòng quay | Mở khoá | Kết quả | Rương, gacha huyền thoại |
   |---|---|---|---|---|---|---|---|
   | 0.3 | 0.35 | 0.5 | 0.6 | 0.7 | 0.8 | 0.85 | 1 |

5. **Thua không nổ.** Không loé, không pháo giấy, không rung; sáng lạnh, ít, chậm. Nút chơi lại lên ngay.
6. **Một khối, một chủ.** Kịch bản đặt vị trí, scale, alpha của các khối mỗi khung. Không gắn Panel, List, Counter, Animator hay
   tween lên khối đó. Gate M-14 bắt component; tween viết trong code thì gate không thấy, phải tự soát. Tool và AutoBind tự bỏ qua cả nhánh màn diễn, chỉ gắn phản hồi nhấn cho nút thật; không cần
   `UIMotionRole`. Nút cuối màn nằm trong khối `Actions`, không gắn thẳng Button lên `Actions`.
7. **Tên và nút đứng yên sau khi hiện.** Không cho chữ thở, trôi, xoay tia sau tiêu đề hay sau món đồ.
8. **Tiếng theo mốc**: mỗi mốc bắn key `ui.ceremony.<mốc>` (`land`, `charge`, `knock`, `hint`, `burst`, `reveal`, `name`, `stamp`,
   `settle`, `flip`, `tick`, `star`, `count`, `item`) qua `UIMotionFeedback`. Có sink riêng thì map key; dùng player kèm sẵn thì
   gán clip ở mục Tiếng theo mốc của config. Sự kiện mang role None: sink rẽ theo role phải xét key này trước. Mốc bị bỏ qua thì
   không kêu.
9. **Giảm chuyển động**: bỏ hết phần chờ. Rương, mở khoá, vòng quay vào thẳng lúc lộ quà; màn khác vào thẳng cảnh cuối. Không loé,
   không rung, không prefab hạt.

### 12.4 Màn chưa có trong bảng

Màn khác cần diễn (nhận danh hiệu, tổng kết mùa, mở bản đồ mới…): **tự viết kịch bản theo năm nhịp**, đề xuất một bản kèm lý do,
không đưa ba bản cho người dùng chọn.

| Nhịp | Phần thời gian | Làm gì | Câu phải trả lời được |
|---|---|---|---|
| Vào | 15 % | vật chính vào chỗ, nền tối, thứ khác lùi lại | Mắt nhìn vào đâu? |
| Nén | 25–45 % | lực tích lại ở **chính vật chính**: phồng, run, bị giữ lại; hé một phần đáp án (màu độ hiếm, bóng đen) | Cái gì đang muốn bung ra? |
| Bùng | 10 % | khựng một nhịp rồi bật, loé ngắn, hạt toả từ đúng chỗ bật | Lực thoát ra ở đâu? |
| Lộ | 20 % | thứ người chơi chờ hiện rõ, tên đập xuống | Được cái gì? |
| Nghỉ | còn lại | mọi thứ đứng yên, chỉ sáng nhẹ; quà phụ, nút, lời nhắc chạm | Làm gì tiếp? |

- Lấy hình ảnh lực từ **đúng việc đang xảy ra**: rương thì nắp không giữ nổi, khoá thì giằng, thanh thì tràn. Không dùng lại một
  kiểu nổ cho mọi màn.
- Tổng dài: nhận thưởng ≤ 1,2 s; gặp mỗi ngày hoặc lặp nhiều ≤ 2 s; hiếm gặp ≤ 4 s; vòng quay 5 s; gacha mười lượt tới 9 s
  vì mỗi món là một nhịp riêng, chạm đi nhanh được.
- Nhịp ra (tuỳ chọn): ghi đè `OutroSeconds`, đọc `LeaveProgress` trong `Evaluate`. Đóng bằng `Leave()` thì diễn nhịp ra, `Close()` thì
  đóng ngay.
- Dựng: class con của `UIMotionCeremony`, viết `Evaluate(t)` là hàm của thời điểm (không tween, không coroutine, không cộng dồn
  theo khung), `NextStop` trả điểm dừng khi chạm, `CollectProblems` khai khối bắt buộc. Mẫu ngắn nhất: `UIMotionUnlockCeremony`.
- Test tối thiểu: bỏ qua ra đúng hình như chạy hết; đóng giữa chừng trả tư thế nghỉ; giảm chuyển động đứng yên; ngân sách hình.

### 12.5 Chào gói (IAP)

Màn bán hàng được phép bắt mắt hơn tính năng thường, nhưng người chơi ở lại để đọc và quyết định. Vì vậy nó khác các màn diễn còn
lại: có nút bấm từ sớm, có trạng thái đứng yên lâu, có đổi gói, có chờ cửa hàng.

**Chọn bố cục** theo số gói đem chào. Cả ba dùng một component, menu **Màn diễn/Chào gói: …**:

| Đem chào | Bố cục | Sức chứa của khung |
|---|---|---|
| Một gói, hoặc vài gói khác loại xem lần lượt | **Một gói**: vật chính nhô khỏi mép bảng, một nút giá, mũi tên sang gói khác | ruột là 8 ô quà, hoặc 3 cột ngày × 4 món, hoặc 6 dòng quyền lợi, tự chọn theo nội dung gói |
| Cùng một gói với 2–3 mức giá | **Nhiều mức**: tràn màn, dải thẻ mức ở đáy, tab ngày | 3 mức, 3 tab, 8 ô mỗi tab |
| 2–3 gói để so với nhau | **Kệ thẻ**: mỗi thẻ là một nút mua, thấy hết giá cùng lúc | 3 thẻ × 4 món |

Quà nhiều hơn sức chứa thì `Play` báo lỗi ngay, không giấu bớt món. Khối nào gói không có chữ thì tự ẩn.

**Vòng đời:**

| Lúc | Diễn gì |
|---|---|
| Vào, 1,3 s | giá, nút đóng hiện cùng vật chính và bấm được từ **0,3 s**; nhãn giá trị đóng dấu ở 1 s là cú nhấn mạnh nhất |
| Đứng yên | nút giá thở và quét sáng mỗi 6 s, nhãn giá trị loé ngay sau vệt đó; hạt sáng bay chậm quanh vật chính; món quý nhất có viền sáng |
| Đổi gói, đổi tab, 0,3 s | ruột trượt theo hướng bấm, quà mới loé nối nhau, bảng đứng yên; đổi gói thì vật chính và nhãn nổ lại. Chưa đổi xong thì chưa mua được: giá trên nút chưa chắc là giá của gói sắp hiện |
| Bấm mua | sóng quanh nút, giá đổi thành vòng chờ, mọi lối khác mờ đi và khoá |
| Huỷ, lỗi | trở lại như trước, không diễn gì |
| Mua xong | thu bảng, **giữ nền tối**, nối thẳng sang `UIMotionPurchaseCeremony` |
| Mở lại (`quick`) | mọi thứ vào cùng lúc, 0,35 s |
| Đóng | nút X hoặc chạm nền tối; chạm vào bảng thì không đóng |

**[DEV]** Gọi:

```csharp
offer.BuyRequested += index => store.Buy(ids[index], ok =>   // nối một lần
{
    if (!ok) { offer.CancelBuy(); return; }
    inventory.Add(goods[index]); save.Flush();               // giao và lưu TRƯỚC
    bought = true;
    offer.CompleteBuy(purchase, () => purchase.Play(names[index], goods[index], GoBack));
});
bought = false;
offer.Play(offers, 0, () => { if (!bought) GoBack(); }, quick: seenBefore);
offer.SetCountdown("23:59:59");                              // mỗi giây; hết giờ: offer.Expire("Hết giờ")
```

`onClosed` của màn chào chạy mỗi lần màn đóng, **kể cả lúc mua xong**, ngay trước khi màn nhận đồ mở. Vì vậy chuyển màn ở đó phải
chừa trường hợp vừa mua (`bought` ở trên), không thì game chuyển màn hai lần.

**Luật riêng:**

1. **Module không bịa gì.** Giá, giá cũ, %, số lượng, giờ, lượt mua đều do game đưa vào; giá lấy đúng chuỗi cửa hàng trả về. Giá cũ chỉ
   đưa vào khi đã từng bán giá đó, đồng hồ chỉ hiện khi gói hết hạn thật.
2. **Giá và nút đóng không bao giờ đến muộn.** Không trì hoãn, thu nhỏ hay làm mờ nút đóng để ép xem.
3. **`CancelBuy` hoặc `CompleteBuy` phải được gọi ở mọi nhánh** của cửa hàng, kể cả lỗi mạng và hết giờ chờ, không thì màn khoá mãi.
4. **Một nút giành mắt.** Chỉ nút giá thở và quét sáng. Kệ thẻ thì không nút nào thở, chỉ thẻ quý nhất có viền sáng.
5. **Tia không cắt qua chữ.** Tia bật từ mép khối ra; phía nào có chữ đứng sát thì không bắn (`UIMotionFxShapes.Pop`, `lowest` /
   `highest`).
6. Hạt sáng lúc đứng yên và nút giá thở là ngoại lệ của 12.3 luật 7 và 13.2 luật 2, chỉ cho màn này. Tắt hạt: **Idle Fx** = 0 trong
   config, mục Offer.
7. Chữ dài thì tự thu nhỏ tới cỡ sàn rồi mới cắt "…"; giá, %, số lượng không bao giờ bị cắt, số quá dài ghi gọn và **làm tròn xuống**
   (99 999 thành 99K).
8. Fx Amount không vượt màn mua gói: lúc nhận đồ mới là lúc vui nhất.

---

## 13. VFX trên UI

### 13.1 Bật chỗ nào

Hiệu ứng hạt và ánh sáng **tắt hết theo mặc định**, bật có chủ đích. Tool không tự gắn.

| Muốn | Dùng |
|---|---|
| Nút chính mời bấm | `UIMotionFx` trên nút: **Tự quét sáng** 3 s, **Burst On Click** |
| Nút phản hồi ngay chỗ ngón chạm | `UIMotionFx` bật **Wave On Press**: vòng sáng lan từ điểm chạm ra hết nút (13.1.1) |
| Ô đồ đang trang bị, thẻ đang chọn | `UIMotionFx` → `SetGlow(true)`: viền sáng thở rất nhẹ |
| Vừa nâng cấp, vừa đổi đồ tại chỗ | `UIMotionFx` → `Rise()` / `Burst()` |
| Coin, gem bay về ví | `UIMotionFlyTo` bật **Glitter**: vệt sáng theo đồng, loé ở ví |
| Thanh kinh nghiệm, năng lượng đang chạy | `UIMotionSlider` bật **Tip Spark**: tia ở đầu thanh lúc chạy |
| Cả một màn diễn | mục 12 |

#### 13.1.1 Sóng khi chạm

Chạy lúc ngón **vừa chạm xuống**, không đợi nhả; nút vẫn co và nảy như thường. Vòng cắt theo dáng nền nút, nằm dưới chữ và icon,
màu tự lấy từ nền nút: lam ra cyan, lục ra lá mạ, vàng ra trắng. Nút khoá thì không có sóng.

| Ô | Mặc định | Chọn |
|---|---|---|
| Wave Cell | 27 | cạnh ô vuông, theo lưới art của game khối / pixel; **0 = vòng tròn mượt** cho game art thường |
| Wave Width | 432 | bề dày vòng; dày hơn nút thì đọc như dải sáng quét qua |
| Wave Seconds | 0,5 | thời gian lan |

- Gắn `UIMotionFx` trên chính nút, hoặc trên mặt nút là con của nó. Mặt nút lấy theo thứ tự: **Shape**, ảnh Target Graphic của
  Button, Image tại chỗ.
- Cả game dùng một kiểu, một bộ số. Dùng được trong list vì chỉ chạy khi chạm.
- Nền mang material riêng của game thì không có sóng (module không đụng material đó).
- Nền gần trắng: sóng rất nhạt vì không còn sáng hơn được; nút loại này dựa vào co / nảy.
- Chữ trắng không viền trên nút vàng, cam sẽ chìm lúc sóng đi qua: cho chữ viền hoặc màu đậm.

### 13.2 Luật

1. **Một màn chỉ một khối tự quét sáng**, là nút chính. Không trong item của list (gate M-8). Viền sáng thì được: ô đang trang bị
   nằm trong lưới là đúng chỗ.
2. **Hiệu ứng đi theo sự kiện**: bấm, nhận, đầy, lên cấp. Không có sự kiện thì không có hạt, trừ quét sáng nút chính, viền sáng và
   màn chào gói (12.5).
3. **Màu lấy từ chính khối hoặc phần thưởng**, sáng hơn một bậc. Không đem một màu vàng cho mọi thứ.
4. **Không che chữ và số.** Hạt đi ra ngoài khối; loé chỉ có trong màn diễn, tắt hẳn trong 0,3 s trước khi tên hiện.
5. **Không tia xoay sau tiêu đề, món đồ.** Sáng toả đứng yên hoặc đập một nhịp rồi tắt.
6. **Thứ tự lớp**: nền tối, hiệu ứng sau, vật chính, tên và số, hiệu ứng trước, nút và lời nhắc.
7. **Giảm chuyển động**: chỉ còn viền sáng đứng yên.

### 13.3 Ngân sách

- Hiệu ứng của module vẽ bằng `UIMotionFxCanvas`: một lớp = một mesh, một atlas, một draw call, không ParticleSystem, không cấp phát
  sau khung đầu. Lớp không có gì để vẽ thì không tốn draw call.
- Mỗi màn thường ≤ 140 hình cùng lúc, màn diễn huyền thoại ≤ 220. Đọc `QuadCount` để soát.
- Hiệu ứng phủ rộng (sáng toả, loé) tối đa hai lớp chồng nhau: máy yếu tốn ở diện tích vẽ, không ở số hạt.

### 13.4 Thay bằng prefab hiệu ứng của game

Config của màn diễn có bảng **prefab hiệu ứng**: chỗ × từ độ hiếm nào. Có prefab thì thay phần module vẽ ở chỗ đó, không thì giữ
nguyên. Chỗ nào từng màn đọc:

| Màn | Dust | Charge | Leak | Burst | Rays | Sparkle | Confetti |
|---|---|---|---|---|---|---|---|
| Rương | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| Gacha (thẻ giữa màn) | | ✔ | | ✔ | ✔ | ✔ | ✔ |
| Lên cấp | | | | ✔ | | ✔ | |
| Mở khoá | | | | ✔ | ✔ | ✔ | ✔ |
| Ghép | | | | ✔ | | ✔ | |
| Kết quả (thắng) | | | | | | ✔ | ✔ khi đủ sao |
| Quà ngày | | | | ✔ | | | |
| Vòng quay | | | | ✔ | ✔ | ✔ | |
| Chào gói | | | | ✔ ở nhãn giá trị | ✔ | ✔ | |
| Mua gói | ✔ | | | ✔ | | ✔ | |
| Nhận thưởng | | | | ✔ | | ✔ | ✔ |

- Prefab phải vẽ được trong Canvas (UIParticle, Image, shader UI): ParticleSystem trần không hiện trên canvas Overlay. Làm prefab
  theo quy chuẩn VFX của team nếu project có; module này chỉ bật tắt nó đúng nhịp.
- Prefab được sinh một lần lúc `Play`, bật khi tới nhịp, tắt khi hết nhịp hoặc đóng màn. Đặt chạy lại từ đầu khi bật
  (Play On Awake), không tự huỷ.
- Giảm chuyển động thì module không bật prefab.
- Gốc prefab đặt vào tâm khối của nhịp đó; thiết kế theo canvas 1080.
- Pháo giấy chỉ chạy ở độ hiếm bật cờ Confetti trong config, kể cả khi đã gán prefab.
