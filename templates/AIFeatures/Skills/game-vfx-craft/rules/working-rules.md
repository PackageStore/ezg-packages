# Luật làm việc với dev VFX — dùng cho mọi dự án

Gom từ nhiều dự án mobile thật; mỗi luật đều rút từ phản hồi thật khi duyệt FX. Style pack của game ghi khác
thì theo style pack.

## A. Phương án + duyệt
1. **Không tự commit / push FX.** Chỉ khi dev nói rõ. Vòng thử = video
   trong chat, không commit gì; mỗi câu trả lời vòng thử kết bằng "chưa commit gì".
2. **Mỗi vòng ≥ 3 phương án khác nhau rõ** (khác ý tưởng hình / motif / nhịp / **hướng kỹ thuật**: một khối liền chạy shader · nhiều lớp +
   quầng chung · flipbook + shader…) — không phải 3 mức một tham số. **Bản hiện tại ở cột đầu.** Dev thích được chọn giữa nhiều hướng.
3. **Video tốc độ thật** (bản chậm chỉ khi dev hỏi). Quay **sát gameplay** (cụm nhân vật + mục tiêu, bỏ phần bàn / UI thừa) và nét (render ×2).
   Chiêu diện rộng / đại chiêu quay **zoom xa** đủ cả sân + toàn bộ cụm quái. Map: dev chỉ định thì chỉ
   quay map đó; mặc định map sáng nhất + map đậm nhất (FX phải đọc được trên cả hai).
   **Không zoom cận quá**: khung phải thấy cả cụm + khoảng sân quanh
   (≈ 2–3× cỡ hiệu ứng), không cắt sát hiệu ứng rồi phóng to.
   **Khung video phải để dev NHÌN được hiệu ứng** (lưới nhiều cột cắt giữa khung quay làm hiệu ứng bé tí ở góc ô): cắt quanh **tâm hiệu ứng** (đo hộp bao = hiệu khung trúng − khung 0), không cắt giữa khung quay;
   hộp bao chạm mép = quay lại rộng hơn; **tối đa 3 cột** một hàng, ô ≥ 480 px (so nhiều bản → nhiều hàng hoặc từng bản nối tiếp); soi **dáng**
   thì quay ≥ 1440 px. Hiệu ứng ngắn (va chạm < 0,3 s) hoặc khi dev đang xét dáng: tốc độ thật 2 lần **rồi thêm đoạn chạy chậm** quanh khung
   trúng, góc ghi "chậm N lần · khung ±k" — không đợi dev hỏi. Ghép xong **tách vài khung của chính file video** ra xem rồi mới gửi (tờ khung
   tự soi không thay được bước này). Công cụ: `scripts/show_video.py` (capture §C).
4. **Tự soi trước khi gửi**: tờ ảnh tĩnh / tờ khung (`scripts/lab_grid.py`, `.claude/scripts/vfx-stills-sheet.py`) — chỉ gửi khi đã thấy đúng thứ mình mô tả.
   Subagent báo "đạt" mà tờ khung cho thấy chưa đạt (nhỏ hơn bản cũ, vệt xám, tường lửa) → trả lại làm tiếp, không chuyển cho dev.
5. **Chỉ sửa đúng phần dev chỉ ra**, giữ nguyên phần đã ok; bản mới đánh số tiếp, đặt cạnh bản cũ, không đè. Bị chê **lõi** thì sửa lõi,
   đừng thêm lớp mới che đi.
6. Dev **chọn một bản nhưng chỉnh 1 điểm** → đúng 1 bản sửa cạnh bản đã chọn, cùng seed, quay 2 cột. Không bày 3 bản mới.
7. **Không đổi chuyển động / phần dev chưa chê** (đường bay, xoay, nhịp ném) khi làm lại phần khác. Muốn đổi thì làm thành bản riêng, ghi rõ.
8. **"Không có lực"** = cú trúng quá nhỏ / nhạt / ít lớp, không phải thiếu hạt → to hơn, đế alpha + cộng sáng, giữ đỉnh một nhịp; giữ lại thứ
   dev đã khen ở bản cũ.
9. **"Không hiểu ý tôi"** → dừng, đọc lại đúng câu chữ, xác định đúng phần, ĐO hình đang có (video có thể sai do công cụ quay, không phải shader).
10. Dev gửi link / video ref → tải về, xem **đủ mọi frame** ở cỡ gốc (capture §E), ghi nhịp ms + lớp + màu,
    rồi mới làm; báo cáo nói rõ học được gì. Ref chỉ lấy nguyên tắc, không chép hình, không ghi tên game.
    Giao subagent soi ref / phân tích hình thì truyền `model: "opus"` (đã gặp: ghi chú của model nhỏ hơn bỏ sót dáng + nhịp → cả loạt
    demo dựng theo ghi chú đó bị loại). Ref là để học **cảm giác + nguyên tắc hình**, không dựng lại y hệt một mẫu.
11. **Vòng nhiều nhân vật** (≥ 5 con): bảng tick thay chat (widget mỗi con một hàng: "Lấy bản N" / "Cần sửa tiếp" + ghi chú, lưu
    localStorage, nút gửi kiểm đủ mọi con). Con đã chốt rút khỏi bảng vòng sau. Hoặc artifact duyệt có video từng con.
12. Ghi ý dev mỗi vòng **ngay trong lượt đó**: luật riêng game → style pack / fx-log của game; luật đúng cho mọi game → `rules/` của skill
    này (nguyên văn + ngày + luật rút ra).

## B. Phạm vi
1. **Không đụng FX đã chốt ở phiên / đợt trước** khi làm loạt mới — kể cả khi có bộ chung mới đẹp hơn. Chỉ áp ngược khi dev cho phép đích danh, và chỉ đúng phần dev nói (vd chỉ các con hệ nước, trừ nhóm đại chiêu).
2. Sửa file dùng chung (hook / kit / shader chung) → kiểm diff rằng nhân vật cũ không đổi hành vi (nhánh mới gated theo id / cờ).
3. **Prefab / material dev làm tay = của dev**: chỉ nối code, không dựng lại / ghi đè. Builder sắp ghi vào file đích không do mình tạo trong
   lượt → dừng, hỏi. Material chính thức tạo MỘT lần (số đã chốt), sau đó dev chỉnh Inspector.
4. Đổi hướng lớn → làm bản mới (`_v2`), không ghi đè, không xoá bản cũ cho tới khi dev chốt bỏ.
5. Thư mục gốc / worktree khác có việc dở của người khác (phiên khác, dev) → không đè, không xoá, không commit giùm.

## C. Đo, không đoán
- Chuyển động theo thời gian: đo diff khung (`.claude/scripts/vfx-motion-check.py`) — giữa đời ≈ 0 là đứng khựng hoặc `_Time` đóng băng khi quay.
- Lỗi hình: tách từng lớp render riêng tìm đúng thủ phạm trước khi chỉnh số.
- Đại chiêu: độ phủ ≥ 1,2× bản hiện tại (`fx_area.py`), trọng tâm dọc lệch ≤ ~20 px màn (`fx_centroid.py`), lửa / khói đi lên ≥ 0,6
  (`fire_flow.py`), ngân sách hạt / sprite / material.
- Màu: đo sprite nhân vật bằng PIL (thân, bụng, má) — không đoán theo tên.

## D. Commit + push (chỉ khi được bảo)
1. `git status --short -uall` trước, liệt kê từng file. **Chia commit theo việc**: bộ kit chung · từng nhóm nhân vật · sửa FX cũ được phép · công cụ editor. Mỗi commit compile được.
2. Luôn `git add -- <đúng file>` + `git commit -- <đúng file>`. **Không commit**: `.meta` / file đổi sẵn từ trước khi làm (vd file cấu hình
   dịch vụ, settings package manager), cảnh quay tạm / Lab, ảnh / video quay
   (để scratchpad), file của người khác.
3. Title theo changelog của project: `+` thêm mới · `*` đổi hình / hành vi · `#` sửa lỗi; nội dung người chơi đọc hiểu + `— [VFX <dev> dd/mm]
   "<câu chốt nguyên văn>"`; cuối body dòng Co-Authored-By theo hướng dẫn phiên.
4. Nhánh VFX của dev (vd `<tên>_vfx`): rebase / gộp lên bản remote mới nhất trước khi push, compile lại sau khi gộp. Không tạo MR / PR
   trừ khi dev bảo. Không force-push trừ khi dev bảo.
5. Báo cuối: bảng hash + nội dung từng commit, file đã loại ra, lỗi gặp khi gộp và cách sửa.

## E. Báo cáo
- Tiếng Việt, ngắn, giọng thẳng: bản nào khác gì (bảng), điều chưa sửa / còn lệch nói thẳng, việc chưa kiểm (máy thật, Play).
- Video gửi bằng `SendUserFile` (`display: render`), caption nêu thứ tự cột. Bản chốt → cập nhật artifact Trước | Sau của project (workflow §8).
- **Không tên game / hãng / nhân vật bên thứ ba** trong code, comment, tên file, commit, prompt gen ảnh, artifact. Cần nhắc → "game tham khảo"
  hoặc tả nguyên tắc. Viết xong file nào thì soát lại.
- **Tên file texture giao dev: tiếng Anh, theo loại + số**: `impact_1_2tone_256.png`, `impact_1_color_256.png`… Không tên tiếng Việt. Texture lẻ (không phải sheet) thì tâm hình đặt đúng tâm canvas, không căn theo khung bao.
- **Viền trace phải mượt, không run**: không giao thẳng iso-contour từ ảnh
  nhỏ phóng to. Tách viền tại góc thật (mũi nhọn, đáy khe, chỗ lõm), mỗi đoạn fit spline làm mượt giữ hai đầu ở góc, rồi tô polygon
  có khử răng cưa. Soi ×2 trở lên so với bản cũ trước khi gửi.
- **Trace khói: viền mềm, ít gấp khúc**: không mở/đóng
  hình thái nhiều lượt rồi blur-cắt. Gộp mask các vòng lặp, blur một lần, rồi dựng viền bằng các múi tròn (phủ đĩa nội tiếp lớn trước,
  hợp mềm smooth-min để khe giữa múi bo tròn). Tông sáng/tối lấy riêng từng khung, không trộn khung bên cạnh. Đo số góc gãy so bản cũ.
  Biến thể "nắn thẳng" một FX frame-by-frame: không xoay/trượt theo từng khung; dùng một trường uốn cố định cho mọi khung, phần gốc
  (nửa dưới) đứng yên.
  Dev vẽ tay vài khung mẫu → đặt nét của dev lên khung gốc, đo IoU, chỉnh luật trace
  tới khi khớp ≥ 0.85 rồi mới áp cho mọi khung. Cách dev nhìn khói: viền ngoài ôm **cả lớp khói mờ** quanh khối (không cắt ở mép đậm),
  chỉ lấy đúng khối mây (mũ nấm tới cổ; không lấy cột thân, lửa, mảnh rơi phía dưới), lõi sáng = đám mây sáng hơn; nét là vài
  **cục tròn to** liền nhau, không mảnh vụn. Màu xem trước lấy theo từng khung từ gốc, không một cặp màu cố định.
  Khói cel kiểu này **dựng từ các hình tròn to nhỏ đan vào nhau**: trace thành tập đĩa tròn (đĩa nội tiếp lớn trước, cỡ tối thiểu ~10 px nguồn) và vẽ hợp cứng của các đĩa — viền
  chỉ gồm cung tròn gặp nhau ở khe, không bo smooth-min (bo tạo đoạn phẳng). Đoạn cuối khói vỡ thành từng tròn rồi nhỏ dần qua
  vài khung; video gốc giữ khung thì dựng lại các khung đó từ đĩa hai bên (bán kính chỉ được nhỏ đi). Có bản ref sạch hơn (GIF
  cùng hiệu ứng đổi màu) thì xem nó để biết cấu trúc / số khung thật.
- VFX Library: chỉ ghi id, không tên file / nguồn (đa số là asset game thương mại).
- **Gửi video = đính thẳng vào câu trả lời**. Không có công cụ gửi file thì ghi **đường dẫn đầy đủ** của video. Mỗi mục một file (vd mỗi nhân vật: Trước + các bản nối liền), nén vừa giới hạn của kênh chat. Artifact chỉ là thêm, không thay việc gửi file.
- **Quay so sánh = quay TRONG GAME THẬT, cả bản cũ lẫn bản mới**. Cảnh Lab (sân ô vuông, quái đứng yên) chỉ để dựng / soi nhanh; bản đưa dev chọn phải gắn tạm FX mới vào đường phát FX của game (trong worktree, không commit) rồi quay trận thật: quái đi, nhiều phát liên tiếp, số sát thương, nhân vật đánh thật.
- **Nhiều nhân vật = gom đủ video vào MỘT lượt trả lời, mỗi con MỘT file riêng**. Không gộp nhiều con vào một mp4, không rải qua nhiều lượt. Trong mỗi file: so sánh đặt cạnh nhau chạy CÙNG LÚC (2×2: hiện tại + 3 bản, cùng số ô bàn, khớp khung trúng), dải trên ghi tên con + map.
- **Ảnh tĩnh / cảnh Lab không đủ để dev chọn** — bản đưa duyệt phải là video trận thật có quái đi, lính đánh liên tục.

## Quay trong trận thật + cỡ đọc được trên điện thoại
Phải thấy tương tác thật của nhân vật với quái; màn điện thoại nhỏ nên hạn chế chi tiết bé và vụn, làm to hơn.
- Video gửi dev chọn / duyệt = quay TRONG TRẬN (FX mới cắm tạm vào game ở worktree riêng, không commit), cùng trận + cùng giờ khoá với bản
  hiện tại để cú trúng trùng khung. Cảnh Lab chỉ để tự soi. Lab dễ giấu: quái thật nhỏ hơn, lớp game có sẵn (số sát thương, sao choáng, mũi tên cắm).
- Cỡ ở màn điện thoại: va chạm ~0,8–1 ô, tia ≥ 0,2 ô, không hạt < ~0,08 ô; loé chính giữ ≥ 3 khung; "không kịp nhận ra" = quá ngắn / quá nhỏ.

## Trace FX từ video / GIF
FX bị che vẫn phải tìm ra motion thật của nó; trace thẳng cả chỗ bị quái che là lỗi texture. Xuất trắng + xám để còn đổi màu.
- Texture trace = **2 tông**: phần sáng TRẮNG, phần tối XÁM (150/255), alpha = hình, nền trong suốt — để gradient map đổi màu. Không xuất một màu phẳng.
- Chỗ FX bị che (quái, nhân vật, UI, dấu căn, FX khác): **dựng lại** phần bị che theo motion thật (khung lân cận, lần lặp khác, bản màu khác), không để lỗ. Báo rõ khung / vùng nào dựng lại, khung nào trace thẳng.
- Kiểm: IoU với từng khung gốc ở phần nhìn thấy + video so sánh gốc | trace; tách khung từ chính video trước khi gửi.
- **Khói trace phải mượt, chia lớp**: viền khói là đường cong tròn mềm, không gai / góc nhọn / mảnh vụn — trộn các lần lặp, làm mượt contour, đếm góc nhọn trước/sau. Hiệu ứng nhiều lớp (khói đất + mây nấm, lớp dưới + lớp trên) → mỗi lớp một sheet, cùng tâm / tỉ lệ để chồng lại khớp; lớp dưới bị lớp trên che thì dựng lại phần bị che.
- **Trace theo cảm giác chuyển động, bù frame bị che**: trước khi trace, gọi tên chuyển động của từng lớp (toả từ tâm, phồng từ dưới lên…). Frame đầu bị loé / lớp khác che thì không bỏ trống hay để lớp hiện ra đột ngột: dựng các frame đó bằng cách lùi chuyển động thấy được về điểm bắt đầu (co về tâm, scale nhỏ ở gốc), cho nối mượt vào frame thật đầu tiên nhìn rõ. Báo frame nào là dựng.
- **Trace hình impact phải sắc**: nguồn nhỏ / mờ thì dựng lại bằng vector, không phóng to ảnh. Đỉnh và góc trong là góc nhọn (lấy giao điểm hai cạnh kề, vì blur làm tù mũi); cạnh là đường thẳng, hoặc một đường cong lõm đều duy nhất nếu gốc cong thật. Không khớp cạnh bằng đa thức bậc cao (ra lượn sóng); bỏ các mẩu cạnh vụn ngắn hơn ~2–4 px nguồn. Soi viền đè lên gốc ở ×9 trước khi gửi. Quầng sáng / khói quanh hình hay lấp góc trong, làm sao 6 đỉnh trông như tam giác cạnh cong (lỗi đã gặp): fit cạnh thẳng trên nửa phía mũi rồi lấy giao điểm làm góc trong, và đối chiếu với ảnh khác dùng cùng texture (ánh xạ affine qua 3 mũi) trước khi kết luận cạnh cong.
