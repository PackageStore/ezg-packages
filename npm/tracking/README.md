# @ezg/tracking

Bộ 9 event CORE của EZG cho game web bọc Capacitor (không dùng Unity). Cài, chạy `init`, điền key là tự bắn.
Cùng schema với `com.ezg.tracking` của Unity (`schema/core-events.json`), nên dashboard dùng chung.

Cần Capacitor 8 trở lên. `init` tự cài `@capacitor-firebase/analytics` và `appsflyer-capacitor-plugin` 7.x (iOS thêm plugin hỏi quyền theo dõi).

## 1. Cài

Một lần mỗi máy, trỏ scope `@ezg` về registry của EZG. Token lấy từ phiên đăng nhập EZG có sẵn trên máy (`~/.upmconfig.toml`):

```bash
npm config set @ezg:registry https://upm-registry-worker.developer-a1f.workers.dev/
npm config set "//upm-registry-worker.developer-a1f.workers.dev/:_authToken" "$(node -p "require('fs').readFileSync(require('os').homedir()+'/.upmconfig.toml','utf8').match(/upm-registry-worker[^[]*?token *= *\"(.+?)\"/)[1]")"
```

`npm install` báo 401 → phiên đã đổi: mở một project Unity của EZG (hoặc đăng nhập lại) rồi chạy lại dòng thứ hai.
Token nằm trong `~/.npmrc` của máy, không commit vào repo game.

**Máy build (AutoBuild / CI):** bước `npm ci` cũng tải package này, thiếu token là build dừng với lỗi 401. Trên mỗi máy build, bằng đúng user
chạy runner, chạy dòng đầu ở trên rồi đặt `_authToken` bằng **CI token** (admin tạo ở `https://dev.easygoing.vn/admin/`). Đừng dùng phiên của
người: phiên hết hạn khi máy không dùng tới trong 7 ngày.

Trong thư mục game (nơi có `capacitor.config.*`):

```bash
npm install @ezg/tracking
npx ezg-tracking init          # game không để index.html ở gốc / webDir: thêm --web <thư mục>
```

`init` cài plugin, chép `ezg-tracking.js`, tạo `ezg-tracking.config.js`, gắn 2 thẻ script lên đầu `<head>`, thêm câu hỏi quyền vào
`Info.plist`, rồi liệt kê những gì còn thiếu. Chạy lại bao nhiêu lần cũng được, không ghi đè cấu hình.
Mỗi lần `npx cap sync` / `cap copy`, file runtime tự cập nhật theo bản package đang cài.

## 2. Điền key

`ezg-tracking.config.js` — key của **đúng game này**, không chép từ game khác:

```js
window.EZG_TRACKING = {
  appsFlyer: { devKey: '…', iosAppId: '1234567890' },
  resumesRun: false,               // true khi game khôi phục được màn đang chơi dở sau khi mở lại app
  screenName: el => 'shop',        // không bắt buộc: tên màn cho button_click
};
```

Thêm `android/app/google-services.json` và `ios/App/App/GoogleService-Info.plist` (kéo vào nhóm App trong Xcode; thiếu là app iOS crash lúc mở).
Soát lại: `npx ezg-tracking doctor` (thoát 1 khi còn lỗi, dùng được trong CI).

## 3. Event nào tự bắn

| Event | Cách bắn |
|---|---|
| `button_click` | **Tự bắn** cho nút HTML. Nút vẽ trong canvas: `EzgTracking.buttonClick('shop', 'buy_gem')` |
| `ad_impression` | **Tự bắn** với `cordova-plugin-applovin-max` và `@capacitor-community/admob`. SDK khác: `EzgTracking.adImpression({...})` |
| `iap_purchase` | **Tự bắn** với `cordova-plugin-purchase`, cả khi mua lỗi. Plugin khác: bọc bằng `EzgTracking.trackPurchase(...)` |
| `progression` | Game gọi `progressionStart` / `progressionEnd` |
| `tutorial` | Game gọi `tutorialStart` / `tutorialEnd` |
| `resource_earn`, `resource_buy`, `resource_spend` | Game gọi ở hàm cộng / trừ tiền chung |
| `feature_unlock` | Game gọi khi tính năng / gói / event mở lần đầu |

```js
const T = window.EzgTracking;            // hoặc: import T from '@ezg/tracking'

T.progressionStart('1-12');              // vào màn
T.progressionEnd('win', { max_wave: 8 }); // win | lose | complete | quit

T.tutorialStart('first_battle', 1);
T.tutorialEnd('first_battle', 1);

// remain = số dư SAU khi cộng / trừ. source theo tab Rule; nhận nhờ xem video thì thêm đuôi _ads.
T.resourceEarn({ item: 'gold', value: 50, remain: 150, source: 'mission', sourceId: 'daily' });
T.resourceBuy({ item: 'gem', value: 80, remain: 85, source: 'shop', sourceId: 'gem_pack_1' });
T.resourceSpend({ item: 'gold', value: 20, remain: 130, source: 'upgrade' });

T.featureUnlock('battle_pass', 'monetization');   // mặc định 'feature'

T.setAdPlacement('shop');                // ngay trước khi gọi show quảng cáo
T.setIapTrigger('gem_pack_1', 'popup');  // khi gói hiện ra bằng popup; mặc định 'click'

T.userInfo = () => ({ progression: '1-12', currencies: { gem: 85, gold: 130 } });   // cho user property
```

Gọi được ngay từ dòng đầu của game: event đến sớm được xếp hàng tới khi Firebase sẵn sàng.

**Nút HTML:** tên nút lấy theo thứ tự `data-track`, `data-act`, `id`, `name`, class đầu tiên; tên màn lấy từ thẻ cha có `data-screen`,
rồi `screenName(el)`, rồi `main_screen`. `data-track="off"` để bỏ qua một nút. Nên đặt `data-screen` cho từng màn.

**Package tự lo:** `play_index`, `duration` (không tính lúc app nằm nền), gộp tài nguyên cùng loại trong 1,5 giây, gửi `quit` ở lần mở sau
khi người chơi tắt app giữa màn, doanh thu quảng cáo âm thành 0, số lần xem quảng cáo / mua IAP trong user property.

## 4. Thử

- Thêm `?trk=1` vào URL (hoặc `debug: true` trong config): mỗi event in ra console với tiền tố `[trk]`. Trên trình duyệt chỉ in, không gửi.
- `EzgTracking.log` giữ các event vừa bắn; `EzgTracking.boot` cho biết AppsFlyer / Firebase khởi động được chưa.
- Trên máy thật: Firebase DebugView (`adb shell setprop debug.firebase.analytics.app <bundle id>`).

## 5. Cần biết

- **BigQuery:** cầu nối Capacitor gửi số tròn thành số nguyên, nên `value`, `remain_value`, `price` có lúc nằm ở `int_value`, có lúc ở `double_value`.
  Truy vấn game web phải dùng `COALESCE(value.double_value, value.int_value)`. Game Unity không bị.
- **AppsFlyer 6.x:** plugin 7.x bỏ hẳn API cũ (`AppsFlyer.initSDK`…). Game đang tự gọi AppsFlyer thì xoá phần đó, để package lo; event riêng dùng
  `EzgTracking.appsFlyerEvent(name, values)`.
- MAX bản Cordova không có sự kiện "revenue paid": package lấy doanh thu ở sự kiện hiển thị quảng cáo.
- Event ngoài bộ CORE: `EzgTracking.send(name, params)`, sau khi Data duyệt tên.
