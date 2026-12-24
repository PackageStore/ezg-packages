# Image generation: a rejected generation never feeds the next one

Applies to every image-generator run and briefing agent (`art-director`, `ui-artist`, `three-d-artist`, `animator`, main loop).

- Never pass an owner-rejected generation (gen N, whole or crop) as an input image to gen N+1. Fix via a fresh run with a clean prompt stating the fix and any liked traits in words.
- **No sloppy blockout inputs:** never pass a crude/sloppy primitive blockout (e.g. rough grey dummy meshes made of spheres/cylinders/boxes) as an image or structure input to concept generation — the image model gets biased by the crude blockout instead of designing appealing silhouettes and proportions.
- That is the whole ban: never widen it to "no AI-generated input" or "only real assets". Non-rejected generated images may be inputs.
- Report every input image and its source (game capture/file, kit export, owner/outside ref, or prior generation + owner verdict).
- **Budget & 1K→2K gate:** every brief states a generation cap (default: `1K`, 1 candidate/call, max 1 regeneration/item) and workers report `gen_count` each status. Generate `2K` only after the owner approves the `1K` take; when approved with "lên 2K", render `2K` from that exact image and integrate directly (re-show only if `2K` altered the approved picture).
- **No mirror/stretch edge padding:** never widen/pad an image by mirroring or stretching edges — outpaint/re-render cleanly and inspect every border. Decision sheets show only undecided items (never re-list approved/landed art).

Owner words (2026-11-27): "Bản B và C này không duyệt do cách mày sử dụng image input sai. Image input của phiên bản B và C đầu tiên đúng, bởi vì nó sử dụng những ảnh có sẵn trong game. Tuy nhiên thì bản mới này mày lại sử dụng những ảnh mà tao đã loại bỏ để tiếp tục làm image input. Nó khiến cho ảnh gen ra trở thành ảnh generate thứ cấp do đã sử dụng ảnh AI làm input ở cấp trước đó. Đồng thời model image nó đang cố gắng tái tạo lại những thứ gì đã bị loại trước đó, và mày chỉ đang cố gắng đè nội dung bằng độ dày của text. Như vậy thì là các lớp sai chồng lên nhau, không được làm như vậy." / "Riêng cái luật generate ảnh này thì viết luôn vào user level và gán cho những agent director có liên quan."

Owner words (2026-12-05), correcting this rule after it had been widened to "never a generated image as input": "rule cái đầu buồi. tao chỉ nói là cấm dùng ảnh generation N làm input cho generation N+1 liên tiếp, trong đó N là concept bị từ chối. địt cụ mày lại bóp méo lời của tao thành cấm ảnh AI gen làm image input, con mẹ nó mày có sở thích bệnh hoạn bóp méo lời của tao à."

Owner words (2026-12-24): "không duyệt vì img input đi kèm cả blockout rất cẩu thả, output concept bị bias bởi blockout cẩu thả rồi, đừng làm vậy. ghi luôn edge case generate này vào user level đi"
