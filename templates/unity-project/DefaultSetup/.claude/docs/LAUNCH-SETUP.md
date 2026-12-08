# LAUNCH SETUP — phần NGOÀI gameplay của mọi game (định danh, key, ads, tracking, Firebase, IAP, build, QA) — bản đầy đủ của rule `launch-setup` (không nạp sẵn)

Áp cho mọi task chạm tới: bundle id / store app, key SDK / AppSecrets, quảng cáo, tracking, Firebase / Remote
Config, gói bán IAP, ký app / build / AutoBuild, BugHub / cheat, chuẩn bị lên store. Viết trung tính, không có số
riêng của game nào: dùng lại nguyên văn cho game khác được (file của base EZG — sửa ở monorepo `ezg-packages` rồi
`/publish-ai-features`; phần riêng của project → `.claude/project/overrides/docs/LAUNCH-SETUP.md`). Số / trạng thái riêng của từng game ghi ở `CLAUDE_PROJECT.md` của game đó.

**Thứ tự triển khai** (bước sau dựa vào bước trước): 1 Định danh → 2 Key → 3 Ads → 4 Tracking → 5 Firebase →
6 IAP → 7 Build → 8 QA → 9 Trước khi ship. Mục nào chưa xong thì ghi một dòng "còn thiếu" vào `CLAUDE_PROJECT.md`
(mục định danh store), không để trong đầu / memory riêng.

## 1. Định danh + store
- Tên, bundle id, icon, splash điền qua `/setup-project` (EzgKit). Android + iOS **cùng một bundle id**.
- App tạo trên Google Play Console + App Store Connect, rồi gắn vào dự án trên Project EZG (MCP `ezg-project`).
- Keystore Android / cert + provisioning iOS: server / script giữ, nằm trong file env gitignored. Không commit,
  không in ra, không xin ai dán vào chat.
- Link store + package trong `GameConstant` (`LinkStoreFree`, `LinkStoreIos`, `PackNameAndroidFree`…) thay hết placeholder
  của template (`com.company.game`, `idYOUR_APP_ID`); App Store ID khớp `AppSecretsConfig.iosAppId`. Không có bản premium
  thì để trống link / package premium (đừng để id mẫu).

## 2. Key + secrets
- Mọi key (MAX, AdMob, AppsFlyer, GameAnalytics, Facebook, URL Privacy / Terms) nằm ở `AppSecretsConfig`, điền
  từ sheet marketing qua EzgKit. **Không bao giờ dùng lại key của game khác.** Copy project thì soát lại hết.
- Key nào chưa có thì để rỗng và ghi vào "còn thiếu". Không điền key giả cho chạy được.
- URL Privacy / Terms là link web thật đang mở được, điền **cùng giá trị** ở `AppSecretsConfig` và consent flow của MAX
  (`ProjectSettings/AppLovinInternalSettings.json`). Thiếu Terms là consent GDPR không bật đúng được.

## 3. Ads
- MAX: SDK key + ad unit **cho cả 2 nền tảng**, AdMob App ID khớp manifest / Info.plist; mạng mediation bật trên
  dashboard MAX; `app-ads.txt` trên web dev; consent GDPR (CMP) + ATT trước khi tải ad.
- **Adapter mediation** cài bằng AppLovin Integration Manager → `Assets/MaxSdk/Mediation/<Mạng>/Editor/Dependencies.xml`,
  bản adapter khớp bản MAX SDK (game khác của studio cùng bản SDK thì lấy đúng bản adapter của game đó). Có AdMob App ID
  trong `AppLovinSettings` mà **chưa có adapter Google** = vô tác dụng (MAX chỉ ghi App ID vào manifest / Info.plist khi có
  adapter). Ngoài repo còn phải bật mạng + gắn ad unit của mạng đó vào từng ad unit MAX trên dashboard.
  Editor đang để platform iOS thì `mainTemplate.gradle` chưa có dòng adapter — bình thường, EDM resolve lúc build Android.
- **Consent**: `AppLovinInternalSettings.json` → `consentFlowEnabled: true` + Privacy + Terms URL + câu hỏi ATT
  (`userTrackingUsageDescription*`, bật localize); MAX tự thêm Google UMP lúc build. Kiểm trên máy với
  `debugUserGeography` = GDPR (nhớ trả về 0 trước khi ship).
- Mọi lần hiện ad đi qua MỘT cổng chung của game (không gọi SDK rải rác).
- Interstitial: có giãn cách, không bắn ở phiên / màn đầu, không bắn ngay sau một chạm hay giữa hành động, có trần
  mỗi phiên. Các ngưỡng đó là số config **+ khoá Remote Config** để chỉnh không cần build lại.
- Rewarded: người chơi tự chọn, nút có icon video, nói rõ thưởng gì; không có ad sẵn thì báo, không trừ lượt.
- Mua No Ads = hết inter (+ banner); rewarded vẫn giữ. Quyền No Ads nằm trong save và khôi phục được.
- Ad tự tải lại sau khi hiện / lỗi (backoff), không để kẹt trạng thái "không có ad".
- Doanh thu ad: `Revenue < 0` thì không gửi; số gửi dạng string bằng `CultureInfo.InvariantCulture`.

## 4. Tracking
- Theo rule `tracking-attribution` (thứ tự boot AF → GA trước bundle / ads / Firebase / IAP). Bộ event chuẩn gắn
  bằng skill `/game-tracking` theo file CSV event của game.
- AppsFlyer dev key + iOS App ID **của chính app**; GameAnalytics key cho **từng** nền tảng build; Facebook App ID
  + Client Token khớp manifest. Kiểm trên máy thật (AF debug log, GA Live feed, Meta Test Events), không phải Editor.

## 5. Firebase
- Project + app 2 nền tảng tạo bằng MCP `ezg-cloud` (`cloud_firebase_setup`); `google-services.json` +
  `GoogleService-Info.plist` của đúng app. Crashlytics bật; Remote Config có giá trị mặc định trong code.
- Mọi lời gọi Firebase bọc try-catch, có timeout; Firebase chậm / lỗi không được chặn boot hay chặn event AF.

## 6. IAP (gói bán)
- Product ID = `<bundle id>.<tên_gói>`, **giống hệt** trên Google Play và App Store. Bảng gói (id, loại, giá, tên,
  mô tả, nguồn trong game) để trong repo (vd `Tools/iap/README.md`) và khớp config trong game.
- Tạo / sửa gói trên store bằng MCP `ezg-project`: `preview_iap_import` → cho người duyệt xem → `import_iap_products`.
  Giá / tên hiện công khai → người duyệt chốt trước khi ghi.
- **Key kiểm receipt — chặn bán nếu thiếu, soát riêng từng mục (đừng gộp vào "đã có key SDK"):**
  - **Google Play license key** (Play Console → Monetize with Play → Monetization setup → Licensing) của **đúng app** →
    Unity IAP **Receipt Validation Obfuscator** → Obfuscate, sinh `GooglePlayTangle.cs` (thư mục `UnityPurchasing/generated/`).
    Thiếu / rỗng / key app khác → trên máy Android thật receipt không kiểm được: đơn treo pending, người chơi **trả tiền mà
    không nhận quà**, Google tự hoàn tiền sau 3 ngày. Editor bỏ qua bước này nên mua được trong Editor **không chứng minh gì**.
  - **`AppleTangle.cs`**: sinh cùng lần Obfuscate (không cần key riêng) — thiếu thì receipt iOS không kiểm được.
  - Copy project / tách bundle id: gỡ tangle của app cũ, sinh lại bằng key app mới; commit riêng, ghi rõ app nào.
  - Khoá phía server (trên Project EZG, MCP `ezg-project`, không qua chat): App Store Connect **In-App Purchase key (.p8)**
    + service account Play có quyền trên app — cần cho kiểm đơn / hoàn tiền / thông báo store.
  - Soát: hai file tangle có mặt và không rỗng, `git log` của chúng khớp app hiện tại; mua thử bằng tài khoản License testing
    (Play) / sandbox (iOS) **trên máy thật**, thấy nhận quà + đơn được consume / acknowledge.
- iOS: mỗi gói cần **ảnh review** (thiếu → `MISSING_METADATA`): chụp màn có gói → `create_iap_screenshot_upload` →
  `set_iap_screenshot`. Gói đầu tiên phải gửi review **kèm một bản build**. Bảng gói trong repo ghi luôn trạng thái từng store.
- Trước khi bán thật: hợp đồng Paid Apps + thuế + ngân hàng, mua thử sandbox / tester cả 2 nền tảng.
- Trong game: không hiện gói chưa có trên store; có Restore Purchases; mua lỗi báo rõ; đơn giao lại không cấp quà 2 lần;
  cấp thưởng trước, animation sau.

## 7. Build
- AutoBuild qua MCP `ezg` (`autobuild_setup` → `autobuild_sync_secrets` → `autobuild_schedule` / `autobuild_run`),
  hoặc build tay bằng script trong `Tools/` của repo. Không merge nhánh build ngược về nhánh release.
- Lịch build hằng ngày bật bằng `autobuild_schedule`; AutoBuild tự đặt version code / build number bằng biến CI trên nhánh build.
- Version code Android và build number iOS **lệch nhau là bình thường** (mỗi store đếm riêng) — đừng "đồng bộ" bằng tay;
  chỉ cần mỗi số luôn tăng so với bản đã upload lên đúng store đó.
- Mỗi build tăng version / build number. Đích mặc định: TestFlight + Google Play `internal`. **Không** đẩy production /
  submit review khi chưa có người duyệt yêu cầu rõ.
- Build xong soát app mở được trên máy thật (iOS: framework động nhúng đủ).

## 8. QA
- BugHub bằng `/bughub-setup`; máy test được mở cheat trong bản release qua `test_device_add` (MCP `ezg`).
- Mã project BugHub phải **trùng ở 3 chỗ**: `BugLoggerSettings.projectCode` (asset trong `Resources/`),
  `bugHub.projectCode` trong `.claude/project-profile.json`, `GameConstant.CheatGateProject` (trống = cheat chỉ mở trong Editor).
  Phía server: webhook / label GitLab gắn đúng repo của game, và cần **forum Discord** — chưa có forum thì bug chỉ thành
  GitLab issue, không có thread.
- Cheat / menu debug chỉ mở qua cheat gate, không lộ trong bản người chơi: **không** đặt console debug (vd IngameDebugConsole)
  hay bộ đếm FPS thẳng trong scene khởi động, kể cả để tắt sẵn — tạo / hiện khi cheat bật.

## 9. Trước khi ship
- Chạy `/validate-release`, sửa hết blocker, đọc cả dòng warn / "không kiểm được".
- IAP: hai file tangle (Google Play license key + Apple) đúng app — mục 6; thiếu là chặn ship.
- Tắt mọi cờ dev: xoá save mỗi build, cheat mặc định, log thừa, tốc độ test, key test / ad test, `debugUserGeography` của MAX.
- Soát placeholder template còn sót: `grep -rn "TODO: \[Setup\]"` trong `Assets/_Project/`.
- Store: Data safety (Play) + App Privacy (iOS) khai đúng SDK đang có, phân loại độ tuổi, listing + ảnh, URL Privacy.
- Thay đổi chạm save người chơi phải đọc được save cũ (không reset người đang chơi).

**Lý do:** mỗi game mới đều dựng lại đúng chừng ấy việc; sót một mục (key copy từ game khác, thiếu key iOS, gói chưa
tạo trên store, cờ xoá save còn bật) là mất install / mất doanh thu / bị store từ chối mà không ai thấy ngay.
