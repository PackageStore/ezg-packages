# Ezg Tracking

Engine analytics **game-agnostic**. Đẩy event + user-property sang **Firebase Analytics**, **AppsFlyer** và **GameAnalytics**, nhưng bản thân package **không biết gì** về game cụ thể: mọi event, field, và nguồn dữ liệu người chơi đều do project tiêu thụ tự cắm vào qua các *extension point*.

> GameAnalytics là **optional**: nằm ở assembly riêng, chỉ compile khi có define `EZG_GAMEANALYTICS`. Project không cài SDK vẫn build bình thường, mọi call GameAnalytics thành no-op. Xem [mục 5](#5-gameanalytics-sink-voodoo).

---

## 1. Trong package có gì (Runtime)

| File | Vai trò |
|---|---|
| `TrackingService` | Engine tĩnh. Gửi Firebase/AppsFlyer event + set user-property. Nhận payload theo 3 kiểu: **typed object** (public field → param), **`IDictionary<string,object>`** (zero boilerplate), hoặc **enum bất kỳ** (`ToString()` làm tên event). |
| `TrackingButtonController` (`Ezg.Tracking.UI`) | Component drop-in: gắn lên `Button`, click là bắn 1 Firebase event. Đặt tên event trong Inspector, không cần code. |
| `TrackingService` (nửa GameAnalytics) | Các hàm `SendGameAnalytics*` gửi event **typed** của GameAnalytics: business / resource / progression / ad / design / error. Tự queue khi SDK chưa init, tự sửa event id sai luật. |
| `CoreTracking` | 9 event **CORE** bắt buộc của mọi game EZG, tên / param / kiểu cố định theo sheet. Xem [mục 6](#6-bộ-event-core). |
| `ButtonClickTracker` (`Ezg.Tracking.UI`) | Bắn `button_click` cho mọi nút uGUI, không cần gắn component. |
| `GameAnalyticsEventId` | Sửa chuỗi cho hợp luật GameAnalytics (ký tự lạ → `_`, cắt 64 ký tự/phần, tối đa 5 phần ngăn bởi `:`). |
| `IGameAnalyticsSink` | Cổng giao tiếp với SDK. Implement thật nằm ở assembly optional; thay được bằng fake để test. |

Engine **không** tham chiếu player-data, không hardcode tên event của game. Ba điểm cắm để host project điền vào:

- `TrackingService.UserPropertyProvider` — `Func<object>` trả snapshot user-property; engine gọi trước mỗi Firebase event.
- `TrackingService.IsInitFirebase` — bật `true` **sau khi** Firebase init xong; trước đó mọi call Firebase là no-op an toàn. Conversion data AppsFlyer về trước mốc này được giữ lại và tự áp khi cờ bật.
- `TrackingService.IsAppsFlyerStarted` — bật `true` **ngay sau** `AppsFlyer.startSDK()`. Từ 0.3.0, event AppsFlyer chỉ chờ cờ này, **không** chờ Firebase (project chưa bật cờ thì giữ luật cũ: chờ `IsInitFirebase`). Xem [mục 3.1](#31-thứ-tự-boot-để-af--meta--ga-khớp-install).
- Các overload `SendFirebase<TEnum>` / `SendAppsFlyer<TEnum>` — gọi bằng enum riêng của game để có type-safety mà engine vẫn agnostic.

---

## 2. Peer requirements (project phải tự cài, package KHÔNG bundle)

| Dependency | Vì sao |
|---|---|
| **Firebase Analytics SDK** | `TrackingService` log qua `FirebaseAnalytics` (`Firebase.Analytics.dll`). Thiếu → không compile. |
| **AppsFlyer Unity SDK** | Dùng cho `SendAppsFlyer` / `SetUAProperties`. |
| **UniTask** (`com.cysharp.unitask`) | API `SendFirebase` trả `UniTask`. |

> Đây là plugin/asset import, không phải package trên registry, nên không khai báo trong `dependencies` — cài sẵn trong project trước khi dùng.

---

## 3. Quick start

```csharp
// 0) Ngay sau AppsFlyer.startSDK() — ĐẦU boot, xem 3.1:
TrackingService.IsAppsFlyerStarted = true;

// 1) Sau khi Firebase init xong:
TrackingService.IsInitFirebase = true;
TrackingService.SetUAProperties(null); // null không đè conversion data đã về — chỉ đánh "Unattributed" khi chưa có gì

// 2) (Tuỳ chọn) cắm user-property provider:
TrackingService.UserPropertyProvider = () => new Dictionary<string, object>
{
    ["player_id"]     = PlayerDataManager.Account.AccountId,
    ["current_level"] = PlayerDataManager.Progress.Level,
};

// 3) Gửi event — chọn 1 trong 3 kiểu:
TrackingService.SendFirebase("level_start", new Dictionary<string, object> { ["level_id"] = 7 }).Forget();
MyEnum.level_start.Send(new MyConfig { level_id = 7 }); // qua extension tự định nghĩa (xem sample)
```

### 3.1. Thứ tự boot để AF / Meta / GA khớp install

Mỗi SDK chỉ ghi install khi nó **start**. Meta (Facebook SDK native, `AutoLogAppEventsEnabled`) tự start lúc mở app; nếu AppsFlyer/GameAnalytics start sau một chuỗi bước dài (tải bundle, init ads, Firebase…) thì người chơi thoát app khi splash còn chạy sẽ được Meta đếm nhưng AF/GA thì không. Ví dụ thật: CPI test i001 (10/2026) có AF 240 install, GA 315 install.

1. **AppsFlyer ĐẦU TIÊN**, ngay khi save/config nạp xong (chỉ cần customer user id): `initSDK` → (ATT, customer user id, Purchase Connector — mỗi bước bọc try/catch riêng) → `startSDK()` trong `finally` → `TrackingService.IsAppsFlyerStarted = true`.
2. **Độc lập**: AF một bước boot riêng, không chung try/catch với IAP hay module khác; listener conversion data là GameObject riêng của game, **không** mượn listener của module IAP.
3. **GameAnalytics ngay sau AF** (GA bỏ hẳn mọi event bắn trước `Initialize`).
4. Mới tới bundle / ads / Firebase. Khi Firebase xong: `IsInitFirebase = true` rồi `SetUAProperties(null)` — conversion data về sớm được áp lại tự động.
5. Event một-lần-mỗi-cài-đặt (`af_first_open`…) gửi **sau** `startSDK`; set cờ "đã gửi" trong save chỉ sau khi chắc gửi được.

---

## 4. Sample

Package Manager → chọn **Ezg Tracking** → tab **Samples** → **Import** mục *Integration Demo*. Sample là bộ starter **tối giản, self-contained** (không phụ thuộc symbol game nào) gồm event enum mẫu, user-property provider mẫu, `.Send()` extension, call-site mẫu và 1 **demo scene** bấm-thử-thấy-log. Copy xong thì đổi tên event/field và thay thân provider bằng player-data của bạn.

---

## 5. GameAnalytics sink (Voodoo)

GameAnalytics là **sink product-analytics thứ 2**, chạy song song Firebase — khác hẳn AppsFlyer/Adjust (attribution). Voodoo bắt buộc có nó khi publish.

### 5.1. Bật

| Bước | Việc |
|---|---|
| 1 | Cài SDK GameAnalytics (thường đi kèm TinySauce của Voodoo, qua `com.ezg.voodoo-sdk`). |
| 2 | Đảm bảo script SDK nằm trong 1 assembly có tên **`GameAnalytics.Scripts`**. Bản vendor của TinySauce **không có sẵn asmdef** — `com.ezg.voodoo-sdk` tự tạo giúp. |
| 3 | Thêm scripting define **`EZG_GAMEANALYTICS`** (`com.ezg.voodoo-sdk` cũng tự thêm). |

Xong. Sink **tự đăng ký** lúc `BeforeSceneLoad`, không cần viết dòng wiring nào. Thiếu bất kỳ bước nào ở trên thì assembly optional không compile, `GameAnalyticsSink` = null, mọi call là no-op — **không lỗi build**.

### 5.2. Map khái niệm game → event GameAnalytics

| Việc trong game | Gọi | Loại event GA |
|---|---|---|
| Mua IAP thành công | `SendGameAnalyticsBusiness(currency, amountInCents, itemType, itemId, cartType)` | Business (doanh thu) |
| Nhận / tiêu tiền ảo | `SendGameAnalyticsResource(flow, currency, amount, itemType, itemId)` | Resource |
| Vào màn / thắng / thua | `SendGameAnalyticsProgression(status, p01, p02, p03, score)` | Progression |
| Quảng cáo hiển thị / click | `SendGameAnalyticsAd(action, adType, sdkName, placement)` | Ad |
| Mọi thứ còn lại | `SendGameAnalyticsDesign(eventId, value)` | Design (catch-all) |

`amountInCents` là **đơn vị nhỏ nhất** của tiền tệ: $2.99 → `299`, không phải `2.99`.

### 5.3. Hai cái bẫy package đã xử lý sẵn

- **Event gửi trước khi SDK init bị GA vứt** (chỉ log 1 dòng). Engine **queue lại** (tối đa 128) rồi replay khi SDK ready. Không cần tự canh thời điểm init.
- **Event id sai luật cũng bị vứt im lặng.** GA chỉ nhận `A-Z a-z 0-9`, khoảng trắng và `- _ . ( ) ! ?`; mỗi phần ≤ 64 ký tự; tối đa 5 phần ngăn bởi `:`. Tên item có dấu tiếng Việt hay id quá dài là mất event. Engine tự sửa qua `GameAnalyticsEventId` trước khi gửi.

### 5.4. Bẫy còn lại — phải tự cấu hình

> **Resource event bắt buộc khai báo trước.** GA loại bỏ resource event nếu `currency` hoặc `itemType` chưa được khai trong `Assets/Resources/GameAnalytics/Settings.asset` (`ResourceCurrencies`, `ResourceItemTypes`) **trước lúc SDK init**. Danh sách rỗng = **rớt 100% resource event**. Khai bằng `com.ezg.voodoo-sdk` (field `gameAnalyticsResourceCurrencies` / `gameAnalyticsResourceItemTypes` trong config) hoặc sửa tay asset đó.

> **User id phải đặt sớm.** GA gắn custom id lúc init và bỏ qua nếu gọi sau. `SetGameAnalyticsUserId` vì thế **không** đi qua queue — gọi ngay khi biết player id, càng sớm càng tốt.

---

## 6. Bộ event CORE

Nguồn chuẩn: sheet "EZG | Event tracking template", tab "Event Custom", các dòng `CORE`. Bản máy đọc: `Schema/core-events.json`.

### 6.1. Bật

```csharp
// Một lần mỗi lần mở app, SAU khi save đã nạp (user property đi kèm event phải đúng ngay từ event đầu):
CoreTracking.Initialize();                       // game KHÔNG cho chơi tiếp màn dở sau khi mở lại app
// CoreTracking.Initialize(resumesRunAfterRestart: true);  // game có → gọi thêm ProgressionResume() khi vào lại màn dở

ButtonClickTracker.Enable(button => /* tên màn chứa nút, null = tên scene */ null);
```

Project sinh từ base EZG đã gọi sẵn (`GameTrackingBootstrap`). Không gọi thì package không gửi event CORE nào.

### 6.2. Gọi

| Event | Gọi | Trong base EZG |
|---|---|---|
| `progression` | `ProgressionStart("1-12")` khi vào màn, `ProgressionEnd(ProgressionResult.Win)` khi xong | **Game phải gọi** |
| `tutorial` | `TutorialStart("first_battle", 1)` / `TutorialEnd("first_battle", 1)` | **Game phải gọi** |
| `feature_unlock` | `FeatureUnlock("battle_pass", CoreEventValues.UNLOCK_MONETIZATION)` | Tự bắn cho feature trong CSV `UnlockFeature`; gói bán / event thì game gọi |
| `resource_earn` / `_buy` / `_spend` | `ResourceEarn("gold", 50, balance, "mission", "daily")` | Tự bắn |
| `button_click` | `ButtonClickTracker.Enable()` | Tự bắn |
| `ad_impression` | `AdImpression(...)` từ callback revenue paid, mọi format | Tự bắn |
| `iap_purchase` | `IapPurchaseSuccess(...)` / `IapPurchaseFailed(...)` | Tự bắn |

### 6.3. Package tự lo

- **Chưa có Firebase** → xếp hàng (tối đa 256), gửi khi `IsInitFirebase = true`.
- **Gộp tài nguyên**: cùng item + cùng nguồn trong 1,5 giây → 1 event, `value` = tổng, `remain_value` = số dư sau lần cuối.
- **`play_index`**: đếm theo `category` + `progression1` + `progression2`, nhớ qua các lần mở app.
- **`duration`**: giây chơi thật, không tính lúc app nằm nền.
- **`quit`**: app bị tắt giữa màn → gửi ở lần mở app sau. Nằm nền quá 30 phút → gửi lúc quay lại; chơi nốt thì tính là lượt mới.
  Người chơi không bao giờ mở lại app thì chỉ có `start`.
- **`IsTracking = false`** → ngừng gửi, vẫn ghi vào `CoreTracking.Log`.

Game không bao giờ gọi `ProgressionStart` lúc quay lại từ nền: package tự xử lý.
