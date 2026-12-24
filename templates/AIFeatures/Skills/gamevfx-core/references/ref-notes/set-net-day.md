# Sét nét dày kiểu cartoon (2 ref ref tham khảo)

Nguồn: 2 GIF 30 ms / khung, xem đủ khung đoạn sét (ref A: cảnh khoe nhân vật nền tím tối, khung #30–#65; ref B: nổ trên sân top-down
nền hồng, khung #10–#39). Dev hỏi vì sao sét tím của mình (additive, nét mảnh nhiều nhánh) khác hẳn.

## Hình
- **Ít nét, nét to**: cùng lúc chỉ 1–2 dải lớn (ref A) hoặc 4–7 mảnh (ref B). Không có mạng nhánh fractal, không sợi lông.
- Mỗi nét là **dải có độ dày đổi**: bụng dày giữa đoạn, thắt ở khúc gãy, hai đầu **nhọn như kim**. Khúc gãy ít (2–5), góc gắt
  40–80°, dài–ngắn xen kẽ → đọc ra chữ Z / N / tia chớp ngay.
- Ref A trộn **cung liềm** (một đầu dày, một đầu nhọn, cuối có móc gãy ngược) với dải gãy khúc.

## Màu / blend
- **Lõi đặc phủ gần hết bề dày** (A: trắng; B: vàng kem #FFF97F), **viền màu bão hoà mảnh** ôm lõi (A: xanh ngọc; B: cam vàng),
  quầng mềm ngắn bám hình. Lõi đọc như mảng **alpha đặc**, không phải cộng sáng mờ — trên nền sáng / rực vẫn rõ.
- Cộng sáng chỉ ở quầng sát nét + loé tụ; không có sương màu phủ cả vùng.

## Nhịp
- Nét đổi hình mỗi 2–3 khung (60–90 ms) — flipbook chạy, không nội suy mượt.
- Ref B: mỗi mảnh nổ ra (~30–60 ms), giữ 60–90 ms, rồi **mỏng dần + ngắn lại** và tắt; các mảnh lệch giờ ngẫu nhiên, đợt sau nhỏ hơn.
- Ref A: dải hiện đủ hình ngay, giữ 2–3 khung, tan **từ đuôi về mũi** (đuôi mỏng dần thành sợi rồi mất).

## Luật rút ra
- Sét nhìn "cartoon / đọc được trên điện thoại" do **hình** (dải dày thon, ít khúc) trước, blend sau. Chỉ đổi additive → alpha mà giữ
  texture nét mảnh thì vẫn là đám chỉ rối.
- Công thức: đế alpha tím đậm mờ dưới · quầng cộng bám hình · viền màu alpha · lõi trắng alpha. (= aesthetic B5.)
- Vẽ dải bằng đa giác: khoảng rộng 0 vẫn bị rasterise thành sợi 1 px → chỉ tô đoạn có bề rộng.
