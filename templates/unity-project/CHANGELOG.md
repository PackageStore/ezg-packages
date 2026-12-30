# Changelog — Unity Project Template

Các thay đổi đáng chú ý của template Unity (`templates/unity-project/`, gồm builder + `DefaultSetup/`) được ghi tại đây.

Định dạng mục: **Added** / **Changed** / **Fixed**, mới nhất ở trên cùng.

## 2026-12-30

**Added** — 9 event CORE của sheet tracking bắn sẵn trong mọi project mới
- `ezg.base.features` + `com.ezg.tracking` 0.4.0 + `com.ezg.iap` 0.3.7: `resource_earn` / `resource_buy` / `resource_spend`, `button_click`,
  `ad_impression` (mọi format), `iap_purchase` (cả mua lỗi) và `feature_unlock` (feature trong CSV `UnlockFeature`) tự bắn, không cần
  cấu hình. `progression` và `tutorial`: game gọi một dòng `CoreTracking`. User property cơ bản đi kèm.
- `/validate-release`: check `tracking.core-events`, cảnh báo khi game chưa gọi `progression` / `tutorial`.

**Changed** — base thôi bắn event ngoài sheet: `purchase_click`, `quit_game`, `ad_click`. Project đã sinh không đổi gì cho tới khi tự
cập nhật các file `_Shared/Analytics`, `RewardsService`, `GameIapHost`… (nâng riêng hai package thì event giữ nguyên như cũ).

**Fixed** — doanh thu quảng cáo -1 (mạng không trả số) không còn bị gửi thành doanh thu âm; `IsTracking = false` chặn cả event CORE.

**Package** — `ezg.base.features` `e5caf38b… → 8b0bd179…` (key `ezg.base.features-8b0bd179.unitypackage`): 25 file code thay, thêm
`ResourceTracker.cs`, bỏ `UserPropertyConfig.cs`; mọi file còn lại giữ nguyên từng byte, GUID giữ nguyên. Các mục `ezg.base.*` cũ trong
Feature Hub không đổi.
- Feature Hub: gói optional `ezg.base.core-tracking` cho project sinh từ 2026-12-11 → 2026-12-30. Gói ghi đè 25 file code của base:
  commit trước, cài xong xem `git diff` và trả lại phần game đã tự sửa.
- Game web / Capacitor: package npm `@ezg/tracking` (`npm/tracking/README.md`) bắn cùng bộ event, cùng tên và tham số.

## 2026-12-29

**Changed** — `/campaign-simple` 1.5.0: mỗi task chỉ chạy test của mình, cả bộ test do controller chạy
- **Test của một task (`tests.perTask=own`)**: phiên build chạy class test của chính task, file test nó sửa và boot smoke. Trước đây
  mỗi task chạy lại cả bộ EditMode + PlayMode 1–3 lần, càng về cuối game càng chậm. Giữ cách cũ:
  `config set tests.perTask=full`.
- **`REGRESS`**: cứ `tests.fullEvery` = 10 task, và trước mỗi CONFORM / PLAN / DONE, controller tự chạy cả bộ test (không tốn phiên
  AI). Test đỏ được chạy lại riêng một lần: qua là flaky, chỉ ghi lại; còn đỏ thì một task sửa regression lên đầu hàng đợi, suite chạy
  lại trước khi round kết thúc. Test vẫn đỏ sau 3 task sửa riêng cho nó thành follow-up của owner và không chặn task khác; riêng boot
  smoke vẫn đỏ thì run dừng (`stuck`). Test đỏ trong cả bộ nhưng chạy riêng lại xanh 3 lần liền cũng thành follow-up.
  **Khác bản trước:** một regression có thể lộ ra muộn tới 10 task, nhưng không qua được round.
- **`campaign-simple.py check`**: phiên build chạy trước khi chạy test; lệnh soát các gate không cần Unity (file test, preflight,
  template, cheat) và in đúng các lệnh test phải chạy, nên lỗi luật không còn tốn thêm một vòng test.
- Class test mà Unity không nạp (sai folder, sai `.asmdef`) bị gate từ chối và nêu tên file, kể cả khi cả bộ test đều xanh.
- Tối đa `tests.playPerTask` = 5 test PlayMode mỗi task (chỉ nhắc, không chặn). Test đỏ chạy lại riêng mà qua thì gate nhận là flaky.
- `blocked: baseline`: controller chạy lại đúng test được nêu tên (không nêu tên thì cả bộ); test đã nằm trong danh sách của owner không
  tính là baseline hỏng.

**Fixed** — commit và phần việc của dev
- **Hook từ chối commit đúng lúc dev commit**: controller từng nhận nhầm commit của dev là của task, báo `done` trong khi code chưa vào
  git. Giờ nó chỉ nhận commit do chính nó tạo.
- **Dev đang merge / rebase / stash pop dở, hoặc HEAD không nằm trên nhánh nào**: commit của task từng nuốt luôn merge đó (mất cha
  thứ hai), nuốt file còn dấu conflict, hoặc nằm ngoài mọi nhánh. Giờ controller chờ dev làm xong (event `COMMIT_WAIT`, tối đa khoảng
  4 giờ), không stage, cất hay trả file nào trong lúc chờ. File còn dấu `<<<<<<<` bị gate từ chối. Run nhớ nhánh của nó: `start` khi
  HEAD không nằm trên nhánh nào thì báo và không chạy.
- **Phiên AI tự commit**: phiên commit dưới tên riêng `campaign-simple session`, commit đó được đưa về cây làm việc để qua gate; commit
  hay pull của dev trong lúc phiên chạy giữ nguyên, nhánh dev chuyển sang không bị dời. Controller bị tắt ngang cũng không để lọt commit
  chưa qua gate.
- **File dev sửa trong lúc controller cất phần việc của task** (kiểm tra baseline, park): giữ bản của dev, không bị ghi đè. Bị tắt ngang
  giữa lúc trả file thì lần chạy sau trả tiếp.
- **Cất phần việc của task không để lại folder rỗng**: Unity từng sinh `.meta` mới (GUID khác) cho folder đó.
- git bị treo: tắt cả process con (hook, LFS) và dọn lock file do chính nó để lại; treo 3 lần liền thì dừng (`stuck`).
- Task park: file mà dev cũng sửa giữ bản của dev và được liệt kê để phiên sửa tự port; phần chưa port không bị quên ở vòng sau; file
  không trả lại được vẫn thuộc về task đó.
- `stop` kết thúc được run đã chết hoặc đang chờ; Editor còn kẹt test của phiên đã dừng thì được khởi động lại; test cha / fixture có
  tham số được nhận đúng class.

**Project đang chạy:** `campaign-simple.py stop`, chờ dừng hẳn, `/update-ai`, **commit bản cập nhật** rồi `start`. Ledger, task, config và
việc đã park từ 1.4.0 dùng tiếp được. Cập nhật `campaign-simple.py` và `skills/campaign-simple` cùng lúc.

## 2026-12-28

**Changed** — `/campaign-simple` 1.4.0: task kẹt tự xử lý, dùng lại mockup đã duyệt, cheat + polish nằm trong bản build
- **Self-heal (`heal.*`)**: thiếu bằng chứng compile / test trong log thì controller tự compile + chạy cả bộ test qua bridge
  Unity rồi mới kết luận; task park được chạy lại từ phần đã làm (tối đa `heal.maxRounds` = 2 lần), rồi lên kế hoạch lại; yêu
  cầu partial 4 lần để riêng cho owner và run đi tiếp; nhiều task park liên tiếp → chờ 1–6 giờ giữa các lần thử. Gate không nới.
  **Khác bản trước:** run không còn dừng `stuck` ở các ca này mà có thể kết thúc `DONE_WITH_OWNER_ITEMS` — phần "set aside"
  trong `GDD-Coverage.md` là phần **chưa làm**. Giữ cách cũ: `config set heal.enabled=false`.
- **Effort theo tier**: XS/S `medium`, M / L và mọi lần thử lại `high` (`execute.smallEffort` / `mediumEffort` / `largeEffort`;
  file config còn `execute.effort` thì giá trị đó vẫn áp cho cả ba). Phiên conformance `medium → high`.
- **Mockup có sẵn (`mockup.source=auto`)**: màn đã có mockup **được duyệt** trong `TechSpec/Mockups/<Feature>/<Screen>` được dùng
  lại nguyên bản, không tốn phiên vẽ. Mockup chưa duyệt / bị sửa sau khi duyệt không bao giờ bị vẽ đè: `doctor` chỉ ra lệnh duyệt,
  màn đó build không mockup cho tới khi duyệt.
- **Cheat (`cheats.enabled`)**: planner chọn 0–5 cheat cho mỗi màn `new-ui`; gate `CHEAT_MISSING` kiểm method `Cheat_*`, nút gọi nó
  và instance `CheatMenu` (thứ ẩn cheat khỏi người chơi). Tự tắt khi project không có feature GameCheat.
- **Polish (`polish.enabled`)**: prompt build mang designer pass (Phase D) + mở màn không khựng (PolishRules §13). `POLISH_MISSING`
  chỉ hỏi một lần mỗi task, không hỏi ở lần thử cuối, không làm park task.
- **Cổng của GDD chỉ owner quyết** (`owner_gate`, ví dụ "chơi thử prototype rồi mới làm tiếp") → `waiting-owner`, không tốn phiên;
  trả lời bằng `gate pass|reject --note "…"`.
- `out_of_scope` / `updated_tests` trong kết quả phiên build: việc của task khác không còn bị tính là làm thiếu, test cũ pin giá trị
  mà GDD của task này thay được sửa có lý do. Decision trong notes mỗi cái một id, không dùng lại id đã bị từ chối.

**Added**
- `campaign-simple.py watchdog install|status|remove` (macOS, launchd): dựng lại controller khi máy khởi động lại hoặc process chết;
  không đụng run đã `stop`, đang `stuck` hay chờ owner. Không tự cài.
- `usageProbeMinutes` (30, cả `/campaign`): lúc chờ usage limit, cứ 30 phút hỏi thử một lần xem limit đã mở sớm chưa.
- Test `test_campaign_simple_controller.py`.

**Fixed**
- `unity-ram-guard.sh` trên macOS đo footprint (cột Memory của Activity Monitor) thay cho `ps rss`: rss bỏ sót trang đã nén, Editor
  giữ 48 GB chỉ hiện 3 GB nên guard không bao giờ chạy. **Ngưỡng vẫn 10 GB** — máy Mac sẽ thấy guard restart Editor thường hơn;
  nâng bằng `BACKLOG_UNITY_RAM_LIMIT_GB`. Linux và Windows không đổi.
- **Mất việc của task**: park chỉ revert file đã lưu được vào ref (trước đây `git add` lỗi, ví dụ thiếu git-lfs, là mất trắng); ref
  park chỉ chứa file của task, không kéo theo file dở dang của dev; một file biến mất trước lúc commit không còn làm task báo
  `done` mà thiếu commit; scene tạm `InitTestScene*` của Test Runner không lọt vào commit; push treo sau commit không làm sập
  controller; phiên conformance chỉ đọc không còn xoá commit / file dev sửa trong lúc nó chạy.
- git hỏng vì máy (`index.lock`, đầy đĩa, git hook mất), lúc stage cho gate hay lúc commit, được thử lại, không tính vào số lần thử
  của task.
- Biến môi trường của test (`CAMPAIGN_*_CMD`, `CAMPAIGN_SLEEP_SCALE`…) không còn lọt vào cửa sổ Terminal mà launcher mở.
- Lệnh shell chỉ nhắc tên file `.cs` (heredoc JSON, `git show`, `grep`) không còn bị tính là sửa code sau lần compile cuối.

- `git pull` hay commit của dev trong lúc một phiên đang chạy không còn bị gộp vào commit của task.
- Editor chết trong mọi phiên của cùng một task (code của task làm treo Editor) → tính lần thử rồi park, không restart mãi;
  hai task liền nhau đều vậy → `stuck` (lỗi máy, không phải lỗi task).
- `blocked: baseline`: controller tạm cất file của task, tự chạy cả bộ test rồi trả lại; chỉ nhận khi project thật sự đỏ mà không có
  phần việc của task.

**Project đang chạy:** nếu run 1.3.1 đang chạy thì `campaign-simple.py stop`, chờ nó dừng hẳn, `/update-ai`, **commit bản cập nhật**
rồi mới `start` (phiên conformance của 1.3.1 trả mọi file đổi trong lúc nó chạy về HEAD, gồm cả `.claude/`). Ledger, task và config
1.3.1 dùng tiếp được, run đang `stuck` chạy tiếp bằng `/campaign-simple`; việc đã park từ 1.3.1 không tự chép lại vì ref cũ lẫn file
của dev: phiên sửa tự port từ ref. Cập nhật `campaign.py`, `campaign-simple.py`, `campaign_simple_ledger.py` và
`skills/campaign-simple` cùng lúc.

## 2026-12-11

**Changed** — Soát license base: bỏ shader trích xuất từ bản build, bỏ media demo của Facebook SDK, thêm `THIRD_PARTY_NOTICES.md`
- `ezg.base.visuals` `7c8f4111… → 78722750…` (key `ezg.base.visuals-78722750.unitypackage`): bỏ thư mục
  `Assets/_Project/Visual/ArtAsset/Shader/` (12 entry: thư mục + 11 shader). 9 shader mang dấu `//DummyShaderTextExporter` của
  tool trích asset → lấy ra từ một bản build, không rõ quyền dùng. Không prefab / material / scene / code nào trỏ tới (quét GUID
  trong `ezg.base.visuals`, `ezg.base.features`, Facebook / AppLovin / Play Games, không có `Shader.Find` theo tên); shader thật
  cùng tên vẫn có ở `com.ezg.tmp-essentials` và `Shared/Shaders/`. 708 entry còn lại giữ nguyên byte + thứ tự, GUID giữ nguyên.
- **Feature Hub (`asset-catalog.json`), ngoại lệ của lệ "giữ nguyên `ezg.base.*`":** mục `ezg.base.visuals` vẫn là snapshot cũ
  nhưng bỏ cùng 12 entry đó: `9b770f7a… → 3140aa02…` (key `ezg.base.visuals-3140aa02.unitypackage`, 708 entry còn lại trùng byte
  với snapshot cũ) — để Feature Hub không phát shader trích xuất nữa. Project từng cài gói này qua Feature Hub sẽ thấy
  **"Có bản mới"**: **đừng bấm cập nhật** (import lại snapshot cũ đè file base đang có, và import không xoá được shader) — xoá tay
  như dưới. Các mục `ezg.base.*` khác giữ nguyên.
- Rule base `third-party.md` thêm dòng **Licenses**: thêm / bỏ asset, package, font, SFX, SDK bên thứ ba → cập nhật
  `THIRD_PARTY_NOTICES.md` (chưa có thì tạo); license chưa rõ / chưa chứng minh đã mua → ghi vào Open items. Đi qua AI catalog
  (`/update-ai`) tới project đang chạy.
- `removePaths` thêm `Assets/StreamingAssets`: lúc builder vừa giải nén SDK, thư mục này chỉ chứa `meta.mp4` + `meta-logo.png`
  (logo Meta) mà `facebook-unity-sdk-18.0.0` dùng cho scene mẫu — scene mẫu đã bị bỏ qua `Assets/FacebookSDK/Examples`, nhưng
  mọi thứ trong `StreamingAssets` đều vào build. Gói Facebook SDK giữ nguyên byte. Firebase / AssetBundle tự tạo lại thư mục khi cần.
- `DefaultSetup/THIRD_PARTY_NOTICES.md` (mới, copy vào gốc project): kê thành phần bên thứ ba nằm thẳng trong `Assets/` và
  package git (license, copyright, đường dẫn), font OFL, art Asset Store, nguyên văn MIT + OFL, và mục **Open items** còn chặn
  trạng thái "sạch license": chưa xác nhận hoá đơn Layer Lab + Epic Toon FX, 3 nguồn chưa rõ (Simple Toon, MissingReferencesHunter,
  3 SFX), điều khoản ghi công của `com.anklebreaker.unity-mcp`, Commons Clause của `com.olegknyazev.softmask`, thư viện native
  rlottie vào build Android/iOS (cần credit FreeType), license theo đầu người.
- **Project đang chạy:** xoá `Assets/_Project/Visual/ArtAsset/Shader/` (+ `Shader.meta`) và `Assets/StreamingAssets/meta.mp4`,
  `meta-logo.png` (+ `.meta`; xoá cả `StreamingAssets` nếu thư mục trống), copy `THIRD_PARTY_NOTICES.md` về gốc repo rồi sửa theo game.
- Kiểm: trên project dựng từ template hôm nay (Unity 6000.3.16f1), trước / sau khi xoá: 0 lỗi compile, 0 lỗi console, 0 missing
  reference (quét toàn bộ Assets), 29/29 material còn shader, `TextMeshPro/*` và `UI/Additive` vẫn resolve. Gói mới so với gói cũ:
  đúng 12 entry bị bỏ, phần còn lại trùng byte. Chưa chạy lại cả builder từ đầu.

**Changed** — Base sạch: bỏ Odin Inspector, DOTween Pro, Ultimate Editor Enhancer khỏi project mới
- `unity-template.json` bỏ `DOTweenPro_1.0.381_core_1.2.825`, `Odin Inspector 4.0.1.3`, `Ultimate Editor Enhancer`; thêm
  `DOTween_1.2.825.unitypackage` (DOTween free, Artistic License: đúng 25 entry `Plugins/Demigiant` + `DOTween/` tách từ gói Pro cũ,
  byte giữ nguyên). Cả ba gói bỏ đi là asset trả phí tính license theo từng người dùng; Odin chỉ còn dùng làm attribute
  Inspector, không serialize gì.
- `ezg.base.features` `1d7c9115… → e5caf38b…` (key `ezg.base.features-e5caf38b.unitypackage`): 48 script bỏ attribute Odin,
  thay bằng attribute có sẵn của Unity (`[Title]`→`[Header]`, `[TabGroup]`→`[Header]` ở field đầu mỗi tab, `[Button]`→
  `[ContextMenu]`, `[MinValue]`→`[Min]`, bỏ `[Required]` / `[ShowIf]` / `[HideIf]` / `[LabelText]`); thêm
  `_Shared/UI/TweenAnimation/` (`TweenAnimation` + `TweenVisualManager` thay `DOTweenAnimation` / `DOTweenVisualManager` của
  Pro — cùng tên field, cùng method `DOPlay…/DORestart/DOKill`, chỉ cần DOTween free) và `Editor/Shared/TweenAnimationMigrator.cs`
  (menu `Tools/EZG/Migrate DOTween Pro → TweenAnimation`); 18 prefab dùng tween Pro (`button_template`, `LoadingGroup`,
  `text_TapToContinue`… + override của `screen_settings`) đổi sang script mới, giữ fileID nên 22 UnityEvent + mọi tham chiếu giữ
  nguyên; `Ezg.Features.asmdef` bỏ `DOTweenPro.Scripts`; `HomeScene.unity` bỏ object ẩn `SceneReferences` của UEE.
  `ezg.base.visuals` `94392710… → 7c8f4111…`: 9 file (7 prefab template + 2 script VFX bỏ Odin) theo cùng thay đổi. Mọi entry khác giữ
  nguyên byte, GUID giữ nguyên; mục `ezg.base.*` trong `asset-catalog.json` cố ý giữ bản cũ như các lần trước.
- `I2_TextAnimation` → key `I2_TextAnimation-b0d2e754.unitypackage`: thêm `LICENSE.md` (EULA Asset Store, Inter Illusion);
  vẫn là gói mặc định vì `com.ezg.animation-sequencer` dùng nó.
- `DefaultSetup/ProjectSettings`: define iOS bỏ `UEE` + 10 define `ODIN_*` (còn `DOTWEEN_ENABLED;DOTWEEN`). `DefaultSetup/.gitignore`
  bỏ 3 dòng setting của UEE. Hướng dẫn AI (CLAUDE.md, rule `third-party`, `code-reviewer`, `feature-cheat`, `refactor-ui`,
  `ui-designer-pass`, `new-package-guide`…) dạy attribute Unity + `TweenAnimation`, không còn dặn dùng Odin / `DOTweenAnimation`.
- **Project đang chạy:** Feature Hub, tab Unity Packages → `ezg.base.tween-animation` (optional): cài → chạy menu
  `Tools/EZG/Migrate DOTween Pro → TweenAnimation` → sửa code còn gọi `DOTweenAnimation` → xoá `Plugins/Demigiant/DOTweenPro`,
  `DemiLib`, `DOTweenPro Examples` → cài `DOTween_1.2.825` nếu thiếu. Bỏ Odin: thay attribute như trên trong code của game,
  xoá các define `ODIN_*` rồi xoá `Assets/Plugins/Sirenix`. Ba mục DOTween Pro / Odin / UEE trong catalog chuyển
  `installedByDefault: false`.
- Kiểm: gói mới so với project nguồn khớp từng byte (asset + meta, 713 / 720 entry); builder `--template-file` dựng project mới
  → compile sạch ngay pass đầu (0 `error CS`), batchmode quét 186 prefab + 3 scene: 0 missing script, 4040 UnityEvent đều trỏ
  đúng type, 748 `TweenAnimation` hợp lệ, không còn assembly Sirenix / DOTweenPro / UEE. Player scripts Android + iOS
  compile sạch. Tool migrate chạy trên bản prefab gốc ra kết quả trùng byte với bản đã chuyển.

## 2026-12-02

**Changed** — Project mới nhẹ hơn ~425 MB (837 → ~412 MB file git track được, chưa tính `Library/`)
- **Firebase desktop (`Assets/Firebase/Plugins/x86_64`, 324 MB)** chỉ phục vụ Play mode trong Editor và build desktop,
  điện thoại không nạp. `build_unity_template.logic.sh` (`archive_firebase_desktop_plugins`, chạy ngay sau
  `apply_remove_paths`, trước lần mở Unity đầu tiên) nén nó thành `ThirdPartyArchive/FirebaseDesktop_x86_64.zip`
  (~81 MB, gitignored) + `README.txt`, rồi xoá khỏi `Assets/`: repo không cần Git LFS, lần import đầu nhẹ hơn. Cần Firebase
  trong Play mode thì giải nén lại vào `Assets/Firebase/Plugins/`; không giải nén thì Splash bắt lỗi Firebase init và chạy
  tiếp như cũ. Không có python / zip / PowerShell thì để nguyên thư mục. `DefaultSetup/.gitignore` thêm
  `/Assets/Firebase/Plugins/x86_64/`, `x86_64.meta`, `/ThirdPartyArchive/`.
- **`removePaths`** thêm `Assets/Plugins/tvOS` (89 MB: bản sao thư viện Firebase cho tvOS, game EZG không build tvOS) và
  `Assets/GooglePlayPlugins/com.google.play.assetdelivery/Samples` (13 MB, 3 asmdef demo).
- **Project đang chạy:** tự làm được: zip `Assets/Firebase/Plugins/x86_64` + `.meta` như trên, xoá `Assets/Plugins/tvOS`
  (+ `.meta`) và `com.google.play.assetdelivery/Samples` (+ `.meta`), thêm 3 dòng `.gitignore`. Chỉ có lợi khi chưa commit
  các thư mục này (đã commit thì lịch sử git vẫn giữ dung lượng).
- Kiểm: hàm mới chạy riêng trên bản sao `x86_64` thật: zip 49 file / 339.898.555 byte khớp nguồn, thư mục được xoá;
  `bash -n` sạch. Áp tay lên EZG-Template dựng hôm nay. Chưa chạy lại cả builder từ đầu.

**Changed** — Art splash / loading mới, vừa cả game màn dọc lẫn màn ngang
(`ezg.base.features` `sha256 fb71b850… → 1d7c9115…`: thay `Onboarding/SplashScene/Visuals/splash_loading.png` +
`System/OverviewCanvas/Resources/LoadingScene.prefab`; `ezg.base.visuals` `ea78a394… → 94392710…`: thay
`Shared/Textures/Loading/splash_Load_Brown.psd` + `splash_Load_Green.psd`; mọi entry còn lại giữ nguyên byte, GUID giữ
nguyên; file ở key riêng `unity-template/files/ezg.base.features-1d7c9115.unitypackage` /
`ezg.base.visuals-94392710.unitypackage`; mục `ezg.base.*` trong `asset-catalog.json` cố ý giữ bản cũ như các lần trước)
- Nền cũ là ảnh dọc 1606×2528 chấm bi xám; `AspectRatioFitter` (EnvelopeParent) của nền Splash trong `LoadingScene` cắt nó
  theo tỉ lệ 0.635 nên màn ngang chỉ thấy dải giữa. Nền mới 2048×2048 (trời xanh – tím, chùm sáng giữa, mây + lấp lánh
  ở rìa), vùng giữa trống cho logo + thanh loading; tỉ lệ fitter 0.635 → 1, nên 9:16 và 16:9 đều cắt vào phần rìa.
- Thanh loading: khung viền kem lòng navy 529×72 (viền 9-slice 36/0/36/0, trước 34/34/34/27) và ruột mint → cyan 606×50
  (25/0/25/0, trước 50/0/50/0), PSD phẳng như các lần thay ảnh trước.
- Ảnh gen bằng Codex CLI 0.172 (`image_generation`), tách nền magenta + cắt bằng Pillow. Không text, không nhân vật.
- **Project đang chạy:** Feature Hub, tab Unity Packages → `ezg.base.splash-loading-art` (optional, 1,9 MB): 3 ảnh +
  `LoadingScene.prefab`, cùng GUID. Ghi đè prefab — game đã sửa `LoadingScene.prefab` thì chép 3 ảnh + `.meta` bằng tay
  rồi đặt Aspect Ratio của nền Splash = 1.
- Kiểm: diff entry trong gói cũ ↔ mới chỉ khác `m_AspectRatio` của prefab và `spriteBorder` của 2 PSD; danh sách entry hai
  gói giữ nguyên thứ tự (2638 / 2706); PSD đọc lại bằng `psd-tools` trùng alpha, RGB lệch ≤ 4/255. Dựng thử 1080×1920 và
  1920×1080 bằng ảnh ghép. Chưa mở trong Unity Editor.

**Added** — `AGENTS.md` cho Codex (item Feature Hub `Config/AGENTS.md`, có sẵn ở project sinh mới qua `defaultsetup.tgz`)
- Codex không đọc `CLAUDE.md` (cũng không mở rộng `@CLAUDE_PROJECT.md`), nên ở project EZG nó chỉ có skill (qua link
  `.agents/skills`) mà không có chỉ dẫn project, rule hay luật base. `AGENTS.md` không chép lại hợp đồng: đầu phiên bắt
  Codex đọc `CLAUDE.md` → `CLAUDE_PROJECT.md` (thắng khi mâu thuẫn) → `.claude/rules/*.md` → `ezg_base.py session-context`
  (override), và thay hook guard của Claude Code bằng lệnh `ezg_base.py guard` tự chạy trước khi sửa file base. Kèm cách
  dùng skill / `/command` / subagent / tên tool viết cho Claude Code, MCP khai ở `~/.codex/config.toml`.
- Thuộc base như `CLAUDE.md` (`ownership: base`): phần riêng của project vẫn ở `CLAUDE_PROJECT.md`. Project **đã có
  `AGENTS.md` tự viết** (vd s001, s004: bản chép `CLAUDE.md` cũ đổi "Claude" → "Codex"): Feature Hub không ghi đè (báo
  đã sửa local); `/update-ai` báo `conflict` → giữ nguyên file, STEP 3 chuyển phần riêng sang `CLAUDE_PROJECT.md` rồi mới
  `--take-upstream`. Project chưa có thì `/update-ai` tự cài (item mới của bộ mặc định).
- `ai-catalog-lib.mjs` (`KIND_MAP` Config) + `ezg_base.py` (`CONFIG_FILES`; override của `AGENTS.md` → `CLAUDE_PROJECT.md`),
  rule `base-ownership` + skill `update-ai` nhắc `AGENTS.md`. Feature Hub (C#) và MCP `ezg` không đổi: cài theo
  `installPath` của catalog.
- Kiểm: `test_ezg_base` 29/29 (thêm 4 ca `AGENTS.md`), `.claude/scripts/tests` 451 OK; catalog dựng local so với live chỉ
  khác `+Config/AGENTS.md` và 3 item đổi nội dung (`Rules/base-ownership`, `Skills/update-ai`, `Skills/publish-ai-features`);
  `/update-ai` mô phỏng trên bản sao EZG-Template / T001 (cài mới) và s001 (giữ nguyên byte `AGENTS.md` của project);
  project dựng từ tarball mới: lock 561 file / 183 item, `modified` rỗng; Codex CLI 0.172 trên bản sao EZG-Template nạp
  `AGENTS.md` + 57 skill, đọc đủ CLAUDE.md / CLAUDE_PROJECT.md / 13 rule, `guard` ra deny/allow đúng, được bảo "thêm ghi
  chú vào AGENTS.md" thì ghi vào `CLAUDE_PROJECT.md`. Chưa thử Codex trên Windows.

## 2026-11-30

**Fixed** — Mốc tuần của `TimeManager` lệch vào Chủ nhật (báo từ Loot Hero)
(`ezg.base.features` `sha256 7c87ec4a… → fb71b850…`: chỉ thay `Features/_Shared/Systems/TimeManager.cs`, mọi entry
còn lại giữ nguyên byte, GUID giữ nguyên; file ở key riêng `unity-template/files/ezg.base.features-fb71b850.unitypackage`;
mục `ezg.base.*` trong `asset-catalog.json` cố ý giữ bản cũ như các lần trước)
- `GetNextWeekTime()` dùng `7 - DayOfWeek + Monday`; `DayOfWeek.Sunday = 0` nên Chủ nhật ra 8 ngày → mốc nhảy sang
  thứ Hai tuần sau nữa: `GetRemainingTimeToNextWeek` (đếm ngược `UI_CooldownTimeView` NextWeek) dư 7 ngày suốt Chủ
  nhật, `NextWeekEvent` hẹn 8 ngày nên game mở xuyên đêm Chủ nhật → thứ Hai lỡ mốc. Thứ Hai – thứ Bảy vẫn đúng.
  Game nào reset gói tuần theo giá trị hàm này thì reset 00:00 Chủ nhật thay vì thứ Hai.
- `IsNextWeek()` so `GetWeekOfYear` không kèm năm: vắng đúng 52 tuần (cùng số tuần, khác năm) thì không reset.
  Trong lưới thử 2 năm, bản cũ sai 1.336 / 74.984 cặp (last, now).
- Giờ cả hai tính trên chỉ số tuần UTC kể từ epoch (`GetWeekIndex(unix)`, public, tuần bắt đầu `DAY_OF_WEEK` =
  thứ Hai 00:00 UTC), nên đếm ngược và reset luôn khớp nhau. `GetNextWeekTime` giữ quy ước cũ: thứ Hai 00:00 − 1 s
  (như `GetNextDayTime`). `IsNextWeek` so `>` thay `!=`: chỉnh giờ lùi không reset tuần lại. Cùng cách đã chạy ở
  s004 / s001 (`TimeManager.Calendar.cs`, 2026-10-01).
- **Project đang chạy:** Feature Hub, tab Unity Packages → `ezg.base.features.time-week-fix` (optional, 4 KB) ghi đè
  cả `TimeManager.cs` (cùng GUID). Project đã tự sửa file này (hoặc đã tách `TimeManager.Calendar.cs` như s004)
  thì đừng cài: chép tay `GetWeekIndex` / `IsNextWeek` / `GetNextWeekTime` + 3 hằng ở đầu class.
- Kiểm: file mới compile với Roslyn của Unity 6000.3.16f1 trên assembly đã build của một project sinh từ template;
  chạy thật `GetNextWeekTime` / `GetRemainingTimeToNextWeek` ở 14 ngày × 3 mốc giờ (00:00:00 / 12:00:00 / 23:59:59),
  hai đợt (giữa tháng 11 và quanh giao năm 2026 → 2027): luôn ra thứ Hai 00:00 kế tiếp − 1 s, khớp bản cũ trừ Chủ nhật
  (bản cũ dư đúng 7 ngày); `IsNextWeek` khớp tham chiếu ở 74.984 cặp. Chưa mở project sinh từ template trong Editor.

## 2026-11-19

**Fixed** — Mua bằng quảng cáo trong `PurchaseManager` kẹt khi chưa có ad (báo từ Loot Hero)
(`ezg.base.features` `sha256 f69dd0fe… → 7c87ec4a…`: chỉ thay `Features/_Shared/Purchase/PurchaseManager.cs`, mọi
entry còn lại giữ nguyên byte, GUID giữ nguyên; file ở key riêng `unity-template/files/ezg.base.features-7c87ec4a.unitypackage`;
mục `ezg.base.*` trong `asset-catalog.json` cố ý giữ bản cũ như các lần trước)
- `ShowRewardedAd` gọi `AdsManager.ShowRewardedVideo(placement, onSuccess, onFail)` theo vị trí, mà chữ ký là
  `(sourceId, onFinish, onClose, onFail)`: onFail của game rơi vào ô onClose, onFail thật là null. Cộng với
  `com.ezg.ads` 0.3.1 (chưa có ad thì chỉ log rồi thoát, onClose không bao giờ chạy trên device), mọi lượt không nhận
  thưởng đều không có callback nào → nút "đang xem" kẹt. Trên Editor không thấy vì MAX trả onFinish ngay.
- Giờ truyền theo tên: `onFinish: onSuccess, onClose: onFail, onFail: onFail`; chưa mở được ad (onFail chạy ngay trong
  lệnh Show) thì hàm trả `false` như nhánh không có `AdsManager`, để caller dùng giá trị trả về không bật trạng thái
  "đang xem" sau khi onFail đã chạy.
- Đi cùng `com.ezg.ads` 0.3.2 (template tự lên qua CI sync): chưa có ad → onFail đồng bộ + load lại; đóng trước khi nhận
  thưởng → onClose (~2 s sau khi ad đóng).
- **Project đang chạy:** không có gói vá file này (game thường đã sửa `PurchaseManager.cs`, ghi đè cả file là mất code).
  Chỉ cần nâng `com.ezg.ads` lên 0.3.2 qua Feature Hub / `check_project_updates`: thiếu onFail thì package gọi onClose
  thay, nên lời gọi theo vị trí cũ cũng hết kẹt. Muốn `PurchaseOffline` trả `false` khi chưa có ad thì tự chép đoạn
  `ShowRewardedAd` mới.
- Kiểm: đoạn mới compile với Roslyn của Unity 6000.3.16f1 cùng `com.ezg.ads` 0.3.2 + MAX 8.6.4 (define Android device).
  Chưa chạy trên máy thật.

## 2026-11-16

**Changed** — Bản build nhẹ hơn: 3 ảnh popup dùng chung −3,48 MB, Firestore / Functions bỏ được theo game
(`ezg.base.visuals` `sha256 9b770f7a… → ea78a394…` và `ezg.base.features` `bd96ec24… → f69dd0fe…`: chỉ thay entry
nêu dưới, mọi entry còn lại giữ nguyên byte, GUID giữ nguyên; file ở key riêng
`unity-template/files/ezg.base.visuals-ea78a394.unitypackage` / `ezg.base.features-f69dd0fe.unitypackage`; mục
`ezg.base.*` trong `asset-catalog.json` cố ý giữ bản cũ như các lần trước)
- **`ezg.base.visuals` — `Re_Popup`, `Line`, `frame_03_label`.** `screen_template` / `popup_template` nằm trong
  `Resources/` nên 3 ảnh này luôn vào bản build (20 màn base kế thừa `screen_template`), dù game có hiện hay không.
  Cả ba là sprite 9-slice vẽ dư: `Re_Popup` 972×1569 và `Line` 914×1503 có vùng kéo dọc ~1340 px đồng màu;
  `frame_03_label` là sprite sheet mà sprite dùng thật (`frame_03_label_0`) chỉ là vùng 634×238 giữa canvas trong suốt
  1595×710. Giờ: `Re_Popup` 972×241 (viền 117/120, trước 112/115 — phần đuôi góc nằm trong vùng kéo được gộp vào viền),
  `Line` 914×180 (viền 88/88, trước 80/80), `frame_03_label` 638×242 (cắt đúng rect sprite + 2 px, rect / border / pivot
  của sprite không đổi). Đo bằng Unity 6000.3.16f1, build target Android, ASTC 4×4: **4.042.000 → 558.208 byte**;
  iOS cùng định dạng nên giảm tương tự. GUID và local id sprite giữ nguyên (`21300000`, `1501720263`) nên mọi prefab /
  variant (kể cả của game) vẫn trỏ đúng.
- Hình hiển thị: `frame_03_label` trùng từng pixel; `Re_Popup` lệch ≤ 27/255 ở vài pixel đuôi góc; `Line` thẳng hơn
  (bản gốc rung alpha 240–255 dọc nét viền), popup thấp thì đuôi góc xê dịch 1–2 px. Kiểm bằng texture Unity import
  (PSD mới đọc ra trùng ảnh nguồn) + dựng 9-slice ở 5 kích thước popup.
- **Project đang chạy:** Feature Hub, tab Unity Packages → `ezg.base.visuals.popup-textures` (optional, 241 KB) chỉ ghi
  đè đúng 3 file `.psd` + `.meta` này. Game đã tự sửa 3 ảnh thì đừng cài.
- **`ezg.base.features` — `SplashSceneController.cs`:** `FirebaseFirestoreManager.Init()` bọc trong
  `#if !EZG_FIREBASE_NO_FIRESTORE`. Cùng với `com.ezg.firebase` 0.1.5 (define `EZG_FIREBASE_NO_FIRESTORE` /
  `EZG_FIREBASE_NO_FUNCTIONS`), game không dùng Firestore / Cloud Functions xoá được hai SDK này khỏi bản build
  (DLL, thư viện native Android / iOS, Maven dependency) — các bước ở README của `com.ezg.firebase`. Không define gì thì
  hành vi giữ nguyên; template không có tính năng nào dùng Firestore / Functions (GiftCode dùng Supabase), nhưng
  nhiều game tự viết code trên chúng nên mặc định vẫn giữ SDK. Project đang chạy: nâng `com.ezg.firebase` lên 0.1.5
  (Feature Hub / `check_project_updates`) và tự bọc dòng `Init()` trong Splash của mình khi muốn bỏ Firestore.
- Kiểm: `com.ezg.firebase` 0.1.5 compile sạch với Roslyn của Unity + DLL Firebase 13.3.0 thật (không define; hai define
  và xoá hai DLL; từng define riêng), còn xoá DLL mà không define thì lỗi như mong đợi. Splash mới không lỗi cú pháp
  với / không define. Chưa mở project sinh từ template trong Unity Editor.

## 2026-11-12

**Fixed** — Đọc module trước `DataPlayer.Init()` không còn xoá save (`com.ezg.factory` 0.1.2 → 0.1.3)
- Template dùng `com.ezg.factory` 0.1.3 (CI đồng bộ `unity-template.json` khi publish). Ở 0.1.2, `DataPlayer.GetModule`
  gọi trước `Init()` trả module rỗng (không `Load()`): `Save()` của nó ghi `"null"` đè save thật, module tự dựng mặc định
  khi rỗng thì ghi save người chơi mới đè lên. Splash của template dừng trước `Init()` khi mất mạng, nên handler pause /
  quit nào đọc module lúc đó là chạm đúng lỗi này (QA bắt được: save chương 30 về người chơi mới).
- 0.1.3: đọc module trước `Init()` thì chạy `Init()` luôn (module nạp từ PlayerPrefs); lần `Init()` của Splash sau đó nạp
  lại đúng các instance ấy nên cache `PlayerDataManager` (`_x ??= DataPlayer.GetModule<X>()`) vẫn trỏ đúng module được
  lưu; `Save()` không bao giờ ghi `"null"`; `SaveAllData()` trước `Init()` không làm gì thay vì NullReferenceException.
- Project sinh từ template cũ: nâng `com.ezg.factory` lên 0.1.3 (Feature Hub / `check_project_updates`), không cần sửa code.

## 2026-11-04

**Fixed** — IAP: người chơi trả tiền mà không nhận quà (`com.ezg.iap` 0.3.5 + `ezg.base.features` `sha256 4f367997… →
bd96ec24…`: thay 2 file + thêm 1 file, mọi entry còn lại giữ nguyên byte, GUID giữ nguyên; file ở key riêng
`unity-template/files/ezg.base.features-bd96ec24.unitypackage`, `asset-catalog.json` cố ý giữ bản cũ như lần trước)
- `unity-template.json`: `com.ezg.iap` 0.3.4 → **0.3.5** (CI tự sync khi publish). Module chỉ `ConfirmPurchase` đơn đã cấp
  quà / ledger báo đã cấp / receipt giả; cấp quà lỗi hoặc validator không chạy được (thiếu Tangle) thì giữ đơn pending,
  store giao lại sau. Xem `packages/com.ezg.iap/CHANGELOG.md`.
- `InAppPurchase.cs` implement `IIapGrantHandler` (thay `OnPurchaseComplete`): `TryGrantPurchase` trả `false` khi SKU không
  map ra gói nào (trước đây chỉ log rồi coi như đã cấp → đơn bị confirm, người chơi mất tiền); lỗi khi cấp quà ném ra = chưa
  cấp. `EventManager.EmitEvent(PurchasedIapSuccess)` sau khi cấp được bọc try/catch — listener UI ném lỗi không được làm
  module tưởng chưa cấp (đơn bị giao lại → cấp đôi).
- `ShopService.TryGrantIapByProductId(productId) → bool` (mới); `GrantIapByProductId` giữ nguyên, gọi sang bản mới.
- `_Shared/Purchase/IAPIntegration/link.xml` (mới): giữ `GooglePlayTangle` / `AppleTangle` / `AppleStoreKitTestTangle` trong
  `Assembly-CSharp`. Các class này chỉ được gọi qua reflection (`IapBootstrap.CallTangleData`) nên bật Managed Stripping
  Level là linker xoá → validator mất key. Kiểm bằng UnityLinker thật (build Android của s001, rule-set Aggressive): không có
  link.xml → `GooglePlayTangle` bị xoá; có → giữ; project chưa sinh Tangle → linker không lỗi.
- Project đang chạy KHÔNG tự nhận các file này (base chỉ cài lúc tạo project): sửa tay `InAppPurchase` / `ShopService` theo
  trên khi nâng `com.ezg.iap` lên 0.3.5, nhất là game nuốt exception khi cấp quà (vd sm007) hoặc emit event sau khi cấp mà
  không try/catch (s001 / s004 / r001).
- Kiểm: `InAppPurchase.cs` + `ShopService.cs` mới biên dịch cùng `Ezg.Features` của sm007 (tham chiếu compile thật của Unity,
  `Ezg.Feature.IAP` 0.3.5): không thêm lỗi nào so với bản cũ, lỗi cài cố ý vào file mới thì bị bắt. Chưa mở trong Unity Editor.

## 2026-10-29

**Fixed** — Backlog loop: cửa sổ task bị lỗi tự đóng như khi task xong (macOS + Windows)
- `run-backlog-loop.sh`: runner không còn chờ "Press any key" khi `claude` thoát khác 0; controller đóng cửa sổ
  Terminal ở mọi kết quả (chờ runner thoát tối đa 10 s trước khi đóng để Terminal không hỏi). Trước đây cửa sổ của
  iteration lỗi (vd 403 quota, crash) nằm lại mãi, mỗi lần retry thêm một cửa sổ.
- `run-backlog-loop-core.ps1`: cửa sổ console của iteration lỗi thoát ngay (bỏ khối giữ cửa sổ 10 phút); launcher
  coi flag đã ghi là kết thúc bình thường khi cửa sổ vừa thoát (trước đây có thể báo nhầm "closed unexpectedly").
- Xử lý lỗi + noti giữ nguyên (self-heal / park / dừng, `TASK_RECOVERING`, `API_RETRY`, `CLI_ERROR`…); lỗi xem ở
  `logs/backlog-loop/iter-*.log` và brief `recovery-*.md`. Watchdog và `--inline` không đổi.

## 2026-10-24

**Changed** — `create-sfx` ưu tiên âm Freesound qua MCP `ezg-sfx`, tổng hợp bằng code thành dự phòng
- Mỗi lần chạy, skill kiểm `sfx_status` của MCP `ezg-sfx` trước: có → tìm âm trên Freesound (chỉ CC0 / CC BY), tải
  preview vào `Temp/CreateSfx/_fetch/<Name>/`; chưa cài / chưa đăng nhập / lỗi / 3 vòng không ra âm đạt → tổng hợp
  bằng numpy/scipy như cũ (report ghi lý do + lệnh cài MCP). Không tự cài MCP.
- `make_sfx.py ingest`: đưa âm có sẵn (preview Freesound, file dev đưa) qua đúng pipeline của `make` — cắt khoảng
  lặng đầu, master về LUFS của recipe (`--like`) hoặc loại (`--kind`), fade đuôi khi nguồn bị cắt, `--start/--end`,
  `--pitch`, pool biến thể bằng lệch cao độ khi chỉ có một nguồn; cùng QA, `.meta` giữ GUID, review cạnh REF,
  `--config` / `--prefab`. License ghi vào spec + `<sfxRoot>/<Name>/sfx-credits.json`; flag chặn `LICENSE` khi
  nguồn CC BY mà project chưa có màn credits. `make` cho ra file y hệt bản trước.
- `project-profile.json` thêm `sfxLicense` (`cc0` mặc định | `any`). ArtStyle template §6c thêm ô "Từ khoá tìm âm".
- Reference mới `create-sfx/reference/freesound.md`: bảng truy vấn theo recipe, chọn ứng viên, tải, credits.

## 2026-10-21

**Fixed** — Doc UI của base mô tả đúng template thật (trước đây chép từ kit của project khác)
- `docs/new-ui-guide.md`, `docs/ui-mcp-playbook.md`, `agents/mockup-drafter.md`, `agents/ui-visual-reviewer.md`,
  `commands/new-ui.md` / `new-package.md`, `docs/new-package-guide.md`, `skills/create-ui/**`: cấu trúc
  `screen_template` → `background_button` / `popup_template` / `full_screen_template`, catalog template thật
  (`button_template*`, `button_purchase_*`, `tab_template`, `panel_template`, `ScrollViewTemplate` guid
  `33918c20…`, `ScrollViewLoopTemplate`, `notification_*`, `money_bar_require_view`…), localize `LocalizeHelper`,
  CheatMenu phải instantiate, tên prefab `screen_<snake_case>`. Bỏ tên template không tồn tại (`TabBottomTemplate`,
  `FrameTemplateInside`, `ButtonNormal`, `PackageTemplate`…).
- `MainUI` thống nhất một luật: để trống ở cả popup lẫn full-screen (full-screen chỉ fade — đúng các màn template
  ship). create-ui trước đây bảo gán `MainUI = full_screen_template`.
- `ui-kit/ui-kit-usage.json`: bỏ 3 note của template không có, thêm 32 note cho template thật (gồm luật dùng từng
  prefab của bộ UI System). `usageUnknown` rỗng trên template.
- Validator ui-spec: message trung tính, thêm tên template thật vào các set scroll / chrome / tab / section (giữ tên
  cũ cho kit cũ); `test_ui_spec_pipeline` dựng sandbox kit riêng nên chạy được ở mọi project (trước đây đỏ 22 test
  trong project sinh từ template). `test_bughub_wait` chạy được trên Python 3.9.
- Motion: `refactor-ui`, `docs/ui-designer-pass.md`, `skills/ui-motion` ghi số thật của `UITransition` (mở 0.8 → 1
  `OutBack` 0.3 s + fade; đóng `InBack` 0.2 s), 22 preset `TransitionAnimationObject`, `JumpInJumpOut` của
  `button_template`; bỏ `Features/_Shared/UI/Fx/UIFx*` (không tồn tại) → `DOTweenAnimation` / behaviour trong
  feature; module UI Motion chỉ áp khi project đã cài. Visual root: chỉ `refactor-ui` được tách, Phase D cấm.
- Tên class cũ trong agent / design-pipeline: `RewardManager` → `RewardsService` / `PurchaseManager`,
  `GameFeatureBaseController` → `FeatureBaseController`, `LocalizesUI` → `LocalizeHelper`.

**Changed** — Luật polish / Figma theo tài liệu UI của team
- `PolishRules.md` §9.1: **lưới mềm 4 px** (thang 4 / 8 / 12 / 16 / 24 / 32 / 48 / 64, quy đổi bản 1x ×2.88),
  lưới cột 6 × 150 / gutter 24 / margin 30 (thay "lề ≥ 48"), **vùng an toàn 100 px trên / 60 px dưới** cho phần tử
  bấm được. `polish.gridStep` mặc định 4.
- §2.3: màu cảnh báo (đỏ) được dùng cho badge thông báo (`RedDotBadge`, `notification_dot` / `notification_count`).
- §9.2 font: tối đa 2 họ (display + body, hoặc một họ). Skill Figma theo cùng luật (`figma.fonts.display` tuỳ chọn).
- Figma State: `Default` / `Pressed` bắt buộc, `Disabled` khi nút có thể khoá, `Hover` không vẽ mới (set cũ vẫn hợp
  lệ). `addStateVariants.js` hỗ trợ `Disabled` (`color/btn/disabled`), `audit-states.js` chỉ đòi Default + Pressed.
- `figma-hygiene` S-8: kiểm cả mép trên (`grid.safeTop`, mặc định 100) và mép dưới (`safeBottom` mặc định 60; đặt 0
  để tắt).

**Added** — `PolishRules.md`: thử thứ bậc bằng ảnh xám + blur, tương phản viền chữ, popup ≤ 1 lớp nội dung, toast
(một cái một lúc, thời gian theo độ dài chữ, không quảng cáo), ≤ ~6 lựa chọn một khung nhìn, ghost slot cho lưới có
sức chứa (khác placeholder), §9.10 Spine (`SkeletonGraphic`) / rig 2D / video trên Canvas. Checklist **P41–P48**.

**Note** — Project cũ: `.claude/project-profile.json` còn `polish.gridStep: 8` thì giữ 8 tới khi tự đổi sang 4 (mọi
bội 8 đều là bội 4). Kit cũ cần lại note tab đã bỏ thì thêm vào `.claude/project/ui-kit-usage.json`. Prefab
`FadingGlowButton` của template còn `isIndependentUpdate: 0` (glow đứng khi timeScale = 0) — asset nằm trong gói
`ezg.base.*`, sửa ở bản gói kế tiếp.

## 2026-10-20

**Added** — File AI của base có chủ sở hữu rõ ràng + cập nhật một lệnh `/update-ai`, không mất phần project đã tuỳ biến
- Skill **`update-ai`** (`skills/update-ai/`, script `ezg_base.py`, 23 test): so từng file base 3 chiều (bản gốc trong
  `.claude/ezg-base.lock.json` / bản đang có / bản mới trên Feature Hub), tự cập nhật file project chưa sửa, gộp JSON 3
  chiều cho `settings.json` / `.mcp.json` (giữ hook, MCP server, `GITLAB_PROJECT_ID`… của project), cài item mới của bộ
  mặc định, xoá file base đã bị bỏ (chỉ khi project chưa sửa), giữ + báo file project lỡ sửa thẳng vào base kèm đường
  override, `diff` có bản gốc chính xác, `pin` item, ghi lock + `install-record.json`, commit local. Không cần Unity,
  không cần clone monorepo. Project chưa có lock: so với `history.json` của server (mọi bản từng publish).
- `rules/base-ownership.md` (luôn nạp) + khối đầu `CLAUDE.md`: file base không sửa tại chỗ; phần riêng ở
  `CLAUDE_PROJECT.md`, `.claude/project/overrides/<kind>/<tên>.md` (đọc trước, thắng bản base), item `local-<tên>`,
  `.claude/project/ui-kit-usage.json`, pin ở `.claude/project/ezg-pins.json`.
- `settings.json`: hook `PreToolUse` (Edit/Write/MultiEdit/NotebookEdit) **chặn sửa file base** và chỉ đúng đường
  override; hook `SessionStart` liệt kê override đang có + cảnh báo file base đang bị sửa tại chỗ. Fail-open (không có
  lock / python / lỗi → cho qua); `EZG_BASE_EDIT=1` cho người bảo trì base.
- `ui-kit-sync.py`: gộp `.claude/project/ui-kit-usage.json` lên trên `ui-kit-usage.json` của base (project thắng theo
  template); `ui-kit-usage.json` của base không còn là file project sửa.
- Publish: `scripts/ai-catalog-lib.mjs` (dùng chung cho catalog + tarball) — index có `fileHashes` + `ownership`,
  `ai/history.json` + `ai/blobs/<nsha>` (gồm toàn bộ lịch sử git; CI checkout `fetch-depth: 0`), `--local-out` để thử
  offline, chặn publish file của project (`.claude/project/`, `local-*`, lock, pins). `defaultsetup.tgz` mang sẵn lock
  nên project mới được bảo vệ từ ngày đầu.

**Changed**
- `Config/project-profile.json` rời catalog AI (Feature Hub từng ghi đè profile của project). Builder vẫn seed một lần.
- `agents-update.sh` + builder (chạy lại trên project cũ) **giữ file base project đã sửa tại chỗ** (theo lock) thay vì
  ghi đè; `agents-update.sh` refresh lock, không báo `.claude/project/` / `local-*` là orphan. Builder cần publish lại
  logic (`upload-unity-template-script.mjs`) mới có hiệu lực.
- Feature Hub 0.5.0 (`com.ezg.featurehub`): trạng thái "Đã sửa local", không ghi đè file project đã sửa (kể cả qua
  snippet MCP), không xoá file project thêm vào thư mục skill.

**Note** — Project cũ: cài `Skills/update-ai` một lần (Feature Hub → AI Feature, hoặc bảo Claude "cài skill update-ai từ
Feature Hub") rồi `/update-ai`. Lần đầu nó tạo lock, nhận hook mới và chuyển ghi chú riêng còn sót trong file base sang
override.

**Added** — Polish là tiêu chí "xong" của mọi task (task tay lẫn `/run-backlog`), thay vì một lượt `/refactor-ui` sau
- `docs/PolishRules.md`: luật polish dùng chung (Part I core + module M1 combat / M2 tiers / M3 procgen / M4 gacha),
  checklist ID `P01–P40` mức `block` / `warn` / `human` + gate nào chấm dòng nào. Bản Việt hoá của bộ "Game Polish
  Rules", đã chỉnh cho khớp base: tham chiếu "hit game" → chuẩn thể loại tả trung tính (`no-external-game-refs`);
  "chưa duyệt không push" → push được, màn mới vào ArtStyle `screens/pending/` chờ dev duyệt; "đưa 2–3 phương án" chỉ
  khi đổi art direction; dòng cần máy thật / tai người là `human`, agent không tự pass; ghi rõ những gì framework đã lo
  sẵn (Back Android → `CloseMe`, `ClickBackgroundToExit`, khoá touch khi mở, `Utils.MoneyConvert`, `AdsController`).
- `rules/game-polish.md` (luôn nạp, ngắn): đọc đúng mục trước khi quyết, thứ tự ưu tiên dev → ArtStyle → PolishRules,
  tự chấm checklist trước khi báo xong. `rules/art-style.md` mục 7 thêm ngoại lệ cho số mặc định của PolishRules.
- Gate, theo thứ tự: **validator ui-spec** chặn lỗi đo được ngay ở mockup (`polish_font_size` < 30, `polish_touch_target`
  < 128 không `hitArea`, `polish_multiple_primary`, `polish_button_pair_stacked`; cảnh báo lưới 8 px, chiều cao CTA,
  chỗ cho bản dịch, thiếu `role`) — draft/approve chặn, build chỉ cảnh báo, `project-profile.json` → `polish.specGate`
  để hạ xuống `warn`/`off`; spec có field mới `role` / `interactive` / `hitArea` · **build**: `new-ui-guide` (spec-sheet +
  hard checklist), Phase D (`polish_gate.md`, feedback plan), `refactor-ui` (brief + Polish gate) · **review**:
  `ui-visual-reviewer` (`polish_checks`), `code-reviewer` (mục Polish: grant trước animation, chống bấm đúp, nút khoá
  không tốn, Back qua `CloseMe`, format số…), `performance-reviewer` (chi phí lần đầu, giới hạn đồng thời),
  `qa-verifier` (tag `[POLISH]`) · **planning**: `task-planner` (`polish_rows`), `planning-task`, `_GUARDRAILS` +
  template task (tag `[POLISH]`), `mockup-drafter`. Skill VFX / SFX / animation / ui-motion / auto-test-device / gen-icon
  trỏ đúng mục của mình.

**Changed** — Canvas thiết kế chuẩn **1080×2400** cho cả pipeline mockup (khớp CanvasScaler của `screen_template`, trước
đây mockup vẽ 1080×1920 trong khi canvas thật là 1080×2400). `designResolution` lấy theo: profile → CanvasScaler của
`screen_template` → 1080×2400. Renderer, PNG đóng băng, dashboard duyệt, visual diff, build report, kit-sync, playbook
pin Game view đều theo `designResolution` của từng spec. Spec 1080×1920 đã duyệt vẫn hợp lệ (chỉ cảnh báo
`resolution_legacy`), task đang dở không bị chặn. In giá trị: `python3 .claude/scripts/ui_spec_common.py design-resolution`.

**Fixed** — Validator ui-spec báo `kit_stale` cho MỌI spec v1 khi template nằm trong thư mục con (đúng layout template
EZG): `kit_source_hash` quét phẳng trong khi `ui-kit-sync.py` quét đệ quy. Giờ cùng quét đệ quy.
**Fixed** — `ui-review.py auto-approve` tự render lại cả khi renderer báo `rendered HTML is stale` (kit/renderer vừa đổi),
không còn để màn kẹt `PENDING-APPROVAL`; `mockup-drafter` cũng trả `recovered` thay vì `error` trong trường hợp đó.
**Note** — Script pipeline mockup là item lẻ trên Feature Hub: cập nhật cả nhóm cùng lúc (mô tả item đã ghi), rồi chạy lại
`ui-kit-sync.py`. Cài lẻ an toàn cả hai chiều: thiếu bản mới ở bất kỳ script nào thì cả pipeline giữ 1080×1920 như cũ.
Kit CSS tính trục kéo giãn theo `--design-w/--design-h` của stage, nên spec cũ 1080×1920 render lại vẫn đúng.

## 2026-10-19

**Fixed** — Popup "Recovering Scene Backups" không bao giờ hiện (= luôn "No")
- Đã tái hiện trên 6000.3.16f1: popup hiện khi Editor chết lúc còn `Temp/__Backupscenes` có scene dirty — đang Play,
  hoặc ở Edit mode sau một lần Play (Unity giữ file tới khi scene sạch). Popup chạy native **trước** khi nạp C#, nên
  `[InitializeOnLoad]` không chặn được ở lần mở đó; phải đảm bảo lúc Editor chết không còn backup trên đĩa.
- `com.ezg.core` 0.1.4 thêm `SceneBackupGuard` (asm editor riêng, opt-out bằng define `EZG_KEEP_SCENE_BACKUPS`):
  vào Play thì dời backup sang `Temp/__EzgParkedSceneBackups`, `ExitingPlayMode` trả lại để Unity khôi phục scene như
  cũ, `EnteredEditMode` xoá. Đã test 3 kịch bản (thoát Play bình thường: scene dirty khôi phục đúng; kill -9 đang Play;
  kill -9 ở Edit mode sau Play): không popup, không `Assets/_Recovery/`. Project cũ chỉ cần lên `com.ezg.core` 0.1.4.
- Launcher `<Project>.command` / `.bat` do builder sinh: xoá `Temp/__Backupscenes` trước khi mở Editor (bỏ qua nếu
  Editor đang giữ `Temp/UnityLockfile`) — bắt nốt khe hở lúc domain reload vào Play.
- `DefaultSetup/.gitignore`: bỏ qua `Assets/_Recovery/` (project opt-out).

**Removed** — `/auto-build-setup` (skill + command): AutoBuild đi qua EZG MCP (`autobuild_setup` / `autobuild_upgrade` /
`autobuild_status` / `autobuild_run` / `autobuild_job_log`). Tham chiếu trong `CLAUDE.md`, `backlog-system.md`,
`validate-release`, `bughub-setup`, `setup-project` đổi sang MCP. Project cũ: `agents-update.sh --prune` để gỡ bản đã cài.

**Fixed** — `agents-update.sh`: không copy rác của checkout monorepo (`__pycache__`, `*.pyc`, `.DS_Store`) sang
project; `--prune` xoá luôn thư mục rỗng mà nó để lại (skill bị gỡ không còn sót folder trống).

## 2026-10-16

**Fixed** — Boot nhanh hơn, AppsFlyer đếm đủ install (`ezg.base.features` `sha256 48dd750e… → 4f367997…`: thay 7 file +
thêm 2 file, mọi entry còn lại giữ nguyên byte, GUID giữ nguyên; file ở key riêng
`unity-template/files/ezg.base.features-4f367997.unitypackage`, `asset-catalog.json` cố ý giữ bản cũ như lần trước)
- **AppsFlyer start ở đầu boot, không phụ thuộc Firebase.** Trước đây `InitAppsFlyer()` đứng sau tải bundle, init ads và
  `CheckAndFixDependenciesAsync`: Firebase chậm là AF start trễ theo (người thoát app lúc splash có trên Meta, không có
  trên AF); callback Firebase ném lỗi là `InitForDevice` dừng giữa chừng — AF không bao giờ init, game kẹt splash; và
  dù project đã dùng `com.ezg.tracking` 0.3.0, không chỗ nào set `IsAppsFlyerStarted` nên fix 0.3.0 chưa có tác dụng
  (Firebase không Available là `af_first_open` bị bỏ mà cờ "đã gửi" vẫn lưu → mất vĩnh viễn).
  Giờ `SplashSceneController.InitForDevice`: config + save → `IapBootstrap.Configure()` (chỉ wiring) →
  `GameInitialize.InitAppsFlyer()` → bundle → ads → Firebase ‖ giờ server → phần còn lại. `InitAppsFlyer` theo đúng rule
  `tracking-attribution`: listener conversion data là `AppsFlyerHost` (GameObject riêng, DontDestroyOnLoad; Purchase
  Connector vẫn dùng listener của IAP vì nó implement các interface validate revenue — hai kênh callback độc lập trong
  SDK), ATT / customer user id / Purchase Connector mỗi bước try/catch riêng, `startSDK()` trong `finally` rồi
  `TrackingService.IsAppsFlyerStarted = true`; `af_first_open` gửi xong mới lưu cờ; gọi lại (soft-restart về Splash)
  chỉ `setCustomerUserId`, không init lại SDK; customer user id rỗng (chưa login) thì bỏ qua thay vì ghi chuỗi rỗng.
  Firebase init bọc try/catch riêng (`InitFirebaseAsync`) — lỗi không chặn boot.
- **Màn loading không giữ cứng.** `OverviewCanvas.ChangeScene` giữ 3s sau khi scene load xong (mọi lần đổi scene),
  `OpenLoading` giữ 1,5s. Giờ chờ tới khi HUD của scene dựng xong (`UIManager.HasPendingShow` — đếm số `Show()` đang tải
  prefab) và mọi việc scene đăng ký qua `SceneReadyGate.Register(UniTask)` (prewarm pool, preload gameplay) xong, rồi
  render thêm 2 frame dưới màn loading để layout rebuild / shader compile lần đầu không nháy ra ngoài. Trần 3s cho HUD
  (prefab tải treo), 10s cho task đăng ký. Gameplay nào trước đây dựa vào 3s giữ cứng để che giật lúc vào scene thì
  đăng ký việc preload vào `SceneReadyGate` trong Awake/Start của scene.
- **Chờ remote config 15s → 1,5s** (`REMOTE_CONFIG_WAIT_MS`): scene đầu không cần remote config, giá trị về muộn vẫn tự
  áp (`AdsController` show lại banner, `HomeScreenController.CheckUpdate` nghe `InitRemoteConfigSuccess`).
- **Firebase init và lấy giờ server chạy song song** (`UniTask.WhenAll`) thay vì nối đuôi.
- Bỏ `UniTask.Delay(500)` đầu `InitForDevice` — không chờ việc gì: bundle đã await hết, ads/Firebase/IAP đều bắt đầu
  sau nó, và đổi scene lại `ClearCache` + `UnloadUnusedAssets` nên không "làm ấm" được gì cho gameplay.
- **Hết cảm giác load hai lần.** Splash dừng bar ở 80% (`GameConstant.SPLASH_HANDOFF_PROGRESS`) rồi
  `GameSystems.ChangeScene(scene, GameEnums.LoadingPhase.SplashHandoff)` cho màn loading đổi scene chạy nốt 80 → 100%.
  Bar Splash chuẩn hoá 0..1, mỗi bước init = một bundle về mặt tiến trình nên tăng đều (trước đây `DownloadAssetBundle`
  đặt `maxValue` = số bundle → tải xong bundle là bar đã 100% rồi đứng yên suốt lúc init Firebase + chờ remote config).
- API: `GameSystems.ChangeScene(scene, phase = Full)` / `OverviewCanvas.ChangeScene(scene, phase = Full)` (tham số mặc
  định, code gọi cũ không phải sửa); mới `UIManager.HasPendingShow`, `SceneReadyGate`, `GameEnums.LoadingPhase`,
  `GameConstant.SPLASH_HANDOFF_PROGRESS`, `GameInitialize.UpdateAppsFlyerCustomerUserId()`, `AppsFlyerHost`.
- `DefaultSetup/.claude/rules/tracking-attribution.md`: ghi rõ base đã làm sẵn và dấu hiệu nhận ra project còn bản cũ.
- `scripts/patch-unitypackage.py`: thay/thêm vài entry của một `.unitypackage`, giữ nguyên byte phần còn lại (GNU tar) —
  công cụ cho các lần cập nhật base features kiểu này (`list` / `diff` / `patch`).
- Đã kiểm: project sinh từ template (Unity 6000.3.16f1) compile sạch sau khi thay 9 file; package mới verify từng entry
  (9 entry khớp file nguồn, phần còn lại byte-identical với bản 48dd750e).

## 2026-10-15

**Changed** — Thông báo Discord của backlog loop: gửi vào kênh, embed gọn
- `discord-send.sh` / `.ps1`: thêm `DISCORD_CHANNELS` (ID kênh) bên cạnh `DISCORD_DEVELOPERS` (DM). Mỗi danh sách
  tuỳ chọn; không có ID hợp lệ nào thì không gửi. ID chỉ nhận chữ số, trùng thì gửi một lần, placeholder bị bỏ qua.
  `.env` đọc an toàn (chỉ key `DISCORD_*`, chịu được CRLF/BOM/quote/`export`/comment cuối dòng), body gửi qua stdin,
  timeout 30 s, kiểm HTTP status, không ping ai (`allowed_mentions` rỗng). Không có jq thì lấy đúng id kênh DM
  (bản cũ lấy nhầm id người nhận).
- `notify.sh` / `.ps1`: embed một khối mô tả, không còn field. Tiêu đề `<project>: <sự kiện> (Task i/n, thời gian)`;
  task hiện tên file thay cho link `file://` hỏng; escape markdown trong tên task; `NOTIFY_DRY_RUN=1` để xem trước.
  `notify.ps1` dùng chung khối sender với `discord-send.ps1` (test chặn lệch).
- `project_profile.py`: key `displayName` cho tên trên tiêu đề (rỗng = `projectName` tách CamelCase).
- `run-backlog-loop.sh` / `-core.ps1`: `TASK_COMPLETED` ghi commit + trạng thái push lấy từ `backlog-ops.py shipped`
  thay cho câu cố định nhắc `agent/dev`; task đóng vì "đã thoả sẵn" báo là không có commit mới. Loop không truyền
  tham số mới nào cho notify, nên chạy được với `notify` bản cũ (cập nhật lẻ từng file qua Feature Hub vẫn an toàn).
- `notify.ps1`: timestamp không còn phụ thuộc định dạng giờ của Windows (vd fi-FI ra `11.01.49` bị Discord từ chối);
  bot token không còn bị ghi vào env của process loop (trước đây lọt sang mọi process agent); bật TLS 1.2 cho
  Windows PowerShell 5.1.
- `docs/discord-notification.md` viết lại theo luồng mới; test mới `scripts/tests/test_discord_notify.py`.

**Added** — Bug Logger: QA chỉnh sửa ảnh chụp trước khi gửi (cắt, khoanh, mũi tên, bút, đánh số, làm nổi)
- `com.ezg.buglogger` 0.3.0: chạm thumbnail trong form báo lỗi mở màn Chỉnh sửa ảnh — cắt, khung / tròn, mũi tên, bút
  vẽ tay, huy hiệu đánh số 1–99, làm nổi vùng (phần còn lại tối đi), 5 màu, hoàn tác / làm lại / xoá hết. Ảnh gửi
  BugHub là bản đã chỉnh; sửa không phá huỷ (form giữ ảnh gốc full độ phân giải trên GPU tới khi đóng). Không thêm
  quyền nào (không đụng thư viện ảnh, không plugin native / manifest) — README của package § Chỉnh sửa ảnh chụp.
- `unity-template.json`: `com.ezg.buglogger` 0.3.0.

**Fixed** — Bug Logger: nút nổi bật lại khi đang tải lựa chọn form làm hỏng luồng; ảnh gửi BugHub dính nút báo lỗi
- `com.ezg.buglogger` 0.2.4: `BugLoggerUI.LauncherVisible = true` lần hai trong lúc request lựa chọn form (≤ 15 s) chưa
  xong ném `InvalidOperationException: Already continuation registered` ra khỏi setter → mất nút nổi, event của game
  (đổi cheat) bị cắt ngang, form mở lúc đó kẹt khung chờ không có phân loại/tag. Lượt tải giờ dùng chung, nhiều chỗ chờ
  được. Thêm `BugLoggerUI.CaptureScreenshotAsync` / `CaptureScreenshot(Action<byte[]>)` (chụp không kèm UI Bug Logger)
  và `HideForCapture(seconds)` (cho tool chụp từ ngoài app).
- `com.ezg.qa-probe` 1.2.1: `/shot` và ảnh tự chụp của `/bug` ẩn UI Bug Logger đúng frame chụp; endpoint mới
  `/capturehidden?sec=N`. `/auto-test-device`: `qadevice.py` ẩn nút quanh mỗi lần adb/simctl chụp, cần probe 1.2.1.
- `unity-template.json`: `com.ezg.buglogger` 0.2.4, `com.ezg.qa-probe` 1.2.1.

**Changed** — `/auto-test-device` 1.2: probe là package `com.ezg.qa-probe`, không còn chép code vào `Assets/`
- EZG QA Probe chuyển sang `packages/com.ezg.qa-probe` (1.2.0; lịch sử file giữ qua `git mv` từ
  `DefaultSetup/.claude/skills/auto-test-device/probe/`). CI publish tự thêm package vào `unity-template.json` nên
  project mới có sẵn probe nằm im trong mọi bản build (chỉ thức khi tool QA mở game kèm token và cổng mở).
- Probe tự dò config lúc kích hoạt (`GameSystems.isCheat` / `TryEnableCheat(Action<bool>)` / `DisableCheat`), không
  còn `Resources/EzgQaProbeConfig.json` riêng cho từng project; file đó (đặt ở bất kỳ `Resources/`) chỉ để ghi đè.
- `link.xml` đưa vào build qua `IUnityLinkerProcessor` (UnityLinker không đọc link.xml trong package).
- `qadevice.py`: `start` / `probe-install` thêm hoặc nâng dòng `com.ezg.qa-probe` trong `Packages/manifest.json` (giữ
  thứ tự dòng, cảnh báo khi thiếu scoped registry EZG), gỡ bản chép cũ `Assets/EzgQaProbe/` (cấu hình tự đặt khác mặc
  định được giữ lại bằng file ghi đè), `doctor` in config probe dự kiến, báo khi probe trong build cũ hơn bản skill cần.
  Thư mục `probe/` của skill bị bỏ. 25 unit test.
- Sửa lỗi có từ bản đầu: `start --attach` trên Android 11+ không nối được probe (app không đọc được file trigger do adb
  ghi) → gửi intent mới mang token; `stop` tắt probe (`/stop`); `start` khi phiên trước chưa `stop` thì tự đóng gọn
  phiên đó (trả mạng/xoay màn, tắt logcat nền, ghi report) thay vì để tiến trình logcat mồ côi.
- Đã kiểm: test PlayMode của package 11/11 (Unity 6000.2 + cheat-gate) và 10/10 (Unity 6000.3, không cheat-gate); APK
  IL2CPP Managed Stripping High dựng từ package chạy trên emulator Android 15 (release: Device ID + 423; development: tự
  bật cheat qua `TryEnableCheat` dò được, ui/audit/tap/state/exception/cheat on-off, attach sau stop và chồng phiên).

**Changed** — `/auto-test-device` 1.1: một lệnh `start` lo hết preflight; máy test của `com.ezg.cheat-gate` tự mở cheat
- EZG QA Probe 1.1.0: project có `com.ezg.cheat-gate` ≥ 0.1.1 (asmdef `versionDefines` → `EZG_QA_CHEAT_GATE`, project
  không có package vẫn compile — reference thiếu được bỏ qua) thì probe vừa được tool kích hoạt là tự hỏi CheatGate một
  lần như QA tap version 10 lần (lần đầu đi qua `GameSystems.TryEnableCheat(Action<bool>)` của template nên game tự
  bật cờ cheat). Máy có trong danh sách máy test → mở cổng probe ở bản release + bật cheat của game (`cheatOn`), không
  cần tap; máy khác → cổng đóng, `/ping` trả Device ID. Người chơi thường không bao giờ kích hoạt probe nên vẫn không
  gửi request nào. Endpoint mới `/unlock` (hỏi lại, được gọi khi cổng đóng — server quyết) và `/cheat?on=1|0`. Config
  thêm `cheatOn` / `cheatOff` / `autoCheat` (tự dò từ `GameSystems`; `TryEnableCheat()` kiểu Remote Config cũ không
  được dùng vì có thể tắt cheat).
- `qadevice.py start [device]`: kiểm BugHub trước khi đụng máy (chưa sẵn sàng → mã thoát 4), tự cài Pillow, tự
  cài/cập nhật probe vào project, không truyền máy thì dùng máy duy nhất đang cắm (không máy nào + một AVD → tự boot),
  chờ CheatGate xong rồi in đúng việc tiếp theo (vd `test_device_add(project, device_id, label)` + `probe-connect
  --unlock`). Lệnh mới `probe-connect --unlock` (hỏi lại server tới khi nhận máy, ≤ 3 phút), `cheat on|off|status`.
  Mất `adb forward` khi adb server khởi động lại (Unity đang build Android) → tự dựng lại; cài APK lỗi rỗng → thử lại.
- `SKILL.md`: preflight còn một lệnh + bảng xử lý output; máy chưa có trong danh sách → hỏi user đúng một câu rồi gọi
  ezg MCP `test_device_add`; soi visual cần màn sạch thì `cheat off`.
- Đã thử thật trên emulator Android 15 với APK IL2CPP có `com.ezg.cheat-gate` 0.1.1 + server cheat-gate thật: bản
  release máy chưa có tên → báo Device ID sau ~11 s, `/unlock` hỏi lại, mọi endpoint khác trả 423; bản development
  (CheatGate mở) → probe tự bật cheat game, `cheat off/on` giữ cổng mở. 24 unit test.

**Added** — skill `/auto-test-device <device id> <tính năng>`: agent QA tự chơi game trên thiết bị rồi log bug lên BugHub
- `DefaultSetup/.claude/skills/auto-test-device/`: `SKILL.md` (quy trình QA: preflight BugHub → charter từ GDD/code/CSV →
  ca test P0–P5 gồm biên, gián đoạn Back/nền/kill/mất mạng/spam tap, lưu trữ sau restart → audit visual + đối chiếu
  config → log bug có bằng chứng, chống trùng → report), `references/qa-playbook.md` (checklist visual/logic, ma trận
  gián đoạn, rubric mức độ, chuẩn viết bug, cách tiếp cận theo thể loại).
- `scripts/qadevice.py` (Python thuần, Pillow tuỳ chọn): Android qua adb (máy thật/emulator, tự boot AVD), iOS
  Simulator (simctl + idb), iPhone (devicectl), Unity Editor Play mode. Chụp + ảnh xem thu nhỏ + lưới toạ độ, so khung
  (bắt thao tác không phản hồi), kiểm màn đen/shader hồng, logcat nền (crash Java/native, ANR, LMK, exception Unity,
  thiếu glyph), perf, mạng/xoay/nền/restart; bước tái hiện tự sinh từ `--as`; log bug đúng contract Bug Logger
  (`POST /v1/reports`: report schema 1 + screenshot + log + save), category/tag tự chọn theo form BugHub.
- `probe/` — EZG QA Probe (`Assets/EzgQaProbe/`, cài bằng `qadevice.py probe-install`): server HTTP nhỏ trong game,
  kích hoạt bằng token mỗi phiên (intent extra / argument / file trigger), Android chỉ nghe localhost; build release
  chỉ mở khi `releaseGate` (cờ cheat) true. Cho cây UI kèm toạ độ, audit (tràn/cắt chữ, thiếu glyph, key localize lộ,
  nút bị overlay che, chữ tràn khỏi nút, thiếu sprite/material), chạm/kéo qua EventSystem, đọc state / gọi hàm cheat
  bằng reflection, log Unity kèm stack, context + gửi bug qua Bug Logger trong game. Không phụ thuộc UniTask/TMP.
- Đã kiểm: emulator Android 15 (game thật hộp đen + APK test có probe: intent → adb forward → ui/audit/tap/state/
  exception/restart/mạng), Unity Editor 6000.2 Play mode trên project thật, probe compile sạch Editor/Android/iOS,
  18 unit test (`python3 -m unittest discover -s .claude/skills/auto-test-device/scripts/tests`).

## 2026-10-14

**Changed** — cheat chỉ mở cho máy test có tên trong danh sách (`com.ezg.cheat-gate`), bỏ whitelist Remote Config
- `unity-template.json` thêm `com.ezg.cheat-gate` 0.1.1 (project mới tự có; project cũ thấy trong tab UPM của Feature Hub).
- `ezg.base.features.unitypackage` (`sha256 c809525a… → 48dd750e…`, chỉ thay 6 entry, 700 asset còn lại giữ nguyên
  byte, GUID giữ nguyên). File mới nằm ở key riêng `unity-template/files/ezg.base.features-48dd750e.unitypackage`
  (`url` trong `unity-template.json` trỏ vào đó): manifest trên R2 chỉ đổi khi CI publish lại từ `main` sau merge, nên
  không lúc nào manifest và file lệch nhau. `asset-catalog.json` (tab Unity Packages của Feature Hub) cố ý giữ bản
  cũ — đổi nó là Feature Hub gợi ý cài đè base features lên project đang chạy. Máy publish local cần bản mới ở
  `PackageTemplate/ezg.base.features.unitypackage` (tải từ url trên), nếu không `publish.mjs` báo lệch SHA-256.
  Nội dung: `GameSystems.cs` (`CanEnableCheat` / `InitCheatGate` / `TryEnableCheat(Action<bool>)` hỏi
  `CheatGate`; máy không có tên thấy `Device ID: XXXX-XXXX-XXXX (copied)`, câu chữ không nhắc "cheat"),
  `GameRemoteConfig.cs` (bỏ `enable_cheat_default` / `enable_cheat_default_device` và sync cờ cheat sau fetch),
  `SplashSceneController.cs` (`InitCheatGate()` thay `DisableCheat(false)`), `SettingsController.cs` (tap 10 lần →
  `TryEnableCheat` có callback), `GameConstant.cs` (`CheatGateProject = ""` — `TODO: [Setup]` mã BugHub; trống =
  chỉ mở trong Editor), `Ezg.Features.asmdef` (+ `Ezg.Package.CheatGate`). Gate cũ chỉ mở ở development build;
  gate mới mở ở mọi bản build cho đúng máy trong danh sách (máy QA dùng được Bug Logger trên bản store).
- `DefaultSetup/.claude/skills/bughub-setup` bước 7: kiểm `GameConstant.CheatGateProject` khớp mã BugHub thay cho gate
  Remote Config; hướng dẫn thêm máy QA bằng ezg MCP `test_device_add`.
- Đã kiểm: project sinh mới từ template (builder thật) compile sạch trước và sau khi thay 6 file (Unity 6000.3.16f1).

## 2026-10-12

**Changed** — `CLAUDE.md` tách đôi: phần dùng chung (template quản lý) + `CLAUDE_PROJECT.md` (của từng project)
- **`CLAUDE.md` thành file của template**: đầu file có luật "project KHÔNG được sửa file này — chỉ sửa
  `CLAUDE_PROJECT.md`" (kể cả khi được bảo "sửa CLAUDE.md"; hai file mâu thuẫn thì `CLAUDE_PROJECT.md` thắng), cuối
  file import `@CLAUDE_PROJECT.md`. Đã thử thật bằng `claude -p`: import được nạp cho cả phiên chính lẫn subagent;
  thiếu file thì Claude Code bỏ qua êm, `CLAUDE.md` vẫn nạp. Bỏ mọi chỗ mô tả "project hiện tại" (`[Project Name]`,
  "~280 scripts", "no gameplay bucket yet", "currently contains") → viết thành "template ships…", phần riêng
  trỏ sang `CLAUDE_PROJECT.md`. Dòng BugLogger ghi thêm lựa chọn package `com.ezg.buglogger` (BugHub).
- **`.claude/docs/CLAUDE_PROJECT.template.md`** (mới): khung 4 mục (Game · Gameplay buckets & scenes · Hệ thống &
  package riêng · Quy ước & gotcha), dòng `**Status:** template` để bootstrap nhận ra khung chưa điền.
- **`bootstrap.sh` / `bootstrap.ps1` bước [6/6]**: copy khung thành `CLAUDE_PROJECT.md` ở root repo khi chưa có
  (không bao giờ ghi đè), khung chưa điền → next step `[ACTION]`. Builder đã gọi bootstrap sau lần apply cuối nên
  project sinh mới có sẵn file. Thêm marker `TEMPLATE_AHEAD` cho bootstrap, `run-backlog`, hai loop controller.
- **`CLAUDE_PROJECT.md` không bao giờ lên server**: `.gitignore` monorepo bỏ qua mọi `CLAUDE_PROJECT.md`;
  `upload-unity-template-ai.mjs` báo lỗi nếu item nào chứa nó; `upload-unity-template-defaultsetup.mjs` exclude nó
  khỏi tarball; skill `publish-ai-features` cấm đẩy (và cấm lấy `CLAUDE.md` của project làm nguồn).
- **Ghi đè `CLAUDE.md` là đường cập nhật chính thức**: mô tả Feature Hub `Config/CLAUDE.md` đổi sang "cài/cập nhật
  luôn ghi đè" (bỏ "chỉ cài cho project mới"), thêm mô tả `Docs/CLAUDE_PROJECT.template`. `agents-update.sh` giờ cập
  nhật cả `CLAUDE.md` — nhưng giữ nguyên (`hold`) khi project chưa có `CLAUDE_PROJECT.md`, vì lúc đó `CLAUDE.md` cũ
  có thể còn nội dung riêng; không bao giờ đụng `CLAUDE_PROJECT.md`.
- Skill dùng chung trỏ mục riêng của project sang `CLAUDE_PROJECT.md` (`refactor-ui`, `push-in-session`,
  `fix-bug`, `run-backlog`); prompt loop yêu cầu đọc `CLAUDE.md + CLAUDE_PROJECT.md` (adapter không phải Claude
  không tự nạp import). `[Project Name]` trong command/script/doc dùng chung → "this project" (giữ trong
  `validate-release` — đó là danh sách phát hiện productName còn placeholder). Builder vẫn còn dòng thay
  `[Project Name]` trong `CLAUDE.md`, giờ là no-op (`replace_placeholder_in_file` bỏ qua khi không thấy) — gỡ ở lần
  publish builder kế tiếp.

**Changed** — giảm token mỗi lượt của backlog loop, không đổi hành vi (đo trên 206 iteration thật: agent chính
chiếm 66% chi phí, context trung bình 263K token/lượt × ~93 lượt/iteration)
- **`CLAUDE.md` bỏ mục "Autonomous Backlog System"** (~9K token, bị nạp vào MỌI lượt của mọi phiên VÀ mọi
  subagent) sang `.claude/docs/backlog-system.md` — nội dung giữ nguyên; chỉ đổi cấp heading, thêm một dòng ghi
  chú, link đổi cho tương đối với `docs/`, và `[Project Name]` → "của project" (builder chỉ thay placeholder trong
  `CLAUDE.md`). `CLAUDE.md` giữ con trỏ text thường (không `@import`, vì import sẽ nạp lại) + 4 invariant mọi phiên
  phải biết (backlog trong `.git/backlog`, không commit; transition chỉ qua `backlog-ops.py`; chạy cả suite
  `.claude/scripts/tests` trước và sau khi sửa script backlog / skill `run-backlog`; `.claude/` là nguồn chuẩn).
  Đo bằng probe: −8,5K token/lượt. Project đã sinh trước đây chỉ được lợi khi `CLAUDE.md` của nó được cập nhật
  (Feature Hub item `Config/CLAUDE.md` + `Docs/backlog-system.md`, hoặc sửa tay) — `agents-update.sh` không đụng
  `CLAUDE.md`.
- **`run-backlog` SKILL.md tách 4 mục điều kiện ra file cạnh nó**: 1c/1d/1f → `ref-resume.md`, 1b →
  `ref-requires.md`, 2a–2b → `ref-worktree.md`, 5.0 → `ref-workflow.md` (chuyển nguyên văn — đã dựng lại bản cũ từ
  core + ref, khớp từng byte). Loop gọi `scripts/run-backlog-refs.py` trước mỗi iteration không phải audit (chọn tất định theo
  mode / trạng thái `pick` / recovery / marker `**Requires:**`·`**Backed by workflow:**` trong task, không chắc thì
  nạp dư) và inline đúng các file cần vào prompt sau dòng `AGENT_SKILL_REFS=`. Thiếu dòng đó (chạy tay, loop cũ)
  hoặc helper lỗi (`unavailable`) → agent đọc cả 4. Luật "không nới gate" (trước chỉ nằm ở 1f) được chép thêm
  vào Notes để mọi iteration đều thấy (1f vẫn giữ). Core −5,9K token; ref chỉ nạp khi áp dụng.
- STEP 4c + Notes: gom các lookup chỉ-đọc độc lập vào **một lượt, gọi song song** (một `codegraph_explore` gọi tên
  mọi symbol + các Read/Grep không phụ thuộc nó) — mỗi lượt đọc lại toàn bộ context từ cache, nên chi phí đi theo
  số lượt (27% số lượt agent chính là lượt chỉ-đọc).

**Fixed**
- `sync-agent-system.sh`: bước "prune orphaned tests" xoá nhầm test khi docstring của nó nhắc tên chính nó
  (`test_backlog_park.py`, `test_run_backlog_refs.py`) — giờ bỏ qua `TEMPLATE_ONLY_TESTS` và mọi tên `test_*.py`.
  Thêm marker `TEMPLATE_AHEAD` để lần sync upstream sau không ghi đè `run-backlog` skill, hai loop controller và
  `docs/workflow-model-recommendations.md` (link "§11" chết đã sửa thành bảng subagent của `backlog-system.md`).
- `run-backlog-loop.sh`: chèn recovery appendix bằng ghép chuỗi thay vì `${var//pat/repl}` (bash 5.2
  `patsub_replacement` biến `&` trong phần thay thế thành chuỗi khớp).

## 2026-10-09

**Added**
- **Designer pass — Phase D của `/new-ui`** (`.claude/docs/ui-designer-pass.md`): sau khi Phase C qua reviewer, mọi
  màn root (dù tới từ `/new-ui`, `/run-backlog` STEP 5.0, `/new-feature` §7 hay nhánh UI của `/new-package`) được
  phủ art, FX và motion **lên đúng layout đã đóng băng** — thêm node `fx_` (không chiếm layout, không ăn touch), lấp
  ô art tĩnh còn trống, đủ 4 lớp motion (vào / idle trên focal / feedback / ra) theo task hoặc ArtStyle §7. Không
  được dời, đổi cỡ, đổi cha, đổi thứ tự, đổi chữ/màu/sprite của node có sẵn. Bỏ qua khi `| polish=off`, màn
  dev-only, block con, chạy trong `/refactor-ui`, hoặc project chưa cài đủ file; không qua được sau 2 vòng thì
  **revert về Phase C** và ghi lý do — Phase D không bao giờ làm build bị block. Màn xong vào ArtStyle §8 "Chờ duyệt".
- `scripts/ui-layout-lock.py`: `begin` (mở/tiếp tục session Phase D ở `.claude/tmp/ui-designer/<màn>/` — backup prefab,
  controller, Visuals, ArtStyle + git baseline; báo `skip` khi project thiếu mảnh), `snippet` (C# chỉ-đọc chạy qua
  `unity_execute_code`: chụp mọi node + mọi serialized property + rect hiển thị thật ở 1080×1920 / 1080×2400 /
  1536×2048 trong preview scene), `diff` (luật overlay-only: không dời/đổi cỡ/đổi pivot/đổi thứ tự/đổi chữ/tint node có
  sẵn; overlay không treo dưới root, node layout của template, ScrollRect hay layout group; lấp art chỉ ô trống đang
  hiện, không phải nút/mask), `scope` (chặn sửa sprite/material/font/template/prefab khác), `revert` (trả đúng Phase C,
  kiểm byte prefab, chạy đúng cả khi backlog đã `git add -A`; sau `finish` chỉ chạm file của Phase D và từ chối nếu
  chúng bị sửa tiếp), `finish`. Session đi theo HEAD qua các commit không chạm màn đó; commit chạm file của màn làm
  session `stale` (không check/revert nữa) — task sau không bao giờ revert nhầm trạng thái của task trước; session cũ
  được lưu trữ, không xoá; `finish`/`revert` gọi lần hai không làm gì thêm; `--task <NNN>` tách session theo task để Phase D không bao giờ
  chạy hai lần trên một màn trong cùng task. `tests/test_ui_layout_lock.py` (83 test, gồm test session trên git repo tạm). Đã chạy
  thật trên Unity 6000.3 với `screen_settings` + `screen_shop`: chụp lặp lại cho kết quả giống hệt, load/save không
  đổi gì thì pass, 12 kiểu đột biến đều bị bắt đúng luật.
- `ui-visual-reviewer` có `phase: "D"`: lock report phải `ok`, layout so với ảnh Phase C không xê dịch, art/FX chấm
  theo ArtStyle §11 (fill phẳng của wireframe không phải art direction), motion đọc code.
- Backlog loop **self-heal** (`run-backlog-loop.sh` + `run-backlog-loop-core.ps1`, mặc định bật): iteration kết thúc
  mà task chưa xong (block token, `manual intervention required`, crash, watchdog kill, silent end) không còn dừng
  loop — iteration sau chạy **recovery mode** trên đúng task đó (brief lỗi `logs/backlog-loop/recovery-*.md`, model
  `--recovery-model` opus/xhigh, budget fix mới cho mọi cổng); quá `--max-recoveries` (3) thì **park** task
  (`backlog-ops.py park`: partial work cất ở `refs/backlog/parked/<NNN>` rồi gỡ khỏi tree, task xuống cuối TODO) và
  chạy task khác. Usage/session limit → ngủ tới giờ reset (`--max-usage-wait-minutes` 600); lỗi API tạm thời → 6 lần
  retry (30s nhân đôi, trần 15 phút) rồi chờ từng nấc 30 phút; 403 hết quota org → `--max-quota-retries` 5;
  `TASK_BUSY` → chờ session kia; `EDITOR_REQUIRED` → mở/restart Unity qua skill `restart-unity`; DONE thiếu receipt
  reviewer → iteration audit hậu kiểm. `--no-self-heal` / `-NoSelfHeal` = hành vi cũ.
- **Một consumer / clone + resume có journal** (`backlog-ops.py lock|resume|checkpoint|shipped|park|task-commit`,
  state ở `$BACKLOG_ROOT/runs/`): loop lease, task claim theo process agent, run chết giữa chừng được `resume` từ
  `partial_work` + checkpoint thay vì làm lại mù; task DONE mà chưa commit là ship-pending và được ship trước.
- Task nhiều iteration: `TASK_CHECKPOINTED` + `AGENT_ITERATION_DEADLINE` trong prompt (`--max-checkpoints` 6).
- run-backlog SKILL §1c–1f (ship recovery, resume, checkpointed exit, recovery iteration), *Autonomous decision
  policy*, block report; `execute-backlog-tasks` kiểm `lock status` trước khi bật loop.
- Test: `tests/test_backlog_concurrency.py`, `tests/test_backlog_park.py`.

**Changed**
- `run-backlog`: dòng **Phase D exception** ở STEP 5b / preflight / 6 / 7 / 7.5 — lỗi chỉ do output của Phase D thì
  revert Phase D rồi chạy lại cổng đó thay vì dừng bằng block token.
- `sync-agent-system.sh`: `TEMPLATE_AHEAD` + `TEMPLATE_ONLY_TESTS` — sync từ upstream không còn âm thầm xoá phần
  template đang đi trước (Phase D) và test chỉ có ở template.
- `create-ui` SKILL, `new-ui-guide` (§3 bảng phase, §5 bước 3b, hard checklist "Designer pass"), `commands/new-ui`
  (bước 6b, cờ `polish=off`), `new-feature` §7, `new-package` + `new-package-guide`, `ui-mcp-playbook` (template spawn
  reviewer phase D), `run-backlog` STEP 5.0, `_TEMPLATE_WF.md`, `refactor-ui` (CREATE bỏ Phase D vì đã có designer
  pass riêng), `ArtStyle.template.md`, `CLAUDE.md`: nối Phase D vào mọi đường dựng UI.
- Ship fence **không dùng trailer**: commit STEP 9 giữ đúng style push-in-session (không `Co-Authored-By`, không
  trailer); STEP 9e ghi tree đã stage (`checkpoint <NNN> --step commit --tree "$(git write-tree)"`) ngay trước
  `git commit`, nên run chết giữa commit và `shipped` vẫn được nhận ra là đã commit (theo nội dung) — không commit lần
  hai. Controller tìm commit của task qua `backlog-ops.py task-commit`.
- Push thất bại ở STEP 9e vẫn **dừng loop** kể cả khi bật self-heal (nhánh lệch là việc của dev).

**Fixed**
- Bash loop phân loại lỗi CLI không phân biệt hoa thường như bản PowerShell ("Session limit reached" trước bị coi là
  crash thay vì chờ reset; "Manual intervention required" viết hoa trước không được tính là block).

## 2026-10-07

**Added**
- `DefaultSetup/.claude/skills/create-sfx/` — skill tạo SFX tổng hợp 100% bằng code (numpy + scipy, 26 recipe ×
  10 nguyên tố): âm UI (click, popup, coin, reward, level up…) và gameplay (bắn, trúng, nổ, sét, băng vỡ, phép, aura
  loop). Master về LUFS theo chuẩn mobile (+ `offset` của game), QA tự động (độ to, cụt đuôi, click, onset trễ, mất
  tiếng trên loa điện thoại, chồng âm khi cảnh đông), ảnh review waveform + spectrogram cạnh âm gốc của game + file
  nghe A/B. Xuất WAV + `.meta` (Vorbis, Decompress On Load, giữ GUID khi làm lại) vào `<sfxRoot>/<Name>/`, gắn thẳng
  vào field `SoundConfig` (`--config OpenPopup`…) hoặc vào list `SoundPlayController` của `com.ezg.audio` trên prefab
  (`--prefab`, pool biến thể + cooldown theo `--event fire|shot|hit`, `--play-on-enable`). Không sửa C#.
- `ArtStyle.template.md` §6c SFX — slot trống cho bản sắc âm của game + khối ```` ```sfx-style ```` (`default`,
  `allow`, `bundle`, `offset <kind>`, `ref <kind>`) mà `create-sfx` đọc bằng script, bảng "Âm đã duyệt"; bước SFX
  trong § Bootstrap.
- `project-profile.json` / `project_profile.py`: key `sfxRoot` (mặc định
  `Assets/_Project/Visual/ArtAsset/Shared/Sounds/Generated`), `soundConfigAsset`, `sfxEventFields` (list theo event
  trên component âm riêng của game; trống = `SoundPlayController._soundCustomList`).
- `DefaultSetup/.claude/skills/create-vfx/` — skill tạo VFX: flipbook phát sáng vẽ 100% bằng code (Pillow, 19 recipe ×
  9 nguyên tố + dải màu riêng của game), QA tự động, rồi dựng prefab Unity từ spec JSON theo khuôn của quy chuẩn
  `game-vfx` (root điều khiển → `containers` → lớp `<vai>_ab[_n][_sec]`, tên `fx_<nhóm>_<tên>`, texture
  `FX_TX_<Tên>_<cột>x<hàng>` ASTC 4×4, material chung `_mat_ab`, `FXEffect` + stop action Callback khi project có module
  GameVFX, không thì Disable cho pool). Kit Unity (`VfxPrefabBuilder` + asmdef `Ezg.VfxKit.Editor`) được skill cài vào
  `<sourceRoot>/Editor/VfxKit/` khi dùng lần đầu; có `Describe`, `RenderFrames` trên nền tối / sáng của game,
  `EnsureSortingLayers`. Cổng: game không frame-by-frame (brief 4.7) thì skill dừng.
- `ArtStyle.template.md` §6b VFX — slot trống cho style hiệu ứng của game + khối ```` ```vfx-style ```` (`default`,
  `allow`, `layers`, `grounds`, `ramp <nguyên tố>`, `ref <kind>`) mà `create-vfx` đọc bằng script; dòng §11 #9 chấm FX
  cạnh `ref`.
- `project-profile.json` / `project_profile.py`: key `vfxRoot` (mặc định `Assets/_Project/Visual/ArtAsset/Shared/VFX/Generated`).

**Changed**
- `game-vfx` SKILL.md: một dòng trỏ sang `create-vfx` khi cần flipbook mới ở game có frame-by-frame.
- `create-vfx` SKILL.md: một dòng trỏ sang `create-sfx` cho âm đi kèm hiệu ứng; rule `art-style` áp cả khi sinh SFX.

## 2026-10-06

Project mới sinh ra không còn dấu vết của các game cũ mà template được ghép từ đó, có sẵn mọi skill AI
của catalog, và có một lối setup duy nhất: `/setup-project` → cửa sổ `Ezg > EzgKit` 1.0.

**Added**
- `DefaultSetup/.claude/skills/setup-project/` — skill `/setup-project [id|status|all|artstyle]`: kết nối đúng
  Editor qua Unity MCP, mở cửa sổ EzgKit đúng mục, in trạng thái từng mục từ `EzgKitApi.GetStatusJson()`,
  dry-run → diff → Apply khi dev đưa giá trị trong chat, và làm phần AI theo `requests` (soạn `ArtStyle.md`
  theo § Bootstrap, kiểm tra link localize). Khai trong bảng command + danh sách out-of-band của `CLAUDE.md`,
  thêm mục 1b ở `GETTING-STARTED.md`, và một dòng `[ACTION]` ở cuối `bootstrap.sh` / `bootstrap.ps1`.
- 7 skill chuyển từ `templates/AIFeatures/Skills/` vào `DefaultSetup/.claude/skills/` (git mv, id catalog
  giữ nguyên `Skills/<name>`): `auto-clear`, `blender-rig-animate`, `game-animation`, `game-vfx`,
  `refactor-ui`, `restart-unity`, `ui-motion`. `AIFeatures/Skills/` giờ trống; `publish-ai-features` vẫn là
  skill maintainer, cố ý không ship.

**Changed**
- `game-vfx` / `game-animation` docs: ~190 chỗ nhắc tên game, studio, nhân vật của bên thứ ba được viết lại
  thành mô tả trung tính (theo rule `no-external-game-refs`); số liệu, thứ tự và số trích dẫn `[n]` giữ nguyên,
  URL có tên game bị bỏ.
- `ezg.base.features.unitypackage` (43,5 → 17,2 MB, 767 → 706 entry) và `ezg.base.visuals.unitypackage`
  (138 → 48,6 MB, 1170 → 720 entry) được dọn sạch phần còn sót của các game cũ:
  - xoá 397 asset không còn ai dùng hoặc thuộc gameplay cũ (cả thư mục `_Recovered`, nhân vật/quái, anim
    booster/box/screw/boss-chest/gacha, icon tiền tệ không tồn tại, prefab battle/stage/booster/upgrade/gacha,
    font trùng, ảnh logo/splash của game khác, dump PSD layer);
  - 40 ảnh mang nhận diện game cũ (logo, splash, 12 avatar, frame "chef", NPC, mascot, icon đồ ăn/trang bị,
    coin có biểu tượng cũ) thay bằng placeholder trung tính cùng kích thước, cùng GUID/meta;
  - 81 asset còn dùng dời ra khỏi `_Recovered` và đặt tên trung tính (`Shared/Textures/{Buttons/Flat,Tooltip,
    Icon/...}`, `Features/.../Visuals/...`); icon tiền tệ đổi thành `currency_<id>` cho khớp loader
    `Currencies/currency_<id>` (trước đây không bao giờ load được);
  - Home bỏ 6 nút tính năng không có trong template (video bonus có mascot Spine, infinity pack, piggy bank,
    starter pack, task, daily reward) + nút test noti; màn cheat bỏ 10 nút gọi method không còn tồn tại;
    loading bỏ con quái chạy + HeroGroup + video intro + nested prefab bị missing;
  - UnityEvent: 81 persistent call trỏ lại đúng type, 25 call mồ côi bị xoá; reserialize 280 asset + xoá
    override thừa ở 88 prefab nên không còn namespace của game cũ trong YAML; 223 reference treo (sprite của
    game cũ chưa từng được ship) được gỡ — 0 GUID dangling;
  - 29 script bỏ dead code của game cũ (hero/skill/pet/map/enemy, infinity x2 gold, booster, starter pack,
    piggy bank, recipe…), CSV `GeneralConfig` / `ResourceExchange` bỏ cột tương ứng, `RemoveAdsPack` không
    còn thưởng tiền tệ id 5–8, `DailyDealsPack_1` có product id riêng và header hợp lệ;
  - bundle name cũ (`tutorial__tutorials`, `packages__openning_pack`, `events__petal_plate_party`) bị gỡ.
  - `PlayerResource.AddCurrency` không còn cộng Energy 2 lần (kẹp số đang có về trần rồi cộng đúng một lần);
  - màn cheat: ô nhập số lượng (trước trống vì placeholder mất font) + 3 nút Add Gold / Add Gem / Add Energy nối
    `ChooseX()` → `AddResource()`, bỏ ô `CheatScene` mồ côi.
  `unity-template.json` + `asset-catalog.json` mang sha256 mới (`c809525a…` features, `9b770f7a…` visuals) —
  **upload 2 file lên R2 trước khi push** (xem `README.md` › upload template assets), nếu không builder lệch sha.
- `com.ezg.ezgkit` 1.0.0 (package, xem CHANGELOG của package): UI viết lại bằng UI Toolkit, thêm trang
  Thông tin dự án / Ads & Privacy / Gói bán / ArtStyle / Localization, ghi đúng `AppSecretsConfig`, API cho Claude.
- `AIFeatures/README.md`: `installedByDefault` chỉ là metadata (Feature Hub không đọc cho AI item).
- `ezg.base.default.unitypackage` (legacy, tab Unity Packages) build lại từ DefaultSetup mới (`5d36c90d…`).

## 2026-10-05

Mỗi game giờ có một nguồn chuẩn art style, `.claude/docs/ArtStyle.md`, và mọi skill/agent ra quyết định
hình ảnh đọc nó trước khi chọn màu, sprite, bố cục hay sinh art. Trước đây agent tự suy style từ tên game
và từ "màn gần nhất", nên rework hay lệch style và màn lệch lại thành mẫu cho màn sau.

**Added**
- `docs/ArtStyle.template.md` — khung điền art style: palette token, kit UI, bố cục, chữ, icon/hero art
  (kèm prompt AI nền), motion, màn mẫu, hướng đã bị loại, § Bootstrap để agent rút bản nháp từ art có sẵn.
  Template chỉ ship khung; `ArtStyle.md` là file **của project** và không bao giờ bị cập nhật ghi đè.
- `rules/art-style.md` — mọi quyết định visual bám ArtStyle.md; phản hồi duyệt/chê của dev ghi vào đó.
- `scripts/art-style-board.py` — dựng board ảnh `docs/ArtStyle/*.png` từ thư mục kit khai trong
  ArtStyle.md (đọc được cả PSD qua `psd-tools`), để agent nhìn thấy house style.
- `bootstrap.sh` / `bootstrap.ps1` bước 5/5 — copy khung thành `ArtStyle.md` khi project chưa có, nhắc dev điền.

**Changed**
- `refactor-ui`, `create-ui`, `new-ui-guide`, `mockup-drafter`, `ui-visual-reviewer` (thêm tiêu chí "khớp
  ArtStyle" và cho phép block khi vi phạm), `/gen-icon` (dùng prompt style của project thay vì prompt
  sticker cố định), `/ui-mockup`, `ui-review.py` (prompt regenerate), `psd-to-feature` (font khoá theo
  ArtStyle thay vì `TiltWarp2` viết cứng), design-pipeline 05 — đều đọc ArtStyle.md.
- `agents-update.sh` không coi `docs/ArtStyle.md` + `docs/ArtStyle/` là orphan (`--prune` không xoá);
  `sync-agent-system.sh` không bao giờ kéo ArtStyle của upstream; catalog AI loại trừ `Docs/ArtStyle`.

## 2026-09-23

**Fixed**
- `ezg.base.features.unitypackage` — `simple_message_template` không xuống dòng: root dùng `ContentSizeFitter` PreferredSize theo chiều ngang nên text dài tràn ra ngoài màn hình. `SimpleMessageController.FitWidth()` giờ khoá width bằng bề ngang root canvas khi text vượt quá, text ngắn vẫn ôm theo nội dung; padding trái/phải của `HorizontalLayoutGroup` 20 → 50 px. Chỉ thay 2 entry (`SimpleMessageController.cs` `dfbb9c11…`, `simple_message_template.prefab` `a62850de…`), 765 asset còn lại giữ nguyên byte; `sha256 6ec2a9d1… → a7cf4e88…` ở cả `unity-template.json` và `asset-catalog.json`.

## 2026-08-24

**Added**
- Mỗi cửa sổ terminal mà backlog loop mở ra cho một task giờ mang tên `[Tên project] - [Tên task]`, nên chạy loop dài không còn phải đoán cửa sổ nào đang làm task nào. Áp dụng cho cả macOS (`run-backlog-loop.sh`) và Windows (`run-backlog-loop-core.ps1`); tên project lấy từ `.claude/project-profile.json`. Chạy `--inline` thì đổi tên chính cửa sổ đang chạy theo từng task, xong loop trả về `[Tên project] - Backlog Loop`.

## 2026-08-22

Toàn bộ nội dung template chuyển sang phân phối qua gateway có xác thực Google: chỉ tài khoản `@easygoing.vn` mới tải được manifest, asset, DefaultSetup, feature catalog và package `com.ezg.*`.

Bước giải nén `.unitypackage` cũng được viết lại: nhanh hơn vài trăm lần và có tiến trình thật thay vì một dòng đứng im.

**Added**
- `build_unity_template.logic.sh` — đăng nhập Google bằng device pairing: xin mã ở `/auth/device/start`, mở trình duyệt, poll `/auth/device/poll` cho tới khi có session token. Token cache ở `~/.ezg/credentials.json` (chmod 600), lần chạy sau dùng lại. Mỗi lần chạy đều hỏi lại server (`/auth/whoami`) chứ không chỉ nhìn hạn trong token — admin thu hồi là có tác dụng ngay ở build kế tiếp.
- `build_unity_template.logic.sh` — `write_upmconfig()` ghi `~/.upmconfig.toml` (`[npmAuth]` + `alwaysAuth = true`) để chính Unity xác thực được với scoped registry khi resolve `com.ezg.*`. Giữ nguyên entry của registry khác trong file.
- Cờ mới: `--login` (đăng nhập rồi thoát, không build), `--logout` (thu hồi phiên của máy này), `--no-auth` (bỏ qua xác thực, chỉ dùng được với `--template-file` + `PackageTemplate/` có sẵn). Biến môi trường: `EZG_TOKEN` (service token cho CI, không mở trình duyệt), `EZG_GATEWAY_URL`, `EZG_SKIP_AUTH`.
- Đăng nhập chạy **trước** prompt hỏi tên project, không phải sau. Trước đó người double-click `.command` chỉ thấy `Project name:` và tưởng builder không hề bắt xác thực; ngoài ra bắt gõ tên project xong mới báo "không có quyền" là phí công của họ.
- Chạy không có terminal (CI/headless) mà chưa đăng nhập thì dừng ngay kèm hướng dẫn, thay vì in mã xác thực không ai đọc được rồi poll đủ 10 phút. `EZG_TOKEN` sai cũng fail ngay lập tức.

**Fixed**
- `build_unity_template.logic.sh` — giải nén `.unitypackage` chậm gấp hàng trăm lần vì đọc ngẫu nhiên trên một gzip stream. Trong `.unitypackage` thứ tự các entry của mỗi GUID là `asset.meta` → `asset` → `pathname`, nhưng code đọc `pathname` trước rồi mới quay lại `asset`; mỗi lần lùi như vậy Python phải tua về byte 0 và giải nén lại toàn bộ archive, tức O(số asset × dung lượng). Đo trên máy dev: `ezg.base.visuals` (132 MB) mất **10 phút**, `ezg.base.features` (42 MB) mất 43 giây, `TinySauce` (19 MB) mất 26 giây. Giờ đọc hai lượt tuần tự (`tarfile` mode `"r|gz"`: lượt 1 lấy `pathname`, lượt 2 ghi asset), không seek lùi lần nào — cùng bộ 5 package trên đi từ ~11 phút xuống **2,5 giây**, output byte-identical (kiểm bằng `diff -r`). Nhánh PowerShell (máy Windows không có Python) dùng `tar.exe` giải nén sẵn ra temp nên không dính lỗi này.
- `--logout` giờ xoá luôn entry registry trong `~/.upmconfig.toml` (giữ nguyên entry của registry khác, file trống thì xoá hẳn). Trước đây nó để lại token đã bị thu hồi, khiến Unity resolve package fail bằng một lỗi 401 trần trụi.
- Khung thông báo đăng nhập bị lệch mép phải: `printf` căn lề theo **byte**, mà chữ có dấu tiếng Việt là nhiều byte. Bỏ mép phải thay vì cố đo bề rộng hiển thị trong bash.

**Changed**
- Bước `[n/132] Extracting .unitypackage` giờ có tiến trình thật thay vì một dòng đứng im: một dòng tự vẽ lại tại chỗ, hiện số asset `x/y`, thanh bar và đường dẫn file đang ghi. Cửa sổ hẹp thì bar rụng trước, rồi tới đường dẫn — dòng không bao giờ được phép xuống hàng, vì dòng đã wrap thì `\r` chỉ tua lại được hàng cuối và để lại rác trên màn hình. Khi stderr không phải terminal (CI, pipe ra file) thì đổi sang nhịp 5 giây một dòng: in mỗi asset một dòng sẽ là mấy nghìn dòng và chôn mất các cảnh báo GUID trùng ngay bên dưới. Áp dụng cho cả nhánh Python lẫn PowerShell.
- Phiên đăng nhập dùng cửa sổ **6 tiếng không-hoạt-động** (trần tuyệt đối 30 ngày), không phải hạn cứng. Ba chỗ tự gia hạn: builder khi chạy, launcher của project **trước khi** mở Unity, và Feature Hub mỗi lần domain reload. Thứ tự ở launcher là bắt buộc — Package Manager đọc token lúc tiến trình Unity khởi động và không tự đăng nhập lại được, nên gia hạn từ trong Editor là đã muộn cho lần resolve đầu tiên. Xem README mục "Thời hạn phiên".
- Hai file bootstrap giờ được publish lên `/boot/`, nên máy có bản cũ tự `curl` về được thay vì chờ ai đó gửi file. Đây là điều kiện cần sau khi tắt public access của bucket — bản cũ trỏ `pub-*.r2.dev` đã ngừng chạy.
- `~/.ezg/refresh-session.sh` + `.ps1`: helper gia hạn dùng chung cho mọi project, builder sinh ra mỗi lần đăng nhập thành công. Một bản cho mỗi máy thay vì một bản cho mỗi project, để sửa lỗi là mọi project hưởng.
- `build_unity_template.sh` **và `build_unity_template.command`** (bootstrap macOS double-click — file riêng, không phải symlink) tải build logic từ `…workers.dev/boot/…` thay vì `pub-*.r2.dev`. Route `/boot/` cố ý để public: bootstrap chưa có token khi chạy, và file logic không chứa secret — thứ phải có token là payload mà nó tải sau đó. **Máy đang dùng bootstrap cũ cần thay file này một lần** trước khi tắt public access của R2 bucket.
- `unity-template.json`, `asset-catalog.json`, `features/index.json` + `features/M001/catalog.json`: mọi URL thuộc storage của mình đổi sang `…/template/…` của gateway. URL bên thứ ba (8 gói Firebase trên `dl.google.com`) giữ nguyên.
- `download_template_file()` chỉ gắn `Authorization: Bearer` khi URL thuộc gateway; host khác không bao giờ nhận token.
- `scripts/upload-unity-template-assets.mjs` — `--update-urls` re-home cả entry không có file local (trước đây giữ nguyên URL cũ, tức 22/24 file sẽ vẫn trỏ về địa chỉ sắp ngừng phục vụ). Danh sách base "của mình" cấu hình qua `UNITY_TEMPLATE_OWNED_BASE_URLS`.

## 2026-08-07

Nối agent system vào builder: project sinh ra đã personalize và bootstrap sẵn, thay vì bàn giao một `.claude/` còn nguyên placeholder và bắt dev tự chạy 1 lệnh mới dùng được.

**Added**
- `build_unity_template.logic.sh` — `personalize_default_setup()`: điền tên project vừa hỏi ở prompt vào `.claude/project-profile.json` (`projectName`, `solutionFile`, `gitConfigPrefix`), `CLAUDE.md` (`[Project Name]`) và `.mcp.json` (`GITLAB_PROJECT_ID`). `gitConfigPrefix` = tên viết thường bỏ ký tự không phải chữ-số (git không cho section name có dấu cách); tên project là input người dùng nên được escape trước khi vào `sed`.
- `build_unity_template.logic.sh` — `bootstrap_agent_system()`: chạy `.claude/scripts/bootstrap.sh` của chính project (link view `.agents/`, `git init`, `backlog-ops.py init`, sinh UI kit). Chạy sau lần `apply_default_setup` cuối — bootstrap tạo link `.agents/`, apply sớm hơn sẽ copy đè lên. One-shot, best-effort, và có backstop trong EXIT trap để build hỏng giữa chừng vẫn để lại project dùng được.
- `EZG_GITLAB_GROUP` — điền nửa group của `GITLAB_PROJECT_ID`. Không set thì giữ nguyên chữ `YOUR_GROUP`: nửa project thì builder biết, group là chuyện của org, đoán ra một path sai trông-như-đúng còn tệ hơn để trống.

**Changed**
- `apply_default_setup_extras()` giữ lại `.claude/project-profile.json` + `.mcp.json` nếu project đã có. Hai file này là config riêng của project, seed một lần; `apply_default_setup` chạy tới 3 lần mỗi build và force-copy cả `DefaultSetup/`, nên trước đây lần copy thứ hai sẽ trả placeholder về và xoá sạch phần dev đã tinh chỉnh. Phần còn lại của `.claude/` vẫn refresh như cũ.
- `DefaultSetup/CLAUDE.md` §0 + `.claude/docs/GETTING-STARTED.md` §1–2: bootstrap giờ là bước **đã chạy sẵn** cho project sinh từ builder; lệnh chạy tay còn dùng cho clone sang máy khác và sửa checkout hỏng.

**Fixed**
- Project sinh **bên trong** một git repo khác (builder nằm trong checkout — chính repo template là một ví dụ) trước đây bị bootstrap gắn nhầm vào repo cha: backlog rơi vào `.git/backlog/` của cha và loop commit lên nhánh của cha. Builder giờ so `git rev-parse --show-toplevel` với project (so path đã resolve symlink, vì trên macOS `/tmp` là link tới `/private/tmp`) và `git init` cho project trước khi bootstrap.
- `apply_default_setup_extras()` bỏ qua hẳn `.agents` khi copy. Link view là việc của `bootstrap_agent_system()`, nhưng vòng copy chỉ loại trừ `ProjectSettings`, nên build chạy trên `DefaultSetup/` **local** vẫn bê nguyên link view đang nằm ở đó vào project (bootstrap sửa lại sau, nên kết quả cuối vẫn đúng — chỉ là thừa và sai thứ tự). Bản tarball xuất bản đã `--exclude=.agents` nên đường ship không dính; giờ hai đường khớp nhau do chính đoạn code này, không còn phụ thuộc vào việc script upload có loại trừ hay không.
- `DefaultSetup/CLAUDE.md`: 10 link có nhãn `.agents/...` nhưng href trỏ `.claude/...`. Cả hai đều mở được (link view resolve), nhưng nhãn ngược với chính quy ước file này công bố ở mục Source of truth (`.claude/` là canonical, chỉ edit ở đó). Nhãn giờ khớp href; 7 chỗ nhắc `.agents/` trong văn xuôi là mô tả link view nên giữ nguyên.

## 2026-08-05

Đợt cập nhật lớn: rebase toàn bộ nội dung Unity + AI tooling của template theo project `Tank` sau khi nó được refactor thành "template thuần, không gameplay".

**Added**
- `DefaultSetup/ProjectSettings/` nay ship thêm `ProjectSettings.asset`, `QualitySettings.asset`, `GraphicsSettings.asset` và `ProjectVersion.txt` (pin **Unity 6000.3.16f1**) — trước đây chỉ có `TagManager.asset` + `EditorBuildSettings.asset`, nên mỗi project init ra lại tự sinh graphics/quality settings khác nhau. `ProjectSettings.asset` đã được sanitize: `productName` → `Unity Game Template`, `productGUID` → zero; `companyName`, keystore, `appleDeveloperTeamID`, `cloudProjectId`/`organizationId` vốn đã rỗng ở nguồn.
- `ezg.base.features.unitypackage` nhận thêm 6 file lẻ ở gốc `Assets/` trước đây không thuộc package nào: `Editor/DisableBitcode.cs`, `Editor/SpineSettings.asset`, `ProjectSettings/UI{Effect,Particle,SoftMask}ProjectSettings.asset`, `Resources/BillingMode.json`.
- Khôi phục **283 asset art** bị mất GUID (sprite/texture/font/material/shader) từ các project nguồn `a004_temp` / `m1` / `sm006`, giữ nguyên GUID nên prefab tự bind lại mà không phải sửa YAML. Art thuộc UI kit dùng chung về đúng chỗ cũ (`Visual/ArtAsset/{Layer Lab,Shared,Fonts,UI/common,…}`); phần còn lại nằm dưới `Visual/ArtAsset/_Recovered/` để dễ truy vết và sắp xếp lại sau.

**Changed**
- `ezg.base.features.unitypackage`: 817 → **767 entry** (`sha256 6ec2a9d1…`). Bỏ 60 entry gameplay-specific (HomeScene infinite-scroll/streak controllers, Shop Store data của game cũ, `_Shared/RpgStats/*`, `GameData/Core/ItemMerge*`, `GameCheat/AdminToolManager/SaveFoundElement`, `UnlockFeature` bản `_old`, `TestScene.unity`…), thêm 5 entry mới (`TemplatePurchaseHooks`, `PsdToUnityConfigCollection`, `UIFrameworkAdapter`, `tool_tip_item.prefab`, `AdsConfig.asset`) + 6 file lẻ nói trên.
- `ezg.base.visuals.unitypackage`: 1219 → **1170 entry**, 148,879,275 → **138,412,922 B** (`sha256 2f44b358…`). Bản cũ trên R2 là bản 21/06/2026 — có từ *trước* đợt refactor và chứa toàn bộ VFX/material của merge-game (`vfx_impact_merge_*`, `speed_boost`, `sandglass_boost`, `unlimit_energy`, `Materials/{Block,BoxTape,Booster,Missiles,Cup,Freeze}`) cùng hệ thống `SoftTut` (kèm `.cs`). Bản mới bỏ hết, thêm Layer Lab UI kit + art khôi phục.
- `ezg.base.default.unitypackage`: 368 entry, 473,659 → **822,530 B** (`sha256 c92ff146…`), do 4 file ProjectSettings mới.
- `DefaultSetup/`: đồng bộ 23 file AI tooling từ Tank (8 `.claude/commands`, 2 `.claude/rules`, 1 `.claude/docs`, 9 SKILL/reference, `CLAUDE.md`, `.mcp.json`). `CLAUDE.md` mô tả đúng hiện trạng: `DataManager.Generated.cs` + `CsvAssetDir.cs`, danh sách collection và module PlayerData thật, ~280 script, nêu rõ template **không ship gameplay bucket** nào.
- `TagManager.asset` lấy từ Tank: giữ layer `ui_hide_by_cheat` @ index 8 (bắt buộc — `FeatureBaseController.cs:276` gọi `ChangeLayerUI(GameConstant.LayerUIHideByCheat)`, chưa khai thì `LayerMask.NameToLayer` trả `-1` và Unity báo lỗi), nhưng **xoá 4 tag rác** của game cũ (`button_shop`, `button_level_to_level_pass`, `button_build_up_goal_home`, `button_play`) — đã verify 0 tham chiếu trong `.cs` lẫn `m_TagString` của prefab/scene.
- Gỡ khỏi `dependencies` (109 → **107**):
  - `com.ezg.rpg-stats` — code dùng nó (`_Shared/RpgStats/*`) đã bị xoá khỏi template.
  - `com.ezg.fast-script-reload` — `EnableExperimentalAddedFieldsSupport` mặc định **bật** và chỉ tắt được qua `EditorPrefs` (per-máy, không đi kèm project), gây `HarmonyLib … mprotect returned EACCES` mỗi lần domain reload trên Apple Silicon. Ai cần thì tự thêm rồi tắt tay ở `Window → Fast Script Reload → Welcome Screen → New Fields`.
- `scripts/sync-unity-template-deps.mjs`: cả hai package trên được thêm vào `SKIP_NEW_PACKAGES`. Nếu không, `AUTO_ADD_SCOPE = "com.ezg."` sẽ tự thêm chúng trở lại ở lần publish kế tiếp và việc gỡ trên trở thành vô nghĩa.

**Fixed**
- **324 → 60 GUID chết** (477 → ~70 cặp file × GUID; 189 → 39 file dính). Đây là hư hỏng có từ trước đợt refactor — prefab bê từ `m1`/`a004`/`sm006` mà không mang art theo — và bản `ezg.base.visuals` đang ship cũng dính y hệt, nên mọi project init ra trước bản này đều có UI template thiếu sprite.
- Xoá 49 file mồ côi (không asset nào tham chiếu, không nằm trong `Resources/`): 35 TMP font material (`Panton-ExtraBold *`, `Barlow-Black *`, `ARIAL`, `LiberationSans`, `TextMeshPro_Sprite`) trỏ vào atlas của font **không hề có trong project**; 12 `.mat`/`.controller` VFX di sản; và 2 asset `Visual/ArtAsset/Shared/Transition/Data/` (`UnityScreenNavigatorSettings.asset`, `Demo Scene UI Layer Setting.asset`) vốn là **missing script** vì chỉ phần `Transition/Shared/*.cs` được copy sang. Sau đợt này **không còn missing script nào**.
- `Visual/ArtAsset/UI/_Legacy/` đã được dọn: 18 asset (đều đang được tham chiếu thật) move sang `UI/common/{Badge,Button,Frame,Pattern}` kèm `.meta` nên giữ nguyên GUID; thư mục `_Legacy/` bị xoá.
- Skill `create-ui` không còn tham chiếu `TriggerTemplate` — prefab này đã bị refactor xoá khỏi Tank nhưng `SKILL.md` và `references/prefab-templates.md` vẫn hướng dẫn dùng. Không khôi phục nó từ bản R2 cũ vì bản đó kéo theo 23 GUID chết + 1 missing script và toàn bộ variant đều là của game cũ (`Employee`, `Shelf`, `BuyParkingSlot`, `Bus stop`…). 14 prefab template còn lại mà skill tham chiếu đã verify là tồn tại đủ.
- Gỡ khỏi `DefaultSetup/`: 4 script `ns-*.ps1`, `.claude/settings.local.json`, 7 file `.DS_Store` và thư mục rỗng `.claude/worktrees/`.

**Known issues**
- Còn **60 GUID chết** rải trong 39 file (17 features/scenes + 22 visuals) — không truy hồi được từ bất kỳ project nguồn nào. Gồm 28 `m_Sprite`, 25 `objectReference` (override sprite của prefab instance), 4 `target` (nested prefab), 1 shader và 1 `m_LightingDataAsset` (vô hại). Ảnh hưởng: một vài ô icon/sprite trong UI template hiển thị trống. Không có missing script, không ảnh hưởng compile. Nặng nhất: `TabHelper_NavigationBar_mainMenu` (10), `screen_shop` (8), `screen_save_found` (4), `shop_item_raw_pack` (4).
- Chưa có asset `LanguageData` nào trong template (`find Assets -iname "*LanguageData*"` → 0). 21 key đang được code gọi sẽ render ra raw key dạng `#common_key` trên UI. Giữ nguyên hiện trạng — project mới tự tạo bộ ngôn ngữ của mình.
- `ezg.base.features` và `ezg.base.visuals` **không độc lập**: `Assets/_Project/Visual/Ezg.Features.asmref` trỏ vào `Ezg.Features.asmdef` (24 file `.cs` trong `Visual/` compile thẳng vào `Ezg.Features.dll`), và `Ezg.Features.asmdef` reference `UnityScreenNavigator.Runtime` — asmdef này nằm trong `Visual/ArtAsset/Shared/Transition/`, tức thuộc gói **visuals**. Cài `features` mà thiếu/lệch phiên bản `visuals` thì `Ezg.Features.dll` không compile được. Hai gói phải luôn re-export và bump hash cùng lúc.

## 2026-08-03

**Fixed**
- `com.coffee.ui-effect` không cài được ("Repository does not contain a package manifest") — Tag `5.11.1` của UIEffect là một Unity project đầy đủ, `package.json` nằm ở `Packages/src` chứ không ở root. Bổ sung `?path=Packages/src` vào git URL.
- Project init từ template không compile được: `error CS0246: The type or namespace name 'UIShadow' could not be found` tại `Assets/_Project/Editor/Shared/PsdLayerImporter.cs` — UIEffect v5 đã chuyển `UIShadow`/`UIGradient`/`UIShiny` ra `Samples~/v4 Compatible Components/` (thư mục `Samples~` không được Unity compile), trong khi `PsdLayerImporter.cs` và 6 prefab trong `ezg.base.features.unitypackage` vẫn dùng API v4. Bổ sung sample "v4 Compatible Components" (`Assets/Samples/UI Effect/5.11.1/`) vào `ezg.base.features.unitypackage`, giữ nguyên GUID gốc nên prefab tự bind lại (`UIShadow` = `0848bff1…`, `UIGradient` = `3fb48d82…`, `UIShiny` = `f19b7e22…`) và khớp 2 assembly `UIEffect`/`UIEffect-Editor` mà `Ezg.Editor.asmdef` đã tham chiếu sẵn.
- `asset-catalog.json` khai sai SHA-256 của `ezg.base.features.unitypackage` (`911b3683…`) so với file thật trên R2 → Feature Hub tab "Unity Packages" fail verify khi cài package này. Đồng bộ lại hash ở cả `asset-catalog.json` và `unity-template.json` (`181c8b18…`) và republish catalog.
- Init project mới báo `error CS2001: Source file '…/Assets/Plugins/Sirenix/Odin Inspector/OdinUpgrader.cs' could not be found` — `OdinUpgrader.cs` là script `[InitializeOnLoadMethod]` của Sirenix, chạy xong thì **tự xoá chính nó** bằng `File.Delete` thô (không qua `AssetDatabase`), nên Unity vẫn giữ file trong source list và compile fail 1 lần trước khi `AssetDatabase.Refresh(ForceUpdate)` của nó dọn lại. Lỗi tự khỏi nhưng hiện đỏ ở mọi lần init. Đã loại `OdinUpgrader.cs` khỏi `Odin Inspector 4.0.1.3.unitypackage` (47 → 46 entry, 46 entry còn lại byte-identical). An toàn vì upgrader chỉ dọn Odin đời cũ (`.mdb`, `Demos` giải nén cũ, `Odin Inspector/Scripts` compat layer) — fresh install không có; `SirenixAssetsPath` mà nó xoá vô điều kiện thì package không ship; không asset/script nào tham chiếu GUID `9a8a412f…`. `EnsureCorrectOdinVersion.cs` được giữ nguyên (nó rename các file `_tmp`).

## 2026-07-30

**Added**
- Thêm asset TinySauce-8.2.0 (Voodoo Sauce SDK) vào `asset-catalog.json` — SDK bên thứ ba, cài optional qua Asset Installer, file + catalog đã publish lên R2.

## 2026-07-17

**Added**
- Pipeline `/planning-system` theo hướng design-first — Hỗ trợ quy trình từ phân tích tính năng, viết thiết kế kỹ thuật đến phân bổ task theo thứ tự phụ thuộc và tiếp tục từ mapping artifact.
- Bộ công cụ UI mockup và review theo hướng spec-first — Tích hợp approval gate (cần người duyệt), visual reviewer và capability gate cho catalog để tránh đóng gói catalog của game gốc vào template.
- Bộ unit tests cho backlog và UI review — Kiểm thử tự động tính đúng đắn của mockup-promotion contract và các quyết định duyệt UI.

**Changed**
- Cải tiến backlog contract — Đổi tên file task thành `NNN-TIER-slug.md`, kiểm tra ràng buộc tier/dependency/mockup preflight, hỗ trợ `defer`, `Requires: unity-editor` và xử lý branch chung.
- Nâng cấp cơ chế loop runner và thông báo — Bổ sung trạng thái `VISUAL_BLOCKED`, `MOCKUP_BLOCKED`, `EDITOR_REQUIRED` và tiếp tục vòng lặp khi gặp task bị hoãn (`DEFERRED`).
- Chuẩn hóa và tổng quát hóa tài liệu hướng dẫn — Loại bỏ các đường dẫn đặc thù của dự án QUIVER/A004 và các giả định gameplay để giữ template độc lập.

**Fixed**
- Sửa lỗi đường dẫn DefaultSetup trong `backlog-ops.py` — Tìm đúng thư mục DefaultSetup khi chạy trong monorepo và tự động fallback kiểm tra `clone:<Prefab>` qua Assets khi chưa xuất catalog.

## 2026-07-09

**Added**
- `backlog-ops.py` — Kịch bản quản lý backlog tự động giúp chuyển đổi trạng thái và cập nhật `BACKLOG.md` nhất quán, tránh sai sót khi sửa bằng tay.
- `codegraph-doctor.sh` — Kịch bản kiểm tra trạng thái cài đặt CLI và cấu hình MCP CodeGraph trước khi làm việc với UI Catalog.
- Cổng kiểm thử tự động Runtime Smoke — Tích hợp bước chạy game ở Play Mode và kiểm tra lỗi qua Unity MCP server trong luồng xử lý backlog của agent.

**Changed**
- Đồng bộ hóa thao tác backlog qua script mới — Cập nhật các skill (`add-to-backlog`, `run-backlog`) và hướng dẫn trong `CLAUDE.md`, `BACKLOG.md` để sử dụng `backlog-ops.py`.
- Tối ưu hóa vòng lặp chạy backlog tự động — Cập nhật các script liên quan đến loop runner và script notify để hỗ trợ gửi thông báo trạng thái tin cậy hơn.

## 2026-07-02

**Added**
- `DefaultSetup/backlog/_TEMPLATE_WF.md` — Thêm template task hỗ trợ workflow-backed scaffolding.
- `DefaultSetup/.claude/scripts/run-backlog-loop.sh` — Thêm script loop runner hỗ trợ chạy backlog tasks tự động trên macOS/Linux.

**Changed**
- `unity-template.json` — Nâng cấp package `com.ezg.iap` lên phiên bản mới nhất `0.2.0`.
- Cấu hình nhánh phát triển (`branch model`) — Cập nhật branch `agent/dev` tự động lấy base branch hiện tại (`$BASE_BRANCH`) thay vì hardcode `develop`.
- Hỗ trợ task dạng hybrid — Cập nhật `_TEMPLATE_M.md`, `_TEMPLATE_L.md` và các skill liên quan hỗ trợ task kết hợp workflow scaffold và logic tùy biến.

## 2026-07-01

**Added**
- Cấu trúc dự án mẫu — Thêm quy tắc định nghĩa phân chia cấu trúc dự án (framework-standard vs gameplay độc lập) cùng cấu trúc thư mục chuẩn.

**Changed**
- Tinh gọn quy tắc Claude trong DefaultSetup — Rút gọn nội dung compile-validation và định dạng đầu ra (output-format) theo dạng tổng quát hóa, không mang tính dự án cụ thể.
- DefaultSetup CLAUDE.md — Liên kết thêm quy tắc cấu trúc dự án mới để Claude/Agent nắm bắt thông tin.

## 2026-06-30

**Changed**
- unity-template.json — Nâng loạt package Unity lên bản mới nhất chạy được Unity 6.3: addressables 2.7.2→3.1.0, animation.rigging 1.3.0→1.4.1, cinemachine 2.10.4→2.10.7, collab-proxy 2.9.3→2.12.4, formats.fbx 5.1.4→5.1.6, recorder 5.1.2→5.1.6, timeline 1.8.9→1.8.12, visualscripting 1.9.7→1.9.11.
- unity-template.json — Cập nhật package mob-sakai: com.coffee.ui-particle 4.11.2→4.13.2; com.coffee.ui-effect chuyển từ branch `#upm` sang pin tag 5.11.1.
- Publish lại manifest template lên R2 (`unity-template/latest.json`) để client nhận version mới; đồng thời đồng bộ com.unity.purchasing 5.3.1 khớp bản IAP v5.

## 2026-06-27

**Added**
- backlog/_GUARDRAILS.md — Thêm tài liệu định nghĩa chi tiết và cách kiểm thử cho các thẻ guardrails để chuẩn hóa quy trình review.

**Changed**
- unity-template.json — Cập nhật com.ezg.core lên 0.1.2 và com.ezg.featurehub lên 0.1.7.
- Tối ưu hóa backlog review loop — Chỉ chạy performance-reviewer khi phát hiện thay đổi nhạy cảm về hiệu năng, đồng thời tinh gọn prompt gửi cho reviewer để tiết kiệm token.
- Cập nhật các template task — Thay đổi các file mẫu L, M, S để tham chiếu tới danh sách guardrails chung trong _GUARDRAILS.md thay vì liệt kê inline.

## 2026-06-25

**Changed**
- CLAUDE.md Auto-Inject Rule — Bổ sung quy tắc trong run-backlog SKILL để ngăn chặn việc đọc lại CLAUDE.md nhằm tránh lãng phí tokens.
- Reviewer Models — Thay đổi mô hình AI thực thi cho các agent code-reviewer, performance-reviewer, và security-auditor từ Opus sang Sonnet để tối ưu thời gian chạy.

## 2026-06-24

**Added**
- backlog-preflight.py — bản port Python của preflight, chạy được trên macOS/Linux không cần PowerShell (JSON output giống hệt bản .ps1)
- backlog/ scaffolding — 5 task template (_TEMPLATE + XS/S/M/L) và 4 thư mục vòng đời pending/todo/in-progress/done
- .gitignore Unity generic (ignore Library/, builds, .agents/*, .codegraph/)
- LOCAL-ONLY MODE cho /run-backlog: tự bỏ qua git fetch/pull/push origin khi checkout không có remote

**Changed**
- Preflight trong skill + CLAUDE.md: hỗ trợ song song Windows (.ps1) và macOS/Linux (.py)
- dotnet build: bỏ hardcode tên solution → tự dò .sln trong repo root
- .mcp.json: GITLAB_PROJECT_ID → placeholder ezg-puzzle-space/PROJECT_NAME

**Fixed**
- Sai tên solution m1.sln trong skill run-backlog
- .agents/ từ bản copy stale → symlink trỏ về .claude/ (sửa đổi ở .claude/ tự lan sang)
