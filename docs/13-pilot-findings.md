# Kết quả khảo sát YouTube lần 01

**Cập nhật thiết kế:** sau báo cáo này, nhóm yêu cầu cây rộng/sâu hơn; [v0.2](14-topic-taxonomy-v0.2.md) đã được đề xuất. Các nhận xét “ngoài cây” và “thiếu nhánh” bên dưới giữ nguyên căn cứ v0.1 tại thời điểm khảo sát, không phải kết luận rằng v0.2 vẫn thiếu các nhánh đó. Nhãn chưa được xác nhận ở bất kỳ bản nào.

Ngày **29/11/2026**, đã chạy `kol.pilot` với API thật và ba channel ID trong `12-youtube-pilot.md`. Thu được **206 video**. Đã kiểm tra schema, checksum, định danh duy nhất và đối chiếu annotations. Đọc lướt toàn bộ 206 tiêu đề, sau đó đọc title/description của 36 ca được chọn có chủ đích (12/kênh) để tìm ranh giới nhãn.

Đây là khảo sát do trợ lý thực hiện trên metadata, chưa xem video/transcript, chưa có hai người gán độc lập hoặc phân xử. Nhận xét và đường dẫn đề nghị dưới đây **không phải ground truth**. Toàn bộ 206 bản ghi annotations vẫn là `unlabeled`; chưa sửa classifier hoặc chạy training.

## Dữ liệu và khả năng tái lập

Thư mục local: `data/raw/youtube-pilot-01/` (gitignore).

- `content.jsonl`: 206 event nội dung thật, giữ timestamp nguồn.
- `manifest.json`: nguồn, tham số, thời gian thu thập và checksum.
- `annotations.jsonl`: 206 bản ghi chưa gán nhãn.
- `audit.json`: thống kê kiểm tra metadata, mô tả lặp và liên kết giữa các video.

SHA-256 của `content.jsonl`: `ea8dd14b32e595a60f0cfb989e2595725d63661c5397b4f53e3cb5bca6abad67`.

Thời điểm hoàn tất thu thập: **10:17 ngày 29/11/2026, giờ Việt Nam**. Lượt lấy mẫu không có mục video bị thiếu ở bước `videos.list`; điều này không chứng minh không có nội dung riêng tư/đã xóa ngoài danh sách API trả về. Call Me Duy trả về 66 mục uploads trong lượt truy vấn này, không suy ra tổng số video lịch sử của kênh.

| Kênh | Số video | Không có mô tả | Khoảng ngày xuất bản (UTC) | Tiêu đề chứa `#shorts` |
| --- | ---: | ---: | --- | ---: |
| Vật Vờ Studio | 70 | 0 | 28/10/2026–28/11/2026 | 30 |
| Call Me Duy | 66 | 59 (89,4%) | 16/12/2025–25/11/2026 | 0 |
| Khoai Lang Thang | 70 | 0 | 03/07/2024–29/11/2026 | 0 |
| Tổng | 206 | 59 (28,6%) | 03/07/2024–29/11/2026 | 30 |

Không suy định dạng Shorts từ hashtag. Các kênh có khoảng thời gian rất khác nhau; không dùng mẫu này để so sánh tốc độ đăng hoặc xu hướng giữa kênh. Giữ cả 206 thay vì cắt xuống đúng 200 vì 200 chỉ là mốc khảo sát, không phải yêu cầu cỡ mẫu.

Chạy lại kiểm tra trên dữ liệu đã lưu, không gọi API:

```powershell
./.venv/Scripts/python.exe scripts/audit_pilot.py data/raw/youtube-pilot-01
```

## Phát hiện ảnh hưởng thiết kế

1. **Không thể dùng lĩnh vực nổi tiếng của creator thay nhãn nội dung.** Trong mẫu Call Me Duy có hoa hậu, du lịch, tóc, phim và vlog cá nhân. Nội dung Vật Vờ Studio có xe, gia dụng, game và vlog du lịch. Khoai Lang Thang cũng có lời nhắn cá nhân và nội dung phim/quảng bá.
2. **Mô tả không rỗng chưa chắc thêm thông tin.** Audit tìm được ba nhóm mô tả giống hệt nhau, có kích thước 11, 7 và 2 video. Có các mô tả chủ yếu là quảng cáo SIM, liên kết mạng xã hội hoặc thông tin kênh. Chưa tự xóa chúng; cần giữ raw và thử nghiệm text chuẩn hóa riêng để tránh suy chủ đề từ footer lặp.
3. **Cây v0.1 chưa bao phủ đủ.** Có ca ô tô, chăm sóc tóc, viễn thông, an ninh mạng, gia dụng, game và vlog cá nhân. Cần quyết định mở thêm nhánh hay giữ ngoài cây; không ép mọi ca vào node gần nhất.
4. **Đa chủ đề có ví dụ thực tế.** Vlog quay thử điện thoại ở Kyrgyzstan, nấu tiệc trong trải nghiệm địa phương và hành trình ẩm thực đều làm rõ nhu cầu quy tắc trọng tâm và đa nhãn.
5. **Thiếu media phải được biểu diễn riêng.** Các title như “Vũ khí bí mật” hoặc “Khoai đã bị chèn ép trên chiếc xe này” không đủ để kết luận chủ đề từ text. Footer tự giới thiệu của kênh không bù được phần thông tin thiếu.
6. **Có nguy cơ rò rỉ do video tổng hợp.** `aciA17SmOQA` tự mô tả là bản tổng hợp Madagascar và liên kết tám tập lẻ cùng có trong pilot. `Y4l-tOhyxxg` tự mô tả là tổng hợp hành trình Hồng Kông. Cần nhóm nội dung gốc trước khi chia train/dev/test. Liên kết giữa video chỉ là tín hiệu rà soát, không tự chứng minh trùng nội dung.

## 36 ca khảo sát ranh giới

Mỗi ID mở được bằng `https://www.youtube.com/watch?v=<ID>` và tra lại được trong JSONL. “Ứng viên” nghĩa là gợi ý dựa trên title/description theo cây v0.1; “Rà soát” nghĩa là chưa chốt đường dẫn. “Ngoài cây” chỉ nói về cây v0.1, không phải thiếu nội dung.

| Video ID | Nhận xét / đường dẫn ứng viên | Điểm cần chốt |
| --- | --- | --- |
| `ER5EZzA5WAY` | `technology → personal_devices` | So sánh thiết bị; không gán viễn thông từ quảng cáo SIM trong footer |
| `AVwovgg3CUI` | `technology → software` | Nội dung gói Facebook; mô tả lặp không thay trọng tâm title |
| `rfgyMak57sA` | Rà soát | Danh sách có thiết bị cá nhân, máy sấy, quạt và túi; cần nhánh gia dụng hoặc giới hạn trọng tâm |
| `3QCS7a8JGFw` | Rà soát | Quay thử điện thoại trong hành trình Kyrgyzstan; ứng viên cả `personal_devices` và `destinations` |
| `OPZQC6i45HI` | Rà soát | Livestream chơi game có nêu kiểm tra phần cứng; phân biệt game giải trí với review hiệu năng |
| `4iREpEUwXhI` | `technology → software` | Trọng tâm cập nhật hệ điều hành, không gán phần cứng chỉ vì nhắc điện thoại |
| `YmGSHuqAPw4` | Ngoài cây | Thay đổi mẫu ô tô; thiếu nhánh phương tiện |
| `9RSPLB-SjTA` | Rà soát | Robot hút bụi, nồi điện, bình giữ nhiệt, đèn và pin dự phòng trong một video |
| `IG2Vf74sUvo` | Ngoài cây | Nguyên lý/bảo dưỡng xe REEV; chưa có nhánh phương tiện |
| `cuH8QUARqQ0` | Ứng viên dừng tại `technology` | Thảo luận quy định/thị trường thiết bị; chưa rõ thuộc personal_devices theo định nghĩa hiện tại |
| `932UYCuip7I` | Ứng viên dừng tại `technology` | Sự cố an ninh mạng, chưa có nhánh security |
| `xrYu8VSyCIg` | Ứng viên dừng tại `technology` | So sánh dịch vụ mạng; chưa có nhánh connectivity |
| `k61-2ORhe8U` | Ngoài cây | Chủ đề cuộc thi hoa hậu; không mặc định makeup |
| `usWnQPi4KTk` | Thiếu thông tin | Chỉ có phản ứng về da nâu; chưa đủ biết là hướng dẫn làm đẹp hay tiểu phẩm |
| `xnBk8EIhJ3k` | Ngoài cây | Dầu gội khô thuộc chăm sóc tóc, không ép vào skincare |
| `g4rJmf2UcxU` | Thiếu thông tin | Một tên địa danh chưa đủ phân biệt hành trình, cảnh quay, lời kể hoặc nội dung khác |
| `FjxF1x_EgYs` | `beauty → skincare` | Đề nghị xếp tẩy trang vào làm sạch; xác nhận quy tắc với annotator |
| `qMLaNaAvrKY` | `beauty → skincare` | Title nêu liệu trình cho da; cần giới hạn nhánh với nội dung y khoa, không suy hiệu quả liệu trình |
| `HitaZg0qWbw` | `beauty → makeup` | Nhận diện được miền makeup nhưng chưa biết sản phẩm cụ thể |
| `mGK4UBOagcw` | Thiếu thông tin | Title mơ hồ, không có mô tả |
| `yK5QO0FmYE8` | `beauty → skincare` | Mua đồ skincare; địa danh trong title không tự tạo nhãn du lịch |
| `TlJnBDW7nIY` | `food → cooking` | Title nêu hoạt động nấu ăn; không suy nhãn từ danh tính người xuất hiện |
| `VBQSERDzcnw` | Ngoài cây | Làm tóc Braid; cần nhánh haircare_styling nếu mở rộng |
| `Yd3XskX6kc4` | Rà soát | SFX/Avatar: có thể makeup hóa trang hoặc quảng bá phim; footer mỹ phẩm không đủ phân xử |
| `V7kcd4McH_I` | Rà soát | Du lịch, món ăn và bối cảnh quay MV; không thêm nhãn âm nhạc chỉ vì có link MV |
| `B1qT38bVsXc` | `travel → local_experiences` | Trải nghiệm địa phương và văn hóa trà; không mặc định cooking |
| `rJiDjip4Hrc` | Rà soát | Nấu tiệc và sinh hoạt/văn hóa địa phương; ứng viên `cooking` cùng `local_experiences` |
| `WX8DYuSwlL4` | Ngoài cây | Lời tự sự/nhìn lại tuổi mới; không tự là du lịch vì nhắc chuyến đi |
| `vMHxq5faURs` | Rà soát | Đi chợ Tết và nội dung quà tặng/quảng bá; chưa rõ trọng tâm từ metadata |
| `aciA17SmOQA` | Rà soát | Tổng hợp hành trình và ẩm thực; cần nhóm với tập lẻ trước khi chia tập |
| `SSW_gxnnr84` | Ngoài cây | Lời nhắn cảm ơn khán giả; footer du lịch không quyết định chủ đề |
| `g-1pX8rQLD4` | Rà soát | Bữa ăn trong trải nghiệm địa phương; phân biệt cooking, dining và local_experiences |
| `Y4l-tOhyxxg` | Rà soát | Tổng hợp du lịch ẩm thực; chưa ép thành một nhãn duy nhất |
| `mR62-KT6pbw` | Rà soát | Nấu đám và văn hóa địa phương, không chỉ công thức nấu ăn |
| `7qju45ab-Zk` | Ngoài cây | Phim ngắn/MV Tết; thiếu nhánh giải trí |
| `xWwj3Wk8kpo` | Thiếu thông tin | Mô tả chỉ có thông tin kênh, không giải thích câu chuyện trong title |

Các ca này được chọn để tìm vấn đề, không lấy ngẫu nhiên. Không dùng tỷ lệ trong 36 ca để suy tỷ lệ ngoài cây/thiếu thông tin/đa nhãn trên 206 video. Chưa có support nhãn được xác nhận cho từng node.

## Đề xuất bước kế tiếp

Giữ cây v0.1 làm mốc thảo luận; chưa tự thêm mọi nhánh chỉ vì thấy một ví dụ. Đề xuất trình giảng viên **đa nhãn và cho dừng ở node cha**, đồng thời giữ trạng thái thiếu thông tin/ngoài cây/rà soát riêng. Bổ sung định nghĩa “chủ đề trọng tâm” bằng các ca ở trên trước khi gán nhãn toàn bộ.

Ưu tiên lấy thêm nguồn có nội dung chăm sóc da/trang điểm với title/description đủ rõ và nhiều creator cho mỗi miền. Với chăm sóc tóc, có hai lựa chọn cần xác nhận: mở nhánh beauty hoặc giữ ngoài cây. Ô tô, gia dụng và giải trí cần quyết định phạm vi riêng. Nếu giữ cây hẹp, giữ một phần ca ngoài cây trong bộ đánh giá để kiểm tra khả năng từ chối.

Chưa cần train model trên 206 bản ghi này. Công việc tiếp theo là duyệt cây/phạm vi, gán thử với người thật, xử lý nhóm nội dung gốc và lập dataset split; sau đó mới chuyển schema/inference/profile/dashboard/test sang classifier phân cấp.
