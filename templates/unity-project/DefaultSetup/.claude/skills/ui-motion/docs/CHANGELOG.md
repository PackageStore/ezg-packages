# CHANGELOG — UI Motion

Phiên bản ghi ở `UIMotionDefaults.Version`, hiện trên Inspector của UIMotionSettings.

## 0.9.4 — 2026-12-31

Màn chào gói IAP.

**Nâng từ 0.9.3**: chép đè folder module. Màn diễn đã dựng không đổi hình, trừ số lượng quá dài so với ô quà thì ghi gọn (x20K).

- **`UIMotionOfferCeremony`**, một component cho ba bố cục (menu Màn diễn/Chào gói): **một gói**, **nhiều mức**, **kệ thẻ**. Ruột là
  hàng quà, cột ngày, tab ngày hoặc danh sách quyền lợi, tự chọn theo nội dung gói.
- Đủ vòng đời: vào, đứng yên, đổi gói / tab, chờ cửa hàng, huỷ, hết giờ, đóng, mở lại nhanh; mua xong nối sang
  `UIMotionPurchaseCeremony` mà nền tối không chớp. Giá và nút đóng bấm được từ 0,3 s.
- FX: chớp và vệt sáng sau vật chính, tia ở từng cú chạm, hạt sáng và viền sáng lúc đứng yên, sóng khi bấm mua.
- Config thêm mục **Offer** (nhịp, Fx Amount, Idle Fx). Chỗ đọc prefab: Rays, Burst, Sparkle.
- `UIMotionFxShapes` thêm `Pop`, `Motes`, `Glint`, `Sweep`; `UIMotionLabel` thêm `Fits`, `Compact`.
- Quy chuẩn 12.5: chọn bố cục, vòng đời, cách nối cửa hàng, luật riêng.

## 0.9.3 — 2026-12-31

Sóng khi chạm: nút phản hồi ngay chỗ ngón vừa đặt xuống.

**Nâng từ 0.9.2**: chép đè folder module. Tắt mặc định, nút đang chạy không đổi.

- `UIMotionFx` thêm ô **Wave On Press**: một vòng sáng lan từ điểm chạm ra hết nút, cắt theo dáng nền, nằm dưới chữ và icon, màu tự
  lấy từ nền nút, chạy cùng co / nảy. **Wave Cell** là cạnh ô vuông cho game khối / pixel; 0 là vòng tròn mượt. Gọi bằng code: `Wave(screen, camera)`.
- Nút khoá, nền mang material riêng của game, và lúc bật giảm chuyển động thì không có sóng. Không thêm object con vào nút.
- Quy chuẩn 13.1.1: cách gắn, chọn số, chỗ không hợp.

## 0.9.2 — 2026-12-28

Khung nhận thưởng theo thang chữ chung.

**Nâng từ 0.9.1**: chép đè folder module. Màn nhận thưởng đã dựng bằng 0.9.1 giữ cỡ chữ cũ; muốn dải tối tự ẩn khi có nút thì gán
`Board/Band/Foot` vào ô **Foot** của component.

- Khung `UIMotionClaimCeremony` dựng bằng menu: tiêu đề 80 (trước 96), lời nhắc 40 (trước 44).
- Màn có khối `Actions` thì dải tối dưới băng tự ẩn, không để lại một dải trống.

## 0.9.1 — 2026-12-28

Màn nhận thưởng. Trước đây quy chuẩn xếp nó vào popup thường nên lần nào dựng cũng ra một hộp giữa màn.

**Nâng từ 0.9.0**: chép đè folder module. Màn diễn đã dựng không đổi hình.

- **`UIMotionClaimCeremony`** (menu Màn diễn/Nhận thưởng): dải băng tràn hai mép đè lên màn đang chơi, tiêu đề và vật trang trí nhô
  khỏi mép băng, quà bật từng ô, xong trong khoảng một giây; tự chia hàng và căn giữa theo số món.
- Màn diễn có **nhịp ra**: `Leave()` (chạm cảnh cuối, nút cuối màn), sự kiện `Leaving` để tài nguyên bay về ví từ `SlotOf(i)`.
  `Close()` vẫn đóng ngay. Màn không khai `OutroSeconds` thì hai hàm như nhau.
- Quy chuẩn 12.1: nhận thưởng không làm thành popup hộp; ranh giới với popup thật và với tài nguyên lặt vặt. Gate M-14 báo khi băng
  không tràn hai mép.

## 0.9.0 — 2026-12-28

Màn diễn theo kịch bản và VFX UI. Motion theo role lo tốt nút, popup, list, nhưng các màn người chơi ngồi xem (rương, gacha, lên
cấp…) mỗi lần đều phải nghĩ kịch bản từ đầu, và module gần như chỉ có chuyển động, thiếu ánh sáng và hạt.

**Nâng từ 0.8.2**: chép đè folder module. Không cần cập nhật RoleMap. Màn đang chạy không đổi: mọi hiệu ứng mới tắt mặc định, gate
M-14 chỉ xét object có component màn diễn.

- **Chín màn diễn** (`Ceremony/`): `UIMotionChestCeremony`, `UIMotionGachaCeremony`, `UIMotionLevelUpCeremony`,
  `UIMotionUnlockCeremony`, `UIMotionMergeCeremony`, `UIMotionResultCeremony`, `UIMotionDailyCeremony`, `UIMotionWheelCeremony`,
  `UIMotionPurchaseCeremony`. Hình là hàm của thời điểm: chạm để bỏ qua luôn ra đúng cảnh, đóng giữa chừng trả tư thế nghỉ, giảm
  chuyển động đứng ở cảnh cuối. Số nhịp, màu độ hiếm, prefab hiệu ứng, tiếng theo mốc nằm trong `UIMotionCeremonyConfig`.
- **Dựng khung bằng menu** GameObject/UI Motion/Màn diễn, hoặc `UIMotionCeremonyScaffold.Create`: đủ khối, đúng thứ tự vẽ, đã nối.
- **`UIMotionFxCanvas`**: hạt và ánh sáng UI vẽ bằng một mesh, một atlas, một draw call mỗi lớp; không ParticleSystem.
- **`UIMotionFx`** cho khối UI thường: quét sáng, tia bung, vệt đi lên, viền sáng. `UIMotionFlyTo` thêm **Glitter**,
  `UIMotionSlider` thêm **Tip Spark**.
- Tool, AutoBind, gate bỏ qua cả nhánh màn diễn (`IUIMotionScripted`, nhận bằng code nên RoleMap cũ vẫn đúng), chỉ gắn nhấn cho
  nút thật bên trong.
- Gate mới **M-14** (màn diễn ráp thiếu khối, người chơi kẹt, motion khác giành khối); M-8 tính cả `UIMotionFx` tự quét sáng.
- Mẫu sink có nhánh cho key màn diễn.
- Quy chuẩn mục 12 (kịch bản, cách dựng, năm nhịp cho màn chưa có) và mục 13 (VFX UI). Skill `ui-motion`: `reference/ceremony.md`,
  khảo sát liệt kê màn nên diễn mà chưa có màn diễn.
- Test EditMode `UIMotionCeremonyTests`, `UIMotionCeremonyScaffoldTests`.

## 0.8.2 — 2026-12-25

Pivot khi co / nảy / xoay (`M-13`). Screen ghép tay hoặc sinh bằng code hay đặt `pivot` góc `(0, 1)`, `(0, 0)` hoặc cạnh trái
`(0, 0.5)` cho tiện tính toạ độ; gắn motion vào thì nút, thẻ, tab co giật chéo về góc đó.

**Nâng từ 0.8.1**: chép đè folder module. Gate báo thêm `M-13` ở object co / nảy / xoay đang để pivot lệch — project đặt gate
chế độ Chặn build thì chạy gate trước khi build. Bấm **Sửa** (hoặc **Gắn tất cả**) trong cửa sổ Kiểm tra để đổi hàng loạt, hình
đứng yên chỗ cũ. Code game đọc / ghi `anchoredPosition` của object được sửa thì số đổi theo pivot mới: soát lại các chỗ đó.

- `UIMotionPivot` (mới): `SetKeepPlace` đổi pivot mà hình đứng yên (anchor điểm, anchor kéo giãn, scale, góc xoay, object đang
  lưu scale 0); `IsValidForScale`, `NormalizeIfSkewed`. Chuẩn là tâm `(0.5, 0.5)`; tab / ô dock được dùng giữa cạnh đang bám
  mép thanh (≤ 18 px); `Spinner` bắt buộc tâm.
- `UIMotionBinder.Apply`: gắn component mới trong Editor (Quét và gắn, save prefab) thì chuẩn hoá luôn pivot của object đó, khung
  popup, item trực tiếp của list. Lúc chạy (AutoBind) không đổi pivot. Gắn trong scene / Prefab Mode thì Undo được.
- Gate **`M-13`** kèm nút **Sửa** cho prefab và scene đang mở; bỏ nhánh list cuộn tái dùng ô, không ghi override lên prefab lồng.
- Quy chuẩn mục 3.5 và bảng gate mục 8. Test EditMode `UIMotion082Tests` và `Pivot_M13_…` trong `UIMotionPhase5Tests`.

## 0.8.1 — 2026-12-17

Nút bẹp như bị đè. Một game cần nút lúc nhấn co dọc nhiều hơn ngang, nhả chậm hơn và nảy mạnh hơn popup, mà Profile chỉ có
một PressScale co đều, nhả = nhấn × 2 cố định, nảy chung Overshoot với popup.

**Nâng từ 0.8.0**: chép đè folder module. Không ghi đè gì thì nút không đổi (ba tham số mới đi theo tham số gốc). Project đã tự
thêm các tham số này vào module (cùng tên, đặt sau `FlyArc`) thì số trong asset Profile lệch một bậc vì `Squash` chen trước:
dời `Param` của ba dòng ghi đè đó lên 1 trước khi mở Unity.

- Tham số mới cuối `UIMotionParam`: `PressScaleY`, `PressReleaseDuration`, `PressOvershoot`. Chưa ai ghi đè thì Profile điền
  theo PressScale / PressDuration × `PressReleaseRatio` / Overshoot sau khi áp ghi đè (preset đổi PressScale thì nút theo).
- `UIMotion.PressDown` / `PressUp` / `Press` dùng hai trục + thời lượng nhả + overshoot riêng; `Press(…, duration)` truyền tay
  vẫn nhả theo tỉ lệ cũ. `UIMotion.PressMinScale` (trục co nhiều hơn) cho `UIMotionButton` nới vùng chạm. Recipe nút trong
  Role Sandbox chờ đúng nhấn + nhả.
- Quy chuẩn mục 2.1 (đoạn "Nhấn nút").
- Test EditMode `UIMotion081Tests`: ba tham số theo tham số gốc ở mọi preset, Team nhả 0.2 s, ghi đè của project tách khỏi
  gốc và giữ qua áp preset, `PressMinScale`.

## 0.8.0 — 2026-12-17

Bài học từ một game đã dựng xong UI meta trên module: list cuộn tái dùng ô diễn lỗi, lưới cần hiện lan từ tâm / theo thứ tự đọc,
CTA thở thì mất nhấn, áp preset làm mất số đã duyệt, HUD trận cần rung / loé theo thời gian game; kèm hướng dẫn cho code game
nằm trong asmdef và việc phải làm sau merge.

**Nâng từ 0.7.2**: chép đè folder module, rồi Tools/UI Motion/Cập nhật RoleMap theo bản module mới (đánh dấu bản; bảng mặc
định không thêm dòng) và Áp luật riêng của project. Motion của project đang có không đổi (List mặc định vẫn thứ tự con; nút
không tự thở). Project từng tự gắn `UIMotionRole` None + bỏ qua con cháu lên list tái dùng ô thì giữ hay
bỏ đều được. Project đã ghi đè số Profile bằng tay: áp lại preset một lần (số không thuộc preset tự sang Ghi đè của project) hoặc
khai `profile.params` trong file luật.

- **List cuộn tái dùng ô** bỏ qua cả nhánh: resolver nhận ra EnhancedScroller, LoopScrollRect / LoopScrollRectBase,
  LoopListView2, LoopGridView, LoopStaggeredGridView, RecyclableScrollRect, RecyclingListView, InfiniteScroll (so cả lớp cha) →
  role None, `SkipChildren` — nhận bằng code (`UIMotionRoleMap.RecycledScrollerTypes`), không cần dòng RoleMap. Trước đây ScrollRect cùng object vẫn ra List: AutoBind gắn List lên
  Content, mỗi lần nạp lại bảng ô tái dùng trượt từ dòng cũ sang dòng mới (~0.5 s). Luật Component có cờ mới **Bỏ qua con cháu**
  (`SkipChildren`, khoá JSON `skipChildren`) cho list tái dùng ô riêng của project; Inspector RoleMap có cột này.
- **Thứ tự hiện của List**: `UIMotionLayoutTransition.Order` = Thứ tự con (mặc định) / Lan từ tâm / Thứ tự đọc; nhịp đo theo vị
  trí thật, ô cùng khoảng cách chung nhịp, ẩn đi ngược nhịp hiện. Hàm tĩnh `StaggerSteps(container, items, order, steps)` cho code
  game tự lệch item. Enum mới `UIMotionStaggerOrder`. Thứ tự con giữ đúng nhịp hiện / ẩn của 0.7.2 (kể cả list dài hơn 40 item).
- **CTA thở lúc nghỉ**: `UIMotionButton` có cờ **Thở lúc nghỉ** (`Breathe`, `SetBreathing(bool)`): module chạy pulse của
  Profile trên phần co, nhấn thì ngưng thở + co / nảy như thường, nảy xong thở lại, nút khoá không thở. Không thêm `Update`
  mỗi frame: nút bật thở mà đang bận (pop vào, khoá) thì thử lại bằng một lệnh chờ 0.25 s. Gate M-8 bắt nút thở
  trong item của list. `UIMotionCard` / `UIMotionToggle`: `OnEnable` thành `override` gọi base.
- **Ghi đè của project trên Profile** (list thứ ba ở tab Ghi đè, `ProjectOverrides`, `SetProjectOverride`,
  `RemoveProjectOverride`): áp preset không xoá, thắng ghi đè của preset; áp preset tự chuyển dòng ghi đè không thuộc preset nào
  sang list này. File luật riêng có khoá mới `profile.params` (`{ "FlyDuration": 1.0 }`), áp vào Profile đang dùng
  (`UIMotionProfileAssets.ActiveProfile()` — chỉ tạo asset của thể loại fallback nếu thiếu, `UIMotionProjectRules.ApplyProfile`).
- **ScreenFx cho HUD trận**: **Theo thời gian game** (rung / loé theo `Time.timeScale`) và **Ảnh loé** (sprite cho lớp loé).
- Quy chuẩn: mục 2.1 (ghi đè của project), 2.4 (`skipChildren`, `profile.params`), 3.4 (list cuộn tái dùng ô), 4 (thứ tự hiện
  của List, CTA thở, HUD trong trận), 6 luật 25 (code game trong asmdef gọi module qua hook), luật 26 (sau merge gắn lại + gate),
  8 (M-8). Skill `ui-motion`: `reference/asmdef-bridge.md`, bước sau merge.
- Test EditMode `UIMotion080Tests`: bỏ qua list tái dùng ô (class plugin quen thuộc, luật riêng `skipChildren`), ScrollRect thường vẫn List,
  nhịp lan từ tâm / thứ tự đọc / thứ tự con trên lưới 3×3, ghi đè của project qua áp preset, `profile.params`, M-8 nút thở.
  Test Play mode `ButtonBreathes` (trong `Phase5Elements_BehaveInPlayMode`): thở lúc nghỉ, nhấn vẫn co, nảy xong thở lại, tắt thở về
  scale nghỉ.

## 0.7.2 — 2026-12-04

Bản vá Pixel Edge: khung đang hiện bị gọi ẩn giữa chừng (Play On = Show) có thể giữ viền ô vuông thêm vài frame thay vì trả
material ngay. Component nhận ra "bắt đầu ẩn" chỉ khi alpha giảm quá 0.0001 mỗi frame; ẩn kiểu Pop / Pop mềm / Zoom fade với
ease InQuad nên mấy frame đầu alpha giảm rất ít, ở fps cao (thiết bị 120 Hz, Editor không khoá fps) chưa tới ngưỡng đó.

**Nâng từ 0.7.1**: chép đè folder module. Không đổi gì với project không gắn Pixel Edge.

- `UIMotionPixelEdge` nhận ra lúc ẩn theo trạng thái của Panel / Popup (cha gần nhất đang fade đúng CanvasGroup của khung):
  `Hiding` là trả material ngay trong frame gọi Hide. Khung do code game tự fade (không có Panel / Popup) thì alpha giảm dù chỉ
  một chút cũng tính là bắt đầu ẩn.
- `UIMotionShowHide` thêm thuộc tính `internal` `MotionGroupForEffects` (CanvasGroup đang fade phần chạy motion) cho hiệu ứng
  đọc alpha biết mình thuộc element nào. API public không đổi.

## 0.7.1 — 2026-12-04

Thanh tab do game quyết định, tấm chọn kiểu bottom nav. Một game dựng thanh điều hướng đáy (tab là Button, tab đang chọn là
một tấm lớn trượt qua lại) phải tự vá ba chỗ: `Select()` gọi trước khi thanh bật (chọn tab mặc định trong `Awake` của cha) bị
bỏ qua im lặng nên tấm đứng ở tab 0; cú bấm bị game từ chối (tab khoá) vẫn kéo tấm sang rồi game phải kéo về; thanh ẩn rồi
hiện lại lệch tab nếu game đổi tab lúc thanh chưa từng bật.

**Nâng từ 0.7.0**: chép đè folder module. Thanh tab đang có không đổi gì (Follow Clicks mặc định bật = như cũ). Code game đã
tự gửi lại `Select` ở LateUpdate hay tự kéo indicator về thì bỏ được; thanh tab Button do game quyết định thì tắt Follow Clicks.

- `UIMotionTabs.Select(i)` gọi lúc chưa gom được tab (trước OnEnable, thanh đang tắt, tab dựng bằng code chưa tới) được nhớ
  và áp ngay khi gom tab: indicator đặt thẳng vào tab đó, không trượt, không nảy, không bắn sự kiện.
- Cờ mới **Follow Clicks** (`_followClicks`, mặc định bật; thuộc tính `FollowClicks`): tắt thì tab Button không tự kéo
  indicator theo cú bấm, indicator chỉ đi theo `Select()` từ code. Tab Toggle không đổi (theo isOn). Đổi cờ lúc chạy có hiệu
  lực ngay.
- Quy chuẩn mục 4 đoạn "Thanh tab dạng tấm" (hierarchy: một indicator đứng trước các tab, anchor x cố định, kéo giãn dọc,
  hình 9-slice là con thụt vào; Match Width, Punch Selected, Follow Clicks), mục 6 luật 17. Skill `ui-motion`: cách dựng thanh
  tab dạng tấm, ghi chú quay GIF kiểm motion trong Editor (`reference/unity-batch.md`).
- Test Play mode `TabsPlateGameDecides`: Select trước khi bật, cú bấm bị game từ chối, đổi tab lúc thanh tắt, tab dựng sau
  lệnh chọn, tấm giữ phần nhô lên / chạy xuống.

## 0.7.0 — 2026-12-04

Viền ô vuông lúc khung hiện (Pixel Edge, tuỳ chọn). Game có art dạng khối / pixel muốn popup hiện ra không chỉ mờ dần: lõi khung
fade như thường, riêng dải viền vỡ thành ô vuông rồi lấp dần. Trước đây chỉ có template `Dissolve` (cần UIEffect, tan cả khối).

**Nâng từ 0.6**: chép đè folder module như thường lệ. Không đổi gì với project không gắn component mới.

- **`UIMotionPixelEdge`** (menu UI Motion/UI Motion Pixel Edge), gắn lên khung (Content của Panel / Popup): **Cell** = cạnh ô (đơn vị
  canvas, nên là bội số lưới art của game), **Edge** = bề dày dải viền theo tỉ lệ cạnh ngắn (mặc định 0.15), **Play On** = chỉ lúc hiện
  hoặc cả lúc ẩn. Ô sát lõi hiện trước, mép ngoài cùng hiện sau, lệch ngẫu nhiên; hiện xong khung nguyên vẹn.
- Tiến độ lấy thẳng từ alpha của CanvasGroup đang fade, không nối vào tween: kiểu hiện nào có fade (Pop, Pop mềm, Fade, Zoom…) cũng
  chạy, code game tự fade CanvasGroup cũng chạy. Chỉ lúc alpha đang lên mới đổi material các Graphic con (đang dùng material mặc
  định) sang shader `UI/UIMotion/PixelEdge` (`Runtime/Resources`, bản chép UI/Default + mặt nạ ô); tới 1, bị tắt, hay bắt đầu ẩn thì
  trả material cũ. Graphic mang material riêng không bị đụng; game đổi material giữa chừng thì giữ của game. Dưới Mask (stencil) ghi
  thẳng vào bản chép material. Reduce motion: không chạy.
- Hằng số mới cuối `UIMotionDefaults`: `PixelEdgeCell`, `PixelEdgeBand`, `PixelEdgeAlphaFrom / To`, `PixelEdgeDepthWeight`,
  `PixelEdgeShaderPath`.
- Quy chuẩn mục 4 đoạn "Viền ô vuông", mục 9 (hiệu năng).
- Test Play mode: hiện thì đổi shader rồi trả, ngắt để ẩn giữa chừng thì trả ngay, tắt giữa chừng thì trả, material riêng của game
  không bị đụng / game đổi giữa chừng thì giữ, reduce motion không chạy.

## 0.6.1 — 2026-10-23

Delay của List. Một game đặt Delay trên UI Motion List để các ô vào sau khi popup gần mở xong nhưng ô vẫn hiện ngay: popup
dựng ô trong `Start` (sau khi list bật), list bật lúc chưa có item nên kết thúc lần hiện ngay và Delay không còn chỗ áp; ô tới
sau đi đường "item thêm vào" vốn không đọc Delay. Thêm nữa, list có sẵn item lúc bật cũng chỉ lùi marker theo Delay, tween
của từng item vẫn chạy ngay.

**Nâng từ 0.6.0**: chép đè folder module. List nào đang đặt Delay sẽ bắt đầu chờ đúng Delay (trước đây bị bỏ qua).

- `UIMotionLayoutTransition`: tween của từng item chạy sau Delay của component (cả lúc xem thử trong Editor).
- List bật lúc chưa có item: item game dựng trong 3 frame đầu tính vào lần hiện này — ẩn ngay trước khi vẽ, chờ Delay rồi hiện
  lần lượt theo kiểu hiện của List; item tới muộn hơn vẫn đi đường "item thêm vào" như cũ. Quy chuẩn mục 4, đoạn "List và Delay".
- `UIMotionShowHide`: thuộc tính `Delay` (đặt từ code / test) và `BuildDelay` (protected) cho lớp con tự chạy tween riêng.
- Test Play mode: list dựng item sau khi bật chờ đúng Delay rồi mới hiện, item về đúng chỗ layout.

## 0.6.0 — 2026-10-22

Theme cho Profile. Preset cũ chia theo thể loại game (Action, Midcore, Puzzle, Cozy) và Team; tông cảm xúc thì chưa có, và
Profile chỉ đổi được con số (nhanh / chậm, nảy nhiều / ít), không đổi được kiểu motion (popup pop nảy hay pop mềm), vì kiểu
nằm ở RoleMap và mỗi project chỉ có một RoleMap. Bản này cho một Profile mang trọn một theme.

**Nâng từ 0.5**: chép đè folder module như thường lệ. Profile cũ không đổi gì (Squash = 0, không có kiểu theo role). Muốn
dùng theme: Tools/UI Motion/Tạo asset mẫu sinh thêm `UIMotionProfile_Casual / Funny / Serious`, hoặc trên Profile đang dùng
chọn preset rồi bấm Áp preset.

- **Preset theme mới** (cuối `UIMotionGenre`): **Casual** nảy vừa, dễ chịu (Overshoot 1.4, nhấn 0.93); **Funny** lố, nảy đàn
  hồi (ease Show OutElastic, rơi OutBounce, pop 0.42 s, squash 0.35, popup pop nảy, toast rơi xuống); **Serious** gọn, không
  vượt đích (Overshoot 1.0, punch 0.03, ease OutQuart). Số cụ thể: quy chuẩn mục 2.1.
- **Kiểu hiện / ẩn theo role trong Profile** (tab "Kiểu theo role"): thứ tự ưu tiên là dropdown trên component → theme (Profile)
  → RoleMap. API `TryGetRoleShow`, `TryGetRoleHide`, `SetRoleOverride`, `UIMotion.ShowFor / HideFor`. Áp preset là thay cả
  danh sách này.
- **Squash & stretch** (tham số mới cuối `UIMotionParam`: `Squash`, 0 → 1, không trục nào kéo, mặc định 0): pop bắt đầu dáng
  cao hơn rộng, nhấn bẹt ra ngang, punch giãn dọc. Squash 0 thì scale đều như mọi bản trước. Hằng số `SquashPopRatio`,
  `SquashPressRatio` trong `UIMotionDefaults`.
- Role Sandbox: hàng nút profile thành Team / Casual / Funny / Serious (cả trang Screen giả lẫn Bảng role); ô Bảng role ghi
  kiểu hiện / ẩn đã tính theme.
- Test: số / ease / kiểu theo role của từng theme, preset cũ không đổi, thứ tự ưu tiên component → theme → RoleMap; Play mode:
  squash của pop / nhấn / punch, ngắt giữa chừng về đúng scale nghỉ, reduce motion không squash; Bảng role đổi kiểu theo theme.

## 0.5.0 — 2026-10-09

Chung sống với code game. Một game đã áp module 0.4.1 báo 13 lỗi qua QA (component ép lại giá trị game đặt, chồng tween lên
tween của game, nuốt click, AutoBind cấp phát mỗi nhịp). Bản này sửa theo luật chung, không theo riêng game đó: mọi
component chỉ trả về thứ chính nó đổi, không nhận giá trị giữa chừng làm gốc, nhường kênh game đang tween (quy chuẩn mục 6,
luật 5 và 20–24).

**Nâng từ 0.4**: chép đè folder module như thường lệ. Settings đã có giữ giá trị cũ: nên tắt **Gắn khi save prefab** và phạm
vi **Timer** (mặc định mới, mục 2.3) trừ khi project cố ý dùng.

### Nhận ra tween của game
- Mọi id tween của module là một lớp riêng; `UIMotion.HasForeignTweenOn(target)` = target đang có tween không phải của module,
  `UIMotion.HasFeedbackOn(target)` = feedback của module đang chạy, `UIMotion.Own(tween)` đánh dấu tween của component. Template
  của `UIMotion` (Show / Hide, Pulse, Float…) và tween của mọi component đều mang id module.

### Component chỉ trả về thứ chính nó đổi
- **Button**: OnDisable chỉ trả scale khi chính nút đang co / nảy (trước đây luôn ép về scale chụp ở lần nhấn cuối). Code game
  đang tween nút (CTA thở, pop vào) thì không co / punch, vẫn bắn sự kiện.
- **Card**: gốc scale chụp lại mỗi lần thẻ đứng yên (bật, nhấn, đổi chọn), đang tween thì giữ gốc cũ — trước đây chụp một lần
  lúc gắn, AutoBind gắn đúng lúc thẻ đang pop vào là thẻ kẹt nhỏ. Nhớ trạng thái "đang phóng vì chọn"; OnEnable chỉ đặt scale
  khi lệch với trạng thái chọn; OnDisable hoàn tất tween chọn thay vì ép scale.
- **Icon**: bỏ trả scale / góc / alpha chụp lúc OnEnable; chụp nghỉ ngay trước mỗi lần đổi ảnh; tắt giữa lúc đổi ảnh thì nhảy
  tới cuối; Xoay đều chỉ trả góc khi chính nó xoay. Game đang tween icon thì không chạy motion đổi ảnh.
- **Slider**: tween đuổi xong vẽ đúng giá trị đích một lần (trước đây fill dừng ở khung đuổi cuối, thiếu một đoạn); handle chỉ
  trả scale khi module đang nhấn / nảy.
- **InputField**: chỉ trả scale khi đang nâng / tween nâng / rung lỗi; chụp scale nghỉ ngay trước mỗi lần nâng.
- **ShowHide** (Panel, Backdrop, List, Toast, Sheet, Tooltip, Badge): ghi interactable / blocksRaycasts của CanvasGroup lúc
  nghỉ, trả đúng giá trị đó khi hiện, hiện lại, tắt giữa chừng (trước đây ép bật — lớp game cố ý cho chạm xuyên thành lớp
  chặn). Nhóm module tự thêm, nhóm alpha 0 trong prefab vẫn bật. Code game đang tween chính object thì hiện / ẩn ngay, không chồng.
- **List**: tắt giữa chừng / bỏ item thì item về đúng scale / alpha / cờ chạm trước khi module đụng vào (trước đây ép 1 / bật).
  Layout lồng (cha có LayoutGroup / ContentSizeFitter, item có LayoutGroup) thì item hiện / ẩn bằng scale + alpha và không
  trượt về chỗ; hết motion thì báo LayoutGroup xếp lại thay vì ghi vị trí đọc lúc đầu (thẻ chồng nhau trong Grid lồng Vertical).
- **Timer**, **Badge**, **Counter**: không punch khi game đang tween object; Timer không đổi màu khi game đang tween màu chữ.

### Số đếm
- **Counter** chỉ ghi chữ ở LateUpdate, sau khi đã đọc chữ code vừa gán: code tự tween số (ghi mỗi frame) không còn bị tween của
  Counter ghi đè rồi kẹt số cũ. Đang đếm mà số mới cùng chiều thì chỉ đổi đích (đếm tiếp trong nửa thời lượng), không punch /
  flash / sfx lại mỗi frame.
- **`UIMotion.Flash`** nhường khi Graphic đang có tween màu của game (trả null): trước đây nhận màu giữa chừng (đỏ) làm màu gốc
  và trả về đỏ.

### Nhấn và click
- Họ nút không gắn lên **lớp hứng chạm phủ màn** (nền dim, rect phủ ≥ 90 % canvas — `UIMotionRoleResolver.IsScreenCatcher`);
  Button kiểm lại lúc nhấn. Trước đây giữ tay ngoài popup làm lớp tối co lại, lộ mép màn.
- **`UIMotionHitArea`** (mới): nút đang co nới `Graphic.raycastPadding` đúng bằng phần co (tính pivot), nhả / thoát / tắt trả
  padding cũ — nhấn sát mép (~10 %) không còn mất click.
- **`UIMotionClickPass`** (mới): Backdrop (chạm-để-đóng tắt) và Toast (chạm-để-tắt tắt) chuyển click lên handler cha — trước
  đây hai component này nuốt click của nút bọc ngoài / lớp "chạm để tiếp tục".

### Luật gắn
- Luật component có cờ mới **Sở hữu node tham chiếu** (`ownReferenced` trong `componentRules` của file luật riêng): object mà
  class đó tham chiếu qua field serialize (GameObject, Component, mảng / List) không được gắn motion — game hay điều khiển chữ
  số, icon, chấm đỏ con qua `[SerializeField]`. Skill `ui-motion`: `check-rules` nhận khoá mới.
- AutoBind (luật lúc chạy, `Options.Runtime`): popup / tooltip nhúng chỉ nhận theo nền dim riêng, không theo "đang tắt"; icon
  chỉ theo tên avatar, không theo "sprite trống" — hai điều kiện đó đúng lúc quét prefab nhưng lúc chạy tuỳ thời điểm, mỗi lần
  chơi gắn một khác.
- Mặc định Settings: **Gắn khi save prefab tắt**, **Timer tắt**.

### Hiệu năng AutoBind
- `UIMotionCanvasRoots` (mới): danh sách canvas gốc chỉ tìm lại khi scene nạp / gỡ, số object gốc đổi, cây gốc chứa canvas màn
  hình đổi, và 5 s một lượt dự phòng — không còn `FindObjectsByType<Canvas>` mỗi 0,5 s.
- `UIMotionBinder.Options.ResolveCache`: role đã suy theo instance id; quét lại một canvas không suy lại (đọc tên, component)
  mọi object chỉ để lấy ngữ cảnh. Delegate `ShouldVisit` tạo một lần. Nhịp bình thường không cấp phát.

### Test
- `UIMotionCoexistTests`: luật gắn (lớp phủ màn, `ownReferenced`, luật lúc chạy, cache role, id tween) và Play mode (Counter
  theo tween của game, Card / Button / Icon giữ giá trị game đặt, Button nhường tween của game và lớp phủ màn, vùng chạm khi
  co, Slider khung cuối, Panel chạm xuyên, Backdrop trả click, Flash nhường, List trả item, canvas gốc không tìm lại khi đứng yên).

## 0.4.1 — 2026-09-30

Skill `ui-motion` mang theo bản chép tài liệu của module trong `docs/` (quy chuẩn, README, CHANGELOG, `Samples/`). Trước
đây quy chuẩn chỉ có trong folder module: skill cài một mình (Feature Hub, `~/.claude/skills`) ở project chưa có module
không có gì để đọc và dừng lại. Luật, code module không đổi (chỉ số bản).

- Skill đọc quy chuẩn theo thứ tự: `Docs` của module trong project (đúng bản module của project), rồi `<skill>/docs/`
  (cùng bản với skill), không có thì dừng và báo user. Mẫu sink sfx cũng lấy được từ `<skill>/docs/Samples/`.
- `docs/` là bản chép, không sửa tay: repo phát triển module chép và kiểm bằng `Docs/tools/sync_skill_docs.mjs`
  (`--check` trước khi commit, cài skill, đẩy lên Feature Hub).
- `selftest` của skill không còn để lại folder tạm `uimotion-selftest-*` sau mỗi lần chạy (thoát bằng `process.exitCode`,
  nên phần dọn trong `finally` được chạy).

## 0.4.0 — 2026-09-28

Dùng chung cho mọi project: module và quy chuẩn chỉ chứa luật chung; điều riêng của từng project nằm trong file của project
đó. 191 test (EditMode + Play mode) xanh trên Unity 6000.3.16f1 (bản chép của project phát triển module).

**Chép bản này vào project đã có module 0.3**: trong Unity bấm **Tools/UI Motion/Dời asset của project ra khỏi folder module**
TRƯỚC khi thay folder (asset nằm trong folder module sẽ mất khi chép đè), xoá folder stub Odin riêng bản cũ dặn chép kèm
(stub đã vào module), rồi RoleMap → **Cập nhật theo bản module mới** → **Áp luật riêng của project**.

### Luật riêng của project
- File mới `ProjectSettings/UIMotionProject.json`: class tự có motion (`componentRules`, `componentRulesRemove`), keyword
  (`keywords.add` với `before`, `keywords.remove`), từ nhận prefab item / khuôn (`prefabWords`), folder quét, chuỗi loại
  trừ, sink sfx (`settings`), folder dữ liệu (`dataFolder`). Đọc bằng parser riêng: báo lỗi kèm dòng / cột, cảnh báo khoá lạ.
- **Tools/UI Motion/Áp luật riêng của project** (+ nút trên Inspector RoleMap, batch `UIMotionBatch.ApplyProjectRulesBatch`,
  `-uimotionProjectRules <file>`): áp idempotent, có Undo, Console liệt kê thay đổi. Luật component của project đứng trên
  bảng mặc định. RoleMap nhớ dấu file đã áp; file đổi mà chưa áp thì Inspector và Console nhắc.
- **Tools/UI Motion/Tạo file luật riêng mẫu**.
- Ghi chú của project `ProjectSettings/UIMotionProject.md` (skill sinh; module không đọc).

### Bảng mặc định không còn class của project nào
- Bỏ 4 dòng Component mặc định là class của một project cũ (screen controller, list animator, nút, chấm đỏ). Cập nhật RoleMap
  KHÔNG bỏ dòng nào: project đang có các dòng đó vẫn giữ, coi như luật riêng.
- Ghi chú dòng Role mặc định, comment, test không nhắc project nào. Test đổi tên (`Retrofit_NoFalsePositives`,
  `Retrofit_Phase5Rules`, `Keywords_MatchRealObjectNames`…), số giữ nguyên. Test mới: bảng mặc định chỉ có kiểu của module /
  Unity / TMP / DOTween.
- Từ nhận prefab item (`item, cell, slot, row, entry, element, card`) và prefab khuôn (`template, layout, tpl`) chuyển từ code
  vào RoleMap (field mới, asset cũ tự nhận mặc định), sửa được trong tab Keyword hoặc file luật riêng.
- Settings mới: folder quét mặc định `Assets` (trước là folder theo bố cục của một project); chuỗi loại trừ mặc định bỏ tên
  folder riêng, thêm /Sample/, /Demo/, /Demos/, /Examples/.
- Profile Team: số giữ nguyên, mô tả là cảm giác chuẩn của module (quy chuẩn 2.1).

### Asset của project ra khỏi folder module
- RoleMap, Settings, Profile tạo trong folder dữ liệu của project: folder asset đang có, không thì `dataFolder` của file luật,
  không thì `Assets/Resources/UIMotion` (`UIMotionDefaults.DefaultDataFolder`). Module tìm asset theo kiểu, không theo đường dẫn
  cứng.
- **Tools/UI Motion/Dời asset của project ra khỏi folder module** (+ nút trên Inspector RoleMap / Settings, batch
  `UIMotionBatch.MoveDataOutOfModuleBatch`): MoveAsset giữ GUID, bỏ folder Resources rỗng. Mở Editor mà asset còn trong module
  thì Console nhắc.
- `UIMotionBatch.SetupBatch` áp file luật riêng nếu có. Báo cáo quét ghi folder quét và trạng thái luật riêng.

### Một folder là đủ
- Stub Odin (`OdinStubs/`) nằm trong module, tự tắt khi có Odin. Bộ stub cũ ở folder riêng có tham chiếu cứng tới class của
  một project nên không chép được sang project khác; editor fallback cho class của project giờ đặt trong code của project.
- Mẫu sink sfx chung `Docs/Samples/UIMotionSfxSink.cs.txt` (thay mẫu viết cho một project).
- `UIMotion_Plan.md` (lộ trình, nhật ký pilot) không còn đi kèm module: là tài liệu của project phát triển module.

### Skill `ui-motion` (folder `Skill~/ui-motion`, Unity bỏ qua)
- SKILL.md dùng cho mọi project: luật lấy từ quy chuẩn của module, điều riêng lấy từ file của project, không dùng trí nhớ
  về project khác.
- `scripts/uimotion.mjs` (Node 18+, không cần cài gì): `survey` khảo sát project chỉ bằng đọc file (class tự có motion,
  class bấm được, badge, audio manager + enum / hằng tên tiếng, chỗ đóng screen, list pool, folder UI, thói quen đặt tên,
  bẫy môi trường); `init` sinh file luật (chỉ ứng viên độ tin cao) + ghi chú (mục cần xác nhận); `check-rules`;
  `install-module` (dời asset cũ ra trước khi thay folder); `install-skill` (cài vào `~/.claude/skills`); `selftest` trên
  project giả.
- Reference: file riêng của project, đưa module vào project, đọc khảo sát, sink sfx, chạy batch.
- Evals trên project giả, không dùng dữ liệu của project thật.

## 0.3.0 — 2026-09-25

Phase 4 → 6: pilot trên bản chép một project cũ, đủ component cho mọi role, Role Sandbox có bảng role. Test chạy xanh trên
Unity 6000.3.16f1; bộ test module chạy được cả trong project pilot (6000.2.6f2, Odin).

**Chép bản này vào project đã có module 0.2**: mở RoleMap, bấm **Cập nhật theo bản module mới** (hoặc menu
Tools/UI Motion/Cập nhật RoleMap theo bản module mới). Phần đã chỉnh tay giữ nguyên.

### Phase 4 — pilot project cũ (379 prefab UI)
Luật gắn rút ra từ pilot:
- **Họ nút chỉ gắn lên object TỰ bấm được.** Gắn lên phần hình con (btn_rim, btn_shadow…) giành mất pointer, OnClick của nút cha không chạy.
- Prefab **Variant** được quét; gốc variant nhận component dạng added-component override, phần thừa kế gắn ở prefab gốc.
- Prefab **dùng chung** (lồng trong prefab khác, làm gốc variant, tên chứa template / layout / tpl) không gắn hiện / ẩn cấp screen.
- Prefab **item** (tên chứa item, cell, slot, row, entry, element, card) coi như nằm trong list (list pool tái dùng item): không gắn Counter / Icon / Badge / Slider.
- Screen / Popup / Sheet / Toast / Tooltip không phải gốc chỉ gắn khi là lớp phủ thật (tắt sẵn trong prefab hoặc có nền dim riêng). Backdrop chỉ gắn khi cha là screen.
- List chỉ gắn khi có ScrollRect / LayoutGroup và không nằm trong item; list suy theo cấu trúc cần item cùng tên hoặc 3 item cùng bộ component. Screen suy theo cấu trúc phải có nút hoặc chữ bên trong.
- Counter chờ 0,25 s sau khi bật (screen nạp số lúc mở không bị đếm từ 0) và không gắn trong badge.
- Keyword: notification / notify → Badge (trước là Toast); bỏ price (Counter) và dot (Badge); thêm fullscreen → Decoration; nhóm Badge đứng trước Counter / Timer, Spinner trước Icon. Button có keyword card / tab đổi thành Card / Tab.
- **Prefab hỏng** (script mất, script còn file nhưng không còn class, prefab lồng / gốc variant mất): Unity không cho lưu, nên tool báo "Prefab hỏng" trong báo cáo và bỏ qua; gate đánh dấu không sửa bằng nút được. Prefab lưu lỗi trong phiên cũng được nhớ là hỏng.
- UIEffect và UI Extensions thành **tuỳ chọn** (define `UIMOTION_UIEFFECT`, `UIMOTION_UIEXTENSIONS` tự bật). Thiếu package thì chỉ mất `MorphSquircle` / `Dissolve` và sandbox cũ; module vẫn compile.
- Batch `UIMotionBatch.ScanReportBatch` (`-uimotionReport <file.md>`) ghi báo cáo quét + gate dạng Markdown và TSV để đọc trước khi gắn.
- Mẫu sink sfx cho project có audio manager riêng (0.4.0 thay bằng mẫu chung `Docs/Samples/UIMotionSfxSink.cs.txt`).

### Phase 5 — component cho mọi role
- `UIMotionToggle`: nhấn, dấu check pop, knob trượt + nền đổi màu (gán trong Inspector).
- `UIMotionTabs` (trên thanh tab): indicator trượt tới tab chọn, tab vừa chọn nảy, nội dung tab trượt vào theo hướng đổi tab. Tab là Toggle hay Button đều được.
- `UIMotionCard`: nổi lên khi được chọn (Toggle), `Flip()` lật đổi mặt trước / sau.
- `UIMotionDropdown`: danh sách mở giãn dọc + item lần lượt, đóng co lại (Dropdown và TMP_Dropdown).
- `UIMotionSlider`: code đổi giá trị thì thanh đuổi theo (giá trị thật không đổi), handle nhún khi kéo, tick khi qua bước.
- `UIMotionScrollbar`: hiện khi cuộn, mờ khi nghỉ.
- `UIMotionSheet` (Panel role Sheet): tuỳ chọn kéo xuống để đóng.
- `UIMotionToast`: trượt vào / ra; tuỳ chọn tự ẩn sau thời gian giữ, chờ lượt (một cái một lúc), chạm để tắt.
- `UIMotionTooltip`: mọc ra từ phía nút neo, tuỳ chọn giữ trong màn hình.
- `UIMotionBadge`: pop khi hiện, punch khi số tăng, tuỳ chọn ẩn khi về 0.
- `UIMotionTimer`: còn ≤ 10 s thì nhịp + đổi màu + sfx low mỗi giây; về 0 bắn complete; cộng giờ thì thoát.
- `UIMotionIcon`: code đổi sprite là tự Pop / Flip / Fade; loop Spin / Pulse / Float; đổi dồn dập (ảnh động bằng code) thì tự thôi.
- `UIMotionSpinner`: xoay liên tục hoặc theo nấc; reduce motion thì thở alpha.
- `UIMotionDecoration`: loop Float / Pulse / Spin / Glow / Sway, lệch pha ngẫu nhiên.
- `UIMotionTitle`: chữ hiện lần lượt (Text và TMP), sóng / nhảy, `Replay()`.
- `UIMotionInputField`: chọn ô thì nổi nhẹ + gạch chân, `ShowError()` rung + đỏ.
- `UIMotionScreenFx`: `Shake` / `Flash` / `Hit` / `Crit` toàn màn, gọi qua `UIMotionScreenFx.Main`.
- `UIMotionFlyTo`: coin bay theo đường cong về đích, mỗi đồng tới bắn `OnArrive` + sfx `ui.counter.arrive`.
- `UIMotionRecipes`: `OpenChest`, `LevelUp`, `PurchaseSuccess`, `Error` — chuỗi dùng lại motion của từng role.
- Sự kiện mới cuối `UIMotionEvent`: Focus, Arrive. Tham số mới cuối `UIMotionParam`: SpinPeriod, FlyDuration, FlyStagger, FlyArc (Profile tự suy ra).
- Binder gắn các component trên theo role; phạm vi mới trong Settings: Slider, Badge, Timer, Icon, Ô nhập, Loading (bật sẵn); Scrollbar, Tiêu đề, Trang trí (tắt sẵn — bật là screen cũ đổi cảm giác).
- Gate: M-5 đòi đúng component (UIMotionToggle / Tabs / Card / Dropdown), Sheet / Toast / Tooltip tính vào M-1; rule mới **M-12** (slider, badge, timer, icon, ô nhập, loading… có motion, theo phạm vi trong Settings); M-8 tính cả loop của Spinner / Decoration / Icon / Title.
- Nút thử trong Play mode trên Inspector (Card lật, ScreenFx, InputField báo lỗi, FlyTo bay, Title chạy lại).
- Mỗi component có test chạy thật trong Play mode: kịch bản chính, ngắt giữa chừng, reduce motion.

### Phase 6 — hoàn thiện
- **Role Sandbox** có 2 trang, chuyển bằng thanh tab trên cùng (chính là UIMotionTabs): *Screen giả* như cũ, và **Bảng role**: 32 ô, mỗi role một ô có vật mẫu thật, dòng RoleMap đang dùng (đọc lại liên tục — sửa RoleMap lúc Play là ô đổi theo) và nút Hiện / Ẩn / Thử nối bằng OnClick. Có cả FlyTo, Recipes, None, Chưa rõ.
- RoleMap nhớ bản module đã gộp (`DefaultsVersion`). Có nút **Cập nhật theo bản module mới** trên Inspector, menu cùng tên, batch `UIMotionBatch.UpgradeRoleMapBatch`. Mở Editor mà RoleMap cũ thì Console nhắc một lần mỗi phiên. Cập nhật thêm role / sự kiện sfx / luật / keyword còn thiếu, không đụng clip, kiểu hiện / ẩn, feedback, keyword riêng.
- Cửa sổ Quét hiện đủ các phạm vi gắn.
- Test Play mode chờ theo frame thật của game (`Time.frameCount`), không tin một lần `yield null`. Game giới hạn FPS (đặt `targetFrameRate`) thì một lần yield có thể chưa qua frame nào.

### Tương thích
- Không đổi field / số enum đã lưu. Enum, `UIMotionParam`, `UIMotionBindKind` chỉ thêm ở cuối.
- Project cũ chép module mới: Settings giữ nguyên; phạm vi mới lấy mặc định; RoleMap cần bấm Cập nhật (xem trên).
- Keyword "price" không còn là Counter: label giá tiền tĩnh không bị gắn đếm. Project nào muốn giá tiền đếm thì thêm lại keyword.

## 0.2.0 — 2026-09-25

Phase 0 → 3. 102 test (EditMode + Play mode) chạy xanh trên Unity 6000.3.16f1.

### Phase 0 — nền và feeling
- **Profile Team** (preset mới, mặc định cả game): số calibrate trên UI của một project đang chạy — screen mở 0.3 s scale 0.8 → 1 OutExpo, đóng 0.2 s InQuad; PopIn từ 0 OutBack, slide 240 px 0.29 s OutCubic, stagger 0.06 s, rơi nảy, nổi lên + fade + pop; nhấn 0.9, nhả 0.2 s. Áp preset giờ thay cả 5 trục lẫn danh sách ghi đè.
- Template mới: `PopSoftIn/Out`, `ZoomIn/Out`, `DropIn/Out`, `RiseIn/Out`; cửa chung `UIMotion.Show(kind…)` / `UIMotion.Hide(kind…)` / `ReverseOf`; `UIMotion.SetActiveAnimated(go, active)`.
- Tham số mới cuối `UIMotionParam`: SoftPopFromScale, ZoomFromScale, DropDistance, DropDuration, RiseDistance, RiseFromScale. Ease slot mới: ShowSoft, HideSoft, Drop.
- **Role**: enum `UIRole` (30 role, số cố định), component `UIMotionRole` (gắn tay, None phải có lý do, bỏ qua cả nhánh).
- **UIMotionRoleMap**: bảng Role (hiện / ẩn / feedback / loop / sfx theo sự kiện), bảng Component (component nào báo role gì, cái nào đã tự có motion), bảng Keyword (seed từ tên object thật của project UI cũ). Inspector 3 tab, ô gõ thử tên.
- **UIMotionSettings**: phạm vi tự gắn, folder quét, gate, reduce motion, hệ số tốc độ, âm thanh.
- **Sfx**: hub `UIMotionFeedback` (key `ui.<role>.<event>`), player kèm sẵn `UIMotionSfxPlayer` (kéo clip vào RoleMap là kêu), sink riêng qua `IUIMotionSfxSink`.
- TextMeshPro: overload `CountUp`, `AnimateNumber`, `Typewriter` (dùng maxVisibleCharacters), `SwapText`, `PopText`, `DamageText`. Define `UIMOTION_TMP` / `UIMOTION_UNITASK` tự bật theo package (`UIMotionDefineBootstrap`).
- Xem thử trong Scene View không cần Play (`UIMotionEditorPreview`), cả nút Play của `UIMotionPlayer`.

### Phase 1 — component lõi
- `UIMotionPanel` (screen, popup, panel, sheet, toast): tự hiện khi bật, `Hide()` ẩn xong mới tắt, ngắt giữa chừng được, khoá bấm khi đang đóng, khung popup (Content) + nền dim (Backdrop) chạy cùng, cảnh báo một lần khi bị SetActive(false) thẳng.
- `UIMotionBackdrop`: fade tới alpha đặt trên Image, tuỳ chọn chạm nền để đóng.
- `UIMotionButton`: tự bắt pointer (không cần Button), nhấn theo scale nghỉ thật, nút khoá không nhún, sfx press / click.
- `UIMotionCounter`: code cũ gán `text = "1,500"` là tự đếm từ số đang hiện, giữ định dạng (`$1,250`, `x5`, `80/100`, `1.2K`), punch khi tăng. Text và TMP.
- `UIMotionLayoutTransition` (List): hiện lần lượt, item thêm vào tự pop đúng chỗ layout, item còn lại trượt về chỗ khi thêm / bớt, `RemoveItem`.
- Game Destroy object giữa lúc motion chạy (dọn list để dựng lại, huỷ screen, counter đang flash): tween của `UIMotion.Show` / `Hide` và feedback (punch, shake, nudge, press, flash) tự dừng theo object, DOTween không báo lỗi. Counter hoàn tất punch / flash khi bị tắt. API mới `UIMotion.CompleteFlash(graphic)`.
- Scene **Role Sandbox** (`Tools/UI Motion/Dựng scene Role Sandbox`): screen giả nối bằng OnClick, không code.

### Phase 2 — tự gắn
- `UIMotionRoleResolver`: suy role theo thứ tự gắn tay → component → keyword → cấu trúc (gốc screen kéo giãn, nền dim con đầu, LayoutGroup nhiều item giống nhau).
- `UIMotionBinder`: lập / gắn component còn thiếu; không gắn chồng lên motion sẵn có (class tự có motion của project, Animator…); không đụng object của prefab lồng; không tự gắn Counter trong list (item tái dùng).
- **Tools/UI Motion/Quét và gắn motion…**: quét không đổi gì → tick → gắn; gỡ những gì tool đã gắn.
- Save prefab trong Prefab Mode là tự gắn (Ctrl+Z được).
- `UIMotionAutoBind`: lưới an toàn lúc chạy cho screen chưa quét / sinh lúc chạy (component không lưu vào prefab).
- Interop cho list animator có sẵn của project: `IUIMotionHideable` để `UIMotion.SetActiveAnimated` chạy ngược xong mới tắt; class của project bắn show / hide qua hub.

### Phase 3 — gate
- `UIMotionLint`: rule M-1 … M-10; vi phạm thiếu component sửa bằng một nút.
- Sổ nợ `ProjectSettings/UIMotionDebt.json` (lý do, người, ngày; quá 30 ngày tô vàng).
- **Tools/UI Motion/Kiểm tra (gate)…**; build gate 3 chế độ (Tắt / Cảnh báo / Chặn build); CLI `UIMotionLint.RunCli` (+ `-uimotionStrict`).

### Tương thích
- Không đổi field / số enum đã lưu trong prefab cũ. Enum chỉ thêm ở cuối.
- `UIMotionDefaults.FallbackResourcePath` đổi sang `UIMotionProfile_Team` (thiếu asset thì dựng Team trong bộ nhớ).
- Class của project nối vào module (`IUIMotionHideable`, hub) phụ thuộc module.
