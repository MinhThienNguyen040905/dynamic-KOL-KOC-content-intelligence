# Theo dõi góp ý giảng viên SE363 · Nhóm 25

**Mốc kiểm tra 25/12/2026, 23:44 giờ Việt Nam.** Góp ý dựa trên slide tiến độ giảng viên xem ngày 22/12/2026. Phần việc dưới đây tổng hợp góp ý đó, trao đổi sau đó về độ đồng thuận và kế hoạch nhóm điều chỉnh theo bằng chứng hiện có.

## Năm hạng mục

| Hạng mục giảng viên góp ý | Tiến độ đã kiểm tra | Việc còn làm |
| --- | --- | --- |
| **1. Chốt 6–10 chủ đề, hai người gán 300 bài, đo kappa** | Đã chuẩn bị guideline v1.0 cho 8 nhóm cấp 1 thuộc taxonomy nháp `draft-0.2`, hai phiếu độc lập, 25 bài thử và 300 bài chính thức. Đã kiểm thử script tính kappa, tạo phiếu phân xử và đối chiếu AI bằng dữ liệu thử. | Ưu tiên cao nhất. Hai thành viên gán độc lập 25 bài, xem các ca bất đồng và chốt guideline. Sau đó gán độc lập cùng 300 bài, tính kappa trước khi phân xử, rồi đối chiếu đề xuất AI với nhãn người đã chốt. Tham khảo cách các nghiên cứu mô tả xây dựng dataset và quy trình gán nhãn khi viết báo cáo. |
| **2. So sánh các mô hình trên cùng test rồi kết hợp theo tầng** | Có baseline TF-IDF/SVM, checkpoint PhoBERT 016 và luồng Qwen3-VL đã chạy demo. PhoBERT 016 đạt **67,38% micro-F1 trên dev có nhãn AI**. | Khóa một tập test có nhãn người, cùng phạm vi chủ đề cho TF-IDF/SVM, PhoBERT 016 và Qwen3-VL zero-shot. Loại bài đã dùng để train/tune và các bản gần trùng trước khi khóa. Chọn ngưỡng chuyển ca khó sang VLM ở dev riêng, rồi chạy các mô hình và phương án kết hợp trên cùng test. Ghi rõ đầu vào từng mô hình, micro/macro-F1 và số mẫu theo nhãn. |
| **3. Thống kê phân bố và làm giàu nhãn ít mẫu** | Tập train 017 có đủ 16 nhóm, mỗi nhóm có **327–709** bài mang nhãn. Dev thiếu Game. Test thiếu Sức khỏe và Động vật, thiên nhiên. Đây là thống kê từ nhãn AI trong dataset 017. | Sử dụng thống kê khi thiết kế test nhãn người và báo số mẫu từng nhóm. Sau đánh giá, phân tích lỗi và bổ sung mẫu train theo nhãn yếu. |
| **4. Chạy Kafka/Spark và đo bài/phút** | Có demo streaming ngày 18/12 hoàn tất 3 bài, gồm 1 bài phân loại và 2 bài cần rà soát. Artifact có số liệu độ trễ của lượt demo nhỏ. [Minh chứng streaming](../data/experiments/drive-stream-demo-20261218.json) | Dùng cùng lô bài và cấu hình máy để đo số bài hoàn tất/phút, độ trễ đầu-cuối p50/p95 và số lỗi. Đo VLM cho mọi bài và đo phương án mô hình nhẹ kết hợp VLM sau khi tích hợp mô hình đã train vào pipeline. |
| **5. Ghi tên, MSSV và bổ sung minh chứng khi nộp** | Có mã nguồn trong repo và gói minh chứng cục bộ với dữ liệu cào, đề xuất AI, các tập dữ liệu và kết quả PhoBERT 016/017. Chưa xác minh slide cuối đã có tên, MSSV và các liên kết nộp. | Bổ sung thông tin thành viên, link repo và gói minh chứng lên slide hoặc hồ sơ nộp. Ghi nguồn nhãn bên cạnh mỗi kết quả F1. Bổ sung hồ sơ độ đồng thuận sau khi hai người gán xong. |

Góp ý còn yêu cầu minh họa **chủ đề thay đổi theo thời gian**. Pipeline đã có profile theo người sáng tạo và mốc thời gian. Phần minh chứng nên chọn 5–10 KOL, lấy khoảng 50 bài gần nhất mỗi người và trình bày tỷ trọng chủ đề theo tháng, kèm số bài từng tháng. Chưa xác minh đã có biểu đồ báo cáo theo thiết kế này.

## Bàn giao vòng gán nhãn

Phạm vi thử gồm **Công nghệ, Làm đẹp, Thời trang, Ẩm thực, Du lịch, Thể thao, Giải trí và Game**. Mỗi bài có ba trạng thái Hợp lệ, Ngoài, Thiếu và tám cờ chủ đề 0/1. Cả hai người đọc cùng tiêu đề, mô tả và gán độc lập. Lấy mẫu từ đề xuất AI trong campaign 017 để có độ phủ, xáo trộn thứ tự và bỏ nhãn AI khỏi cả hai file Excel. Tám nhóm là phạm vi thí nghiệm của nhóm. Cây hiện hành vẫn là bản nháp.

- Trên máy dự án, người thứ nhất dùng [Phiếu A](../outputs/se363-iaa/SE363_Gan_nhan_A.xlsx), người thứ hai dùng [Phiếu B](../outputs/se363-iaa/SE363_Gan_nhan_B.xlsx). Mỗi người chỉ nhận một phiếu. Lưu cả hai phiếu có nhãn khi nộp từng vòng.
- [Gói điều phối riêng](../outputs/se363-iaa/SE363_Bo_dieu_phoi_rieng.zip) chứa `DIEU_PHOI.md`, `danh_gia.py` và bảng nối với đề xuất AI. Giữ kín tới khi chốt nhãn người. Chat sau có thể chạy tổng hợp khi nhận đủ hai phiếu, rồi trả phiếu phân xử nếu có bất đồng. Các file này là artifact local.
- Minh chứng giảng viên yêu cầu gồm guideline có phiên bản, hai file nhãn riêng có mã bài/người gán/ngày/nhãn, script và bảng Cohen’s kappa từng nhãn có số mẫu, cùng file phân xử có nhãn A/B, nhãn cuối và lý do. Mốc tham khảo từ góp ý là 0,6 và 0,8. Với kết quả thấp hơn 0,6, xem lại guideline và giữ kết quả của các vòng. Chưa có phiếu thật đã điền hoặc kết quả kappa tại mốc bàn giao.
- **Bộ 300 làm kiểm tra đồng thuận và chất lượng nhãn nguồn.** Đối chiếu snapshot 017 cho thấy 219 bài khớp train, 3 khớp dev, 3 khớp test và 75 chưa khớp theo khóa nhóm/khóa nội dung. Chuẩn bị riêng tập test có nhãn người cho so sánh model. Kiểm tra cả bài gốc lẫn bản gần trùng trên tất cả dữ liệu dùng để train hoặc chỉnh ngưỡng của các model được so sánh.

## Snapshot dữ liệu và huấn luyện

- **11.665** là số bài/video trong snapshot dữ liệu cào đã xuất. Có thể dùng gói này làm minh chứng phần dữ liệu, kèm README giải thích từng nhóm file. [Gói minh chứng cục bộ](../.local/submission/se363-nhom25-minh-chung-du-lieu.zip)
- **016** hoàn thành, có **8.091/142/141** mẫu train/dev/test. Điểm dev micro-F1 67,38% là mốc tốt nhất trong các lượt 016–018 đã kiểm tra tại thời điểm này. Checkpoint 016 ghi `deployed=false`.
- **017** hoàn thành, có **8.176/142/141** mẫu train/dev/test, đạt **64,56% dev micro-F1** trên nhãn AI. Cả hai lượt 016/017 đều đã xác nhận cleanup Colab. Dataset và metrics của hai lượt có trong gói minh chứng local.
- **018** sau khi dừng gán nhãn theo yêu cầu đã tạo dataset **9.650/142/141** từ đề xuất đã lưu, tăng 1.474 mẫu train so với 017. Tại 23:44, controller ghi đã tải đủ bundle và đang train trên Tesla T4, chưa ghi điểm dev cuối. Khi cần trạng thái mới, đọc `round-01/training/run.json` và `campaign.json` trong thư mục 018.

Nguồn đối chiếu trên máy là `%LOCALAPPDATA%/kol-phobert/autolearn/`, bên dưới các thư mục `kol-continuous-20261224-016`, `kol-continuous-20261224-017` và `kol-continuous-20261225-018`. Đọc `round-01/dataset/manifest.json` để lấy quy mô/phân bố, `best-candidate.json` để xem checkpoint được chọn và `round-01/training/run.json` để xem trạng thái. [Ngữ cảnh vận hành](PROJECT_CONTEXT.md)
