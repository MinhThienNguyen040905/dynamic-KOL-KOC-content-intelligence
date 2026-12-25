# Yêu cầu và điều kiện nghiệm thu

**FR-15 bổ sung 11/12/2026 theo yêu cầu người dùng, chưa được giảng viên xác nhận:**
AI tự thêm/kích hoạt nhánh khi đủ evidence, qua guard và model review; có snapshot,
version, lịch sử, historical validation và rollback. Đã có triển khai V2 riêng và
test mock; chưa chứng minh độ đúng ngữ nghĩa hoặc profile/backfill. Xem
[policy và vận hành](18-automatic-taxonomy.md).

## Căn cứ ưu tiên

Ngày **25/11/2026**, nhóm xác nhận giảng viên giới hạn AI của đề tài vào **phân loại chủ đề theo cây**. Áp dụng chỉ đạo này thay cho yêu cầu AI rộng hơn trong đề xuất ban đầu. Giữ pipeline streaming/near-real-time và đánh giá hệ thống của SE363.

Taxonomy chưa được giảng viên cung cấp. Chưa chốt một nội dung có một hay nhiều đường dẫn nhãn, số tầng và khả năng dừng ở nút cha. Không xem cây minh họa là yêu cầu chính thức.

**Góp ý slide tiến độ xem ngày 22/12/2026.** Giảng viên yêu cầu kiểm chứng độ đồng thuận của hai người gán cùng 300 bài trong phạm vi 6–10 nhóm, nộp guideline và minh chứng, so sánh mô hình trên cùng test, thống kê phân bố nhãn, đo hiệu năng Kafka/Spark và bổ sung thông tin thành viên. Nhóm đã chuẩn bị thí nghiệm 8 nhóm cấp 1 theo bản nháp để đáp ứng phần gán nhãn. [Đối chiếu góp ý với tiến độ ngày 25/12](49-se363-review-followup.md)

**Cập nhật của nhóm 29/11/2026:** mục tiêu đầu vào là video YouTube/TikTok và bài Facebook/Instagram có nhiều media. Thiết kế cây v0.2 và chính sách đa nhãn/dừng tại cha vẫn là đề xuất. Hợp đồng V2 chuẩn bị đầu vào đã có; yêu cầu bên dưới chỉ hoàn thành khi có minh chứng tích hợp, không chỉ schema. Xem [thiết kế đa phương thức](15-multimodal-system.md).

## Yêu cầu chức năng mục tiêu

Các ID dưới đây được giữ để tiện đối chiếu, nhưng nội dung FR-04/05/07 đã thay đổi theo phạm vi mới.

| ID | Yêu cầu | Minh chứng nghiệm thu |
| --- | --- | --- |
| FR-01 | Quản lý nguồn/tài khoản KOL theo dõi | Collector dùng đúng cấu hình |
| FR-02 | Thu thập bài đăng/video và metadata cần cho phân loại | Có nguồn, ID, timestamp và trạng thái dữ liệu thiếu; comment/engagement không bắt buộc |
| FR-03 | Đưa dữ liệu qua Kafka và Spark | Truy vết được input đến kết quả |
| FR-04 | Phân loại chủ đề theo cây đã chốt | Đường dẫn gồm các node hợp lệ và đúng quan hệ cha–con |
| FR-05 | Quản lý phiên bản taxonomy và các trường hợp chưa phân loại được | Có taxonomy ID/version, trạng thái thiếu thông tin/ngoài cây; không tự sinh nhãn |
| FR-06 | Cập nhật profile chủ đề theo KOL/thời gian | Không đếm trùng; phiên bản phân tích cũ không cộng vào kết quả hiện hành |
| FR-07 | Lọc theo KOL, thời gian và nhánh chủ đề | Lọc nút cha truy xuất đúng các nội dung thuộc nhánh con |
| FR-08 | Mở nội dung nguồn từ số liệu tổng hợp | Xem ID, link, văn bản nguồn và đường dẫn nhãn |
| FR-09 | Replay để demo và kiểm tra tải | Run ID, mode và cấu hình replay được ghi nhận |
| FR-10 | Chuẩn hóa nội dung từ bốn nền tảng mục tiêu | Adapter nguồn được kiểm chứng; phân biệt collector thật với fixture/nguồn chưa truy cập được |
| FR-11 | Transcript từ model STT bên ngoài cho video có audio truy cập được | Provider/version/checksum và trạng thái; lỗi/không có lời nói được biểu diễn rõ |
| FR-12 | Dùng ảnh đính kèm và thumbnail/ảnh bìa video, có thể thêm OCR | Giữ thứ tự ảnh, liên kết thumbnail với video; không lấy chuỗi frame; URL chưa tải không giả là ảnh ready |
| FR-13 | Kết hợp đa phương thức và hoạt động khi thiếu nguồn | Báo modalities dùng/thiếu, kiểm thử text-only/image-only và từ chối khi không đủ thông tin |
| FR-14 | Phân loại ở cấp nội dung gốc | Một album/bài nhiều video chỉ đóng góp tối đa một lần/content/node; artifact đến muộn thay input version |

## Yêu cầu phi chức năng

| ID | Yêu cầu | Minh chứng nghiệm thu |
| --- | --- | --- |
| NFR-01 | Idempotency | Gửi lại input không tăng số nội dung hoặc đóng góp vào profile |
| NFR-02 | Chính sách dữ liệu đến muộn | Kiểm thử cập nhật và reconciliation theo thiết kế đã triển khai |
| NFR-03 | Phục hồi sau restart | Khôi phục checkpoint và đối soát input/completed/pending/DLQ |
| NFR-04 | Lỗi inference không làm mất input | Retry có giới hạn, DLQ và xử lý lại được |
| NFR-05 | Đo hiệu năng | p50/p95 latency, throughput, lag, lỗi và tài nguyên |
| NFR-06 | Tái lập | Ghi code/model/taxonomy/data version, tham số và cấu hình |
| NFR-07 | Quản lý secret | Biến môi trường; không commit credential |
| NFR-08 | Tính hợp lệ phân cấp | Không chu trình, không node mồ côi; output không chứa đường dẫn không tồn tại |
| NFR-09 | Provenance và tính đúng của media | Media ID, thứ tự, parent video, URI/checksum, extractor version và kết quả gắn đúng revision |
| NFR-10 | Chi phí và độ trễ đa phương thức | Đo riêng download/STT/OCR/encoder/classifier; có giới hạn input được version hóa |

## Quy tắc hiển thị và tổng hợp

- Hiển thị cây, số mẫu, khoảng thời gian và phiên bản taxonomy/model đang xem.
- Đếm một nội dung tối đa một lần tại mỗi node, dù nhiều đường dẫn cùng đi qua node đó.
- Nếu đa nhãn, các nhánh có thể chồng lấp; tỷ lệ của các nhánh không nhất thiết cộng thành 100%.
- Hiển thị riêng pending, thiếu thông tin và ngoài taxonomy; không ép chúng vào một chủ đề.
- Không so sánh trực tiếp số liệu dùng taxonomy khác phiên bản khi chưa có mapping hoặc phân loại lại.
- Nếu còn hiển thị engagement, giữ snapshot và định nghĩa mẫu số riêng; không dùng chúng để suy ra chủ đề.

## Điều kiện hoàn thành MVP

Cây và chính sách gán nhãn được chốt; có tập nhãn được kiểm tra, test set tách biệt, baseline và kết quả phân cấp. FR-01 đến FR-14 và NFR-01 đến NFR-10 có minh chứng theo phạm vi nguồn đã xác nhận; nguồn không truy cập được phải ghi rõ giới hạn và thống nhất lại phạm vi, không dùng fixture thay minh chứng thu thật. Demo dữ liệu mới cập nhật profile ở cấp bài gốc và thể hiện thiếu modality; có báo cáo AI và hệ thống. Ngưỡng chất lượng/hiệu năng chốt sau pilot, trước đánh giá cuối.

Các test của prototype cũ chỉ chứng minh luồng tích hợp cũ; chưa nghiệm thu classifier phân cấp.
