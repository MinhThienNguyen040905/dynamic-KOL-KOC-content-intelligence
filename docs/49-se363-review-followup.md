# Theo dõi góp ý giảng viên SE363 · Nhóm 25

**Cập nhật 26/12/2026, giờ Việt Nam.** Góp ý dựa trên slide tiến độ giảng viên xem ngày 22/12/2026. Nhóm ưu tiên kiểm chứng nhãn nguồn bằng người và so sánh mô hình trên một tập test chung.

## Năm hạng mục

| Hạng mục giảng viên góp ý | Tiến độ đã kiểm tra | Việc còn làm |
| --- | --- | --- |
| **1. Chốt 6–10 chủ đề, hai người gán 300 bài, đo kappa** | Đã có guideline v1.0 cho 8 nhóm cấp 1 và hai phiếu điền đủ 25 bài thử, 300 bài chính thức. Hai file trùng toàn bộ trạng thái, cờ chủ đề, ngày và ghi chú. Kappa giữa hai file là 1,000. | Xác minh hai bản gốc được điền độc lập. Sau khi xác nhận nguồn phiếu, chốt nhãn người rồi đối chiếu với đề xuất AI. |
| **2. So sánh các mô hình trên cùng test rồi kết hợp theo tầng** | Có baseline TF-IDF/SVM, checkpoint PhoBERT 016 và luồng Qwen3-VL đã chạy demo. PhoBERT 016 đạt **67,38% micro-F1 trên dev có nhãn AI**. | Khóa một tập test có nhãn người, cùng phạm vi chủ đề cho TF-IDF/SVM, PhoBERT 016 và Qwen3-VL zero-shot. Loại bài đã dùng để train/tune và các bản gần trùng trước khi khóa. Chọn ngưỡng chuyển ca khó sang VLM ở dev riêng, rồi chạy các mô hình và phương án kết hợp trên cùng test. Ghi rõ đầu vào từng mô hình, micro/macro-F1 và số mẫu theo nhãn. |
| **3. Thống kê phân bố và làm giàu nhãn ít mẫu** | Trên nhãn AI, train 017 có đủ 16 nhóm với **327–709** bài mỗi nhóm. Train 018 có **341–919** bài mỗi nhóm. Tập dev/test cố định vẫn thiếu Game ở dev và thiếu Sức khỏe, Động vật, thiên nhiên ở test. | Làm thống kê song song với vòng gán nhãn. Dùng số mẫu theo chủ đề khi thiết kế test nhãn người. Sau đánh giá, phân tích lỗi và bổ sung mẫu train theo nhãn yếu. |
| **4. Chạy Kafka/Spark và đo bài/phút** | Có demo streaming ngày 18/12 hoàn tất 3 bài, gồm 1 bài phân loại và 2 bài cần rà soát. Artifact có số liệu độ trễ của lượt demo nhỏ. [Minh chứng streaming](../data/experiments/drive-stream-demo-20261218.json) | Dùng cùng lô bài và cấu hình máy để đo số bài hoàn tất/phút, độ trễ đầu-cuối p50/p95 và số lỗi. Đo VLM cho mọi bài và đo phương án mô hình nhẹ kết hợp VLM sau khi tích hợp mô hình đã train vào pipeline. |
| **5. Ghi tên, MSSV và bổ sung minh chứng khi nộp** | Có mã nguồn trong repo và gói minh chứng cục bộ với dữ liệu cào, đề xuất AI, các tập dữ liệu và kết quả PhoBERT 016/017. Chưa xác minh slide cuối đã có tên, MSSV và các liên kết nộp. | Bổ sung thông tin thành viên, link repo và gói minh chứng lên slide hoặc hồ sơ nộp. Ghi nguồn nhãn bên cạnh mỗi kết quả F1. Bổ sung hồ sơ độ đồng thuận sau khi hai người gán xong. |

Góp ý còn yêu cầu minh họa **chủ đề thay đổi theo thời gian**. Hồ sơ bổ sung đã có biểu đồ cho 5 tài khoản, mỗi tài khoản 50 bài gần nhất có nhãn AI trong snapshot 017. Biểu đồ ghi mẫu số theo tháng, dùng ngày đăng UTC+7 và kèm danh sách 250 bài nguồn. Tỷ trọng phản ánh mẫu đã gán nhãn trong snapshot.

Hồ sơ cục bộ nằm ở `outputs/se363-ho-so-nop/SE363_Nhom25_Ho_so_bo_sung.zip`. Gói gồm slide bổ sung, bảng đối chiếu góp ý, kết quả hai phiếu đang chờ xác minh độc lập, dữ liệu và snapshot mã nguồn. Đã chạy lại script từ ZIP và đối chiếu hai bảng kappa. Kiểm tra MSSV và danh sách thành viên trước khi gửi.

## Bàn giao vòng gán nhãn

Phạm vi thử gồm **Công nghệ, Làm đẹp, Thời trang, Ẩm thực, Du lịch, Thể thao, Giải trí và Game**. Mỗi bài có ba trạng thái Hợp lệ, Ngoài, Thiếu và tám cờ chủ đề 0/1. Cả hai người đọc cùng tiêu đề, mô tả và gán độc lập. Lấy mẫu từ đề xuất AI trong campaign 017 để có độ phủ, xáo trộn thứ tự và bỏ nhãn AI khỏi cả hai file Excel. Tám nhóm là phạm vi thí nghiệm của nhóm. Cây hiện hành vẫn là bản nháp.

- Trên máy dự án, người thứ nhất dùng [Phiếu A](../outputs/se363-iaa/SE363_Gan_nhan_A.xlsx), người thứ hai dùng [Phiếu B](../outputs/se363-iaa/SE363_Gan_nhan_B.xlsx). Mỗi người chỉ nhận một phiếu. Lưu cả hai phiếu có nhãn khi nộp từng vòng.
- [Gói điều phối riêng](../outputs/se363-iaa/SE363_Bo_dieu_phoi_rieng.zip) chứa `DIEU_PHOI.md`, `danh_gia.py` và bảng nối với đề xuất AI. Giữ kín tới khi chốt nhãn người. Chat sau có thể chạy tổng hợp khi nhận đủ hai phiếu, rồi trả phiếu phân xử nếu có bất đồng. Các file này là artifact local.
- Minh chứng giảng viên yêu cầu gồm guideline có phiên bản, hai file nhãn riêng có mã bài/người gán/ngày/nhãn, script và bảng Cohen’s kappa từng nhãn có số mẫu, cùng file phân xử có nhãn A/B, nhãn cuối và lý do. Mốc tham khảo từ góp ý là 0,6 và 0,8. Với kết quả thấp hơn 0,6, xem lại guideline và giữ kết quả của các vòng.
- Kết quả kiểm tra hai phiếu đã gửi nằm ở `outputs/se363-iaa-ket-qua/`. Vòng thử trùng 25/25 bài và 17/17 ghi chú có nội dung. Vòng chính thức trùng 300/300 bài và 125/125 ghi chú có nội dung. Không có dòng bất đồng để phân xử theo hai file này. Chưa dùng cặp phiếu để đối chiếu đề xuất AI vì cần xác minh độc lập.
- Hai bản cục bộ mang hậu tố `_MO_PHONG_AI.xlsx` trong `outputs/se363-iaa-mo-phong/` dùng thử quy trình. Cùng một AI tạo cả hai, với phiếu B đổi cách diễn giải ở một số ca ranh giới. Giữ ghi chú về nguồn AI khi chạy thử. Chỉ dùng phiếu do hai người gán độc lập để báo cáo Cohen’s kappa cho giảng viên.
- **Bộ 300 làm kiểm tra đồng thuận và chất lượng nhãn nguồn.** Đối chiếu snapshot 017 cho thấy 219 bài khớp train, 3 khớp dev, 3 khớp test và 75 chưa khớp theo khóa nhóm/khóa nội dung. Chuẩn bị riêng tập test có nhãn người cho so sánh model. Kiểm tra cả bài gốc lẫn bản gần trùng trên tất cả dữ liệu dùng để train hoặc chỉnh ngưỡng của các model được so sánh.

## Snapshot dữ liệu và huấn luyện

- **11.665** là số bài/video trong snapshot dữ liệu cào đã xuất. Có thể dùng gói này làm minh chứng phần dữ liệu, kèm README giải thích từng nhóm file. [Gói minh chứng cục bộ](../.local/submission/se363-nhom25-minh-chung-du-lieu.zip)
- **016** hoàn thành, có **8.091/142/141** mẫu train/dev/test. Điểm dev micro-F1 67,38% là mốc tốt nhất trong các lượt 016–018 đã kiểm tra tại thời điểm này. Checkpoint 016 ghi `deployed=false`.
- **017** hoàn thành, có **8.176/142/141** mẫu train/dev/test, đạt **64,56% dev micro-F1** trên nhãn AI. Cả hai lượt 016/017 đều đã xác nhận cleanup Colab. Dataset và metrics của hai lượt có trong gói minh chứng local.
- **018** dùng dataset **9.650/142/141** từ các đề xuất đã lưu, tăng 1.474 mẫu train so với 017. Run `1e0b800f2db545f1` hoàn tất trên Tesla T4, xác nhận cleanup Colab lúc 00:44 ngày 26/12 và đạt **66,90% dev micro-F1** trên nhãn AI. Checkpoint ghi `deployed=false`.

Nguồn đối chiếu trên máy là `%LOCALAPPDATA%/kol-phobert/autolearn/`, bên dưới các thư mục `kol-continuous-20261224-016`, `kol-continuous-20261224-017` và `kol-continuous-20261225-018`. Đọc `round-01/dataset/manifest.json` để lấy quy mô/phân bố, `best-candidate.json` để xem checkpoint được chọn và `round-01/training/run.json` để xem trạng thái. [Ngữ cảnh vận hành](PROJECT_CONTEXT.md)
