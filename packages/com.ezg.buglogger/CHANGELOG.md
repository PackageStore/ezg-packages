# Changelog

## [0.3.1] - 2026-12-11

### Added
- `LICENSE.md`: EZG Studio internal license. `package.json` `license` is `SEE LICENSE IN LICENSE.md`. Third-party fonts stay under their own license in `Third Party Notices.md`.

## [0.3.0] - 2026-10-15

### Added
- Màn **Chỉnh sửa ảnh** (chạm thumbnail trong form): cắt, khoanh khung / tròn, mũi tên, bút vẽ tay, huy hiệu đánh số
  1–99, làm nổi một vùng (phần còn lại tối đi); 5 màu nét, hoàn tác / làm lại / xoá hết; chạm nhanh = đặt khung /
  mũi tên mặc định. Xong → ảnh gửi đi + thumbnail là bản đã chỉnh (cắt rồi thì kích thước theo vùng cắt); Huỷ / Back
  khi đã sửa phải bấm hai lần. Chỉnh không phá huỷ: mở lại sửa tiếp, hoàn tác hết = ảnh gốc.
- Form giữ ảnh chụp gốc đủ độ phân giải màn hình (RenderTexture trên GPU) tới khi đóng, để cắt vùng nhỏ vẫn nét; mất
  nội dung (Android GLES mất context) thì dựng lại từ JPG gốc. Thumbnail giữ tỉ lệ vùng cắt, không méo.
- Không cần quyền mới: toàn bộ chạy trên texture trong bộ nhớ của game, không đụng thư viện ảnh của máy, không plugin
  native / manifest (README § Chỉnh sửa ảnh chụp).

### Changed
- Màn xem ảnh lớn (`BugLoggerImageViewer`) được thay bằng màn chỉnh sửa; nút trên thumbnail đổi thành bút chì.
- Thêm 11 icon + atlas `bl_annotation_atlas.png` (cỡ build tăng ~1,2 MB trước nén); script sinh ở
  `Tools~/generate_image_editor_sprites.py`.

## [0.2.4] - 2026-10-15

### Fixed
- Bật nút nổi lần nữa (`LauncherVisible = true`) khi lượt tải lựa chọn form (timeout 15 s) chưa xong ném
  `InvalidOperationException: Already continuation registered` ra khỏi setter: `Preserve()` của UniTask chỉ cho một
  chỗ chờ khi task còn chạy. Hệ quả cũ: bật–tắt–bật nhanh làm mất nút nổi (exception văng trước `Show()`); event của
  game gọi setter (đổi cheat) bị cắt ngang, listener sau và code sau `EmitEvent` không chạy; mở form khi prefetch còn
  chạy thì form kẹt khung chờ, không có phân loại / tag / người. Giờ lượt tải dùng chung một
  `UniTaskCompletionSource` (nhiều chỗ chờ được), prefetch không bắn thêm request khi đang tải.

### Added
- `BugLoggerUI.CaptureScreenshotAsync()` / `CaptureScreenshot(Action<byte[]>)`: chụp màn hình không kèm UI của Bug
  Logger (nút nổi, toast, form), trả JPG như ảnh form gửi. Công cụ tự gửi report (QA tự động) dùng thay
  `ScreenCapture` để ảnh trên BugHub không dính nút báo lỗi.
- `BugLoggerUI.HideForCapture(float seconds)`: ẩn UI Bug Logger cho công cụ chụp từ ngoài app (adb / simctl), tự hiện
  lại khi hết hạn.

## [0.2.3] - 2026-10-08

### Fixed
- Ô nhập trên Android vẫn không xoá / không chèn được giữa chữ (bản 0.2.2). Gốc lỗi: app chạy GameActivity thì bàn phím
  của Unity (`TouchScreenKeyboard`) gọi `restartInput` mỗi lần nhận vị trí con trỏ, mà InputField ẩn ô nhập (cách sửa
  của 0.2.2) đẩy con trỏ xuống bàn phím mỗi frame ⇒ bộ gõ bị khởi động lại liên tục, phím xoá / chữ chèn giữa / dấu
  tiếng Việt bị nuốt. Không ẩn ô nhập (InputField mặc định) thì không có con trỏ, chỉ gõ/xoá được ở cuối.
  Giờ chạm vào ô trên Android mở ô sửa native (EditText thật) nằm ngay trên bàn phím, có tên ô + nút Xong: đủ con trỏ,
  kéo tay cầm chọn chữ, dán, xoá/chèn giữa chữ, bộ gõ tiếng Việt; chữ đồng bộ vào ô của form theo từng phím, form tự
  co để ô đang gõ vẫn thấy được. Xong / Back / chạm ra ngoài đều đóng và giữ chữ. Dựng bằng JNI, không thêm file
  `.java` (không phụ thuộc Gradle/R8 của project). Lỗi JNI bất kỳ ⇒ tự quay về bàn phím Unity. Máy có bàn phím cứng
  vẫn sửa ngay trong ô như trên máy tính; iOS giữ nguyên ô nhập native trên bàn phím.

## [0.2.2] - 2026-10-08

### Fixed
- Ô nhập của form trên điện thoại: gõ được nhưng không sửa/xoá được giữa chữ. Android chạy GameActivity không có ô
  nhập nổi trên bàn phím nên InputField mặc định không vẽ con trỏ, chạm không đặt được con trỏ, chỉ xoá được từ cuối.
  Giờ Android sửa ngay trong ô (con trỏ, chạm đặt con trỏ, kéo chọn chữ, xoá/chèn giữa chữ); iOS giữ ô nhập native
  trên bàn phím, chạm vào chữ trong form thì dời con trỏ tới đó.
- Chạm vào ô chưa focus đặt con trỏ đúng chỗ chạm (trước nhảy về cuối chữ; ô nhiều dòng còn bị lệch dòng).
- Vuốt bắt đầu trên ô nhập giờ cuộn form thay vì mở bàn phím; chạm vào ô lúc form đang trôi thì dừng trôi.
- Đóng bàn phím bằng phím Back (Android báo Canceled) làm mất sạch chữ vừa gõ — InputField gốc trả chữ về như lúc mở
  ô. Giờ luôn giữ chữ.
- Chuyển từ ô này sang ô khác không còn làm card bật ra full rồi co lại (bàn phím tắt-bật trong lúc chuyển).
- Ô ở nửa dưới form bị bàn phím che: `TouchScreenKeyboard.area` trả 0 trên Android (GameActivity, và cả Activity khi
  ẩn ô nhập) ⇒ đọc inset IME của cửa sổ qua JNI; ô đang gõ được cuộn vào tầm nhìn khi bàn phím trồi xong, khi đổi ô
  và khi khung nhìn đổi cỡ.

### Changed
- Phụ thuộc thêm `com.unity.modules.androidjni`.

## [0.2.1] - 2026-10-08

### Fixed
- Một report server cứ trả lỗi tạm (5xx / 403) không còn chặn mọi report mới hơn trên máy tới khi bỏ cuộc (24 h):
  report đó tự chờ backoff riêng, uploader gửi tiếp report sau nó. Không có response (mất mạng / timeout) thì
  vẫn chờ chung cả hàng đợi. Lỗi gặp thật: feedback gửi vào project chỉ có forum bị 500 vĩnh viễn, bug QA gửi sau
  nó kẹt trong outbox kể cả khi cài bản build mới.

## [0.2.0] - 2026-10-07

### Added
- UI dùng chung `Ezg.BugLogger.UI` (`BugLoggerUI`): nút nổi kéo thả (dạt mép, nhớ vị trí, mờ khi rảnh, huy hiệu
  report chờ gửi), form báo lỗi (ảnh chụp + xem lớn + bật/tắt đính kèm, tiêu đề, mô tả, phân loại, tỉ lệ tái hiện,
  màn hình / tính năng, tag, người được tag), toast, animation vào/ra, né bàn phím ảo, phím Back.
- Toàn bộ sprite + font (Be Vietnam Pro, OFL) của UI nằm trong package; overlay canvas riêng tự co theo hướng màn
  hình + safe area ⇒ UI giống hệt nhau ở mọi project, không dựa vào template / art style / localize của game.
- Editor `BugLoggerUIPrefabBuilder` (Tools → EZG → Bug Logger → Rebuild UI Prefab) dựng lại prefab overlay.
- Test EditMode: prefab UI chỉ tham chiếu asset của package, không thiếu field.

### Changed
- Phụ thuộc thêm `com.unity.ugui`.

## [0.1.0] - 2026-10-06

### Added
- Lõi headless của Bug Logger, port từ package bug logger nội bộ và sửa theo BugHub contract.
- `BugLogger` facade: `Initialize`, `GetFormOptionsAsync`, `Submit`, `EncodeScreenshot`, `PendingCount`,
  event `ReportQueued` / `ReportSent` / `ReportFailed` (main thread).
- `BugLoggerSettings` (assembly riêng, không gate): `projectCode`, `endpointOverride`.
- `BugReportDraft` + `BugReportKind`; `report.json` schema 1 với `kind`, `category`, `reproduceRate`,
  `actual` / `expected` / `steps`, `tagIds`, `mentionIds`, `app.branch`, `device.id`; giới hạn từng trường
  theo contract (title 100, các trường dài 4000, reproduceRate 16, tag 4, mention 5, extra 32 × 256).
- `BugFormOptionsClient`: `GET /v1/projects/<code>/form`, cache disk, fallback cache → mặc định.
- Uploader bỏ cuộc một report sau 50 lần thử hoặc 24 h kể từ lần thất bại đầu (→ `failed/`), tôn trọng
  `Retry-After`.
- Baker build info thêm `branch`, đọc `CI_COMMIT_SHA` / `CI_COMMIT_REF_NAME`, bake mọi build player.

### Changed
- Bỏ cờ bật/tắt lúc chạy của package: host tự quyết lúc nào hiện UI báo lỗi (package có trong mọi build).
- Transport chỉ gửi header `X-BugHub-Project`; `403 intake_disabled` là lỗi tạm (giữ trong outbox).
- Endpoint + mã project lấy từ `BugLoggerSettings`, không còn gán qua code.

### Removed
- Mọi UI (form, icon nổi, sample prefab) và phụ thuộc UI framework / thư viện tween / thư viện inspector (UI quay
  lại ở 0.2.0, tự chứa trong package).
- Ước lượng độ dài issue body phía client (server tự cắt).
