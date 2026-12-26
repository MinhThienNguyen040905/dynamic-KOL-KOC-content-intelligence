# SE363 · Nhóm 25 · Báo cáo bổ sung ngày 26/12/2026

**Đề tài:** Theo dõi nội dung KOL/KOC qua từng bài đăng  
**Sinh viên thực hiện:** Nguyễn Minh Thiện · 23521483  
**Mã nguồn:** https://github.com/MinhThienNguyen040905/dynamic-KOL-KOC-content-intelligence

## Đối chiếu góp ý ngày 22/12/2026

| Hạng mục | Kết quả và minh chứng | Việc còn lại |
| --- | --- | --- |
| 1. Chốt chủ đề, guideline, 300 bài và kappa | Guideline v1.0 có 8 chủ đề. Hai phiếu điền đủ 25 bài thử và 300 bài chính thức. 325/325 bài trùng tình trạng và cả 8 cờ, 142/142 ghi chú có nội dung trùng nhau, và ngày gán trùng ở mọi dòng. Kappa giữa hai file là 1,000 ở cả 8 nhãn trong mỗi vòng. Không có dòng bất đồng. [Hồ sơ đối chiếu](01-gan-nhan/README.md) | Cần xác minh hai phiếu gốc được điền độc lập trước khi dùng kappa làm minh chứng. Chưa đối chiếu các phiếu với đề xuất AI. |
| 2. So sánh mô hình và kết hợp theo tầng | Có baseline TF-IDF/LinearSVC, các lượt PhoBERT và demo Qwen3-VL 2B. PhoBERT 016 đạt 67,38% dev micro-F1 cấp 1 trên nhãn AI. [Kết quả](03-danh-gia/ket_qua_phobert.json) | Đánh giá SVM, PhoBERT và VLM zero-shot trên tập test nhãn người chung đã lọc bài và bản gần trùng thuộc train/tune. Chọn ngưỡng chuyển ca khó trên dev riêng. |
| 3. Phân bố chủ đề và chia tập | Snapshot đã xuất có 11.665 bài hoặc video. Tập train 017 có 327–709 bài mỗi nhãn cấp 1, train 018 có 341–919. Dev thiếu Game. Test thiếu Sức khỏe và Động vật, thiên nhiên. [Thống kê](03-danh-gia/phan_bo_theo_nhan.csv) | Chọn tập test có đủ mẫu theo nhóm. Sau đánh giá, bổ sung dữ liệu train cho các nhãn yếu. |
| 4. Kafka/Spark và theo dõi theo thời gian | Demo 3 bài hoàn tất, 1 bài có nhãn và 2 cần rà soát. p50 4,73 phút, p95 5,20 phút. Biểu đồ có 5 tài khoản, mỗi tài khoản 50 bài gần nhất trong dataset 017 có nhãn AI. [Demo](05-streaming/drive-stream-demo-20261218.json) · [Biểu đồ theo tháng](04-chu-de-theo-thang/bieu-do.html) | Đo bài/phút và độ trễ đầu-cuối trên lô lớn hơn, cùng lô và cùng cấu hình máy khi so VLM toàn bộ với phương án chuyển ca khó. |
| 5. Tên, MSSV và minh chứng | Trang đầu slide ghi tên, MSSV. ZIP kèm snapshot mã nguồn và dữ liệu. [Slide bổ sung](SE363_Nhom25_Bo_sung.pptx) | Xác nhận MSSV và danh sách thành viên nộp chính thức trước khi gửi. |

## Kết quả phân loại chủ đề

| Mô hình | Train/dev/test | Dev micro-F1 cấp 1 | Dev macro-F1 cấp 1 | Dev micro-F1 nhãn con |
| --- | ---: | ---: | ---: | ---: |
| PhoBERT 016 | 8.091/142/141 | 67,38% | 45,59% | 44,81% |
| PhoBERT 017 | 8.176/142/141 | 64,56% | 45,23% | 44,22% |
| PhoBERT 018 | 9.650/142/141 | 66,90% | 47,57% | 43,17% |

Các điểm trên dùng nhãn AI. Ba checkpoint chưa triển khai và artifact chưa ghi điểm test.
TF-IDF/LinearSVC đạt 63,38% dev micro-F1 và 54,95% test micro-F1 trong thí nghiệm trước trên dataset khác phiên bản.
Bộ 300 phiếu gán nhãn có 219 bài khớp train 017. So sánh ba mô hình cần một tập test nhãn người riêng.

## Cách mở minh chứng

- `01-gan-nhan/` chứa hai Excel đã nhận, guideline, CSV của từng phiếu, bảng kappa, file phân xử và script chạy lại.
- `02-du-lieu/` chứa bản xuất metadata, đề xuất nhãn AI, dataset/metrics 016–017 và taxonomy nháp. Thư mục `03-danh-gia/` bổ sung kết quả 018 và thống kê theo nhãn.
- Mở `04-chu-de-theo-thang/bieu-do.html` bằng trình duyệt. Dữ liệu bảng tháng và danh sách bài kèm URL ở cùng thư mục. Chỉ số là tỷ trọng trong số bài được chọn từng tháng. Một bài có thể có nhiều nhãn.
- `05-streaming/` chứa artifact demo 3 bài. Mẫu quá nhỏ để dùng làm kết quả benchmark hệ thống.
- Giải nén `06-ma-nguon.zip` để xem mã nguồn và hướng dẫn chạy. Link GitHub nằm đầu báo cáo. Commit snapshot được ghi ở cuối.

Commit mã nguồn: `f759cd79a9976e3fea8682743be0c7ee3db47fe0`.
