# Lộ trình triển khai

**Trạng thái chức năng 11/12/2026:** theo yêu cầu người dùng, đã lập trình các phần
Drive import/media, audio segmentation/STT/OCR, Ollama vision/chunking, Kafka/Spark V2,
PostgreSQL/profile/dashboard/reprocess và DAG V2. Xem [docs 19](19-v2-pipeline.md).
Backlog lịch sử bên dưới không tự phản ánh tiến độ mới. Dataset nhãn chuẩn, quality
evaluation, phê duyệt taxonomy và báo cáo nghiệm thu vẫn là công việc riêng.

Các tuần là mốc tương đối theo học kỳ, chưa gán ngày hoặc người phụ trách. Điều chỉnh sau khi biết lịch môn, nhân sự và tài nguyên.

**Ưu tiên hiện tại:** chốt cây/codebook và kiểm chứng nguồn media trước gán nhãn quy mô lớn. Theo cập nhật nhóm 29/11/2026, đích đến là đầu vào đa phương thức trên bốn nền tảng; V2 đã có schema/preparation/validation, chưa có model/provider hay streaming sink. Model/profile/dashboard phải chuyển khỏi prototype cũ; ABSA và sentiment đã ra khỏi phạm vi.

| Giai đoạn | Công việc chính | Sản phẩm và điều kiện chuyển bước |
| --- | --- | --- |
| Tuần 1–2 | Khảo sát khoảng 200 nội dung, đề xuất cây và chính sách nhãn, kiểm tra nguồn | Taxonomy được xác nhận, data audit, hướng dẫn nhãn v1 |
| Tuần 3–5 | Kiểm chứng audio/thumbnail/ảnh, STT/OCR adapter, gán nhãn và chia tập theo bài gốc | Manifest media/extraction, train/dev/test tách biệt, text/transcript baseline |
| Tuần 6–9 | Text/image encoder, fusion/classifier cây, V2 sink/profile/dashboard | End-to-end đa phương thức có nguồn, version, modality states và idempotency |
| Tuần 10–12 | Ablation từng modality, đo tải, artifact muộn và phục hồi | Kết quả tái lập, coverage theo nguồn, chi phí từng bước và giới hạn đã đo |
| Tuần 13–15 | Hoàn thiện demo, báo cáo, hướng dẫn chạy và slide | Demo live/replay rõ ràng, đối chiếu yêu cầu và bằng chứng nghiệm thu |

## Backlog đầu tiên

- [ ] Ghi số thành viên, tài nguyên CPU/RAM/GPU và ngân sách API.
- [ ] Xác nhận phạm vi cây, số tầng, đơn nhãn/đa nhãn và nhãn ở node cha.
- [ ] Chọn nguồn và tài khoản pilot có nội dung bao phủ các nhánh cần khảo sát.
- [ ] Thiết lập thông tin truy cập qua biến môi trường và kiểm tra API.
- [ ] Thu nội dung và metadata cần phân loại; ghi quota/lỗi/dữ liệu thiếu.
- [ ] Soạn taxonomy và hướng dẫn nhãn bằng ví dụ thực tế, trình giảng viên xác nhận.
- [ ] Gán thử khoảng 200 bài đăng/video, rà soát bất đồng và số mẫu mỗi node.
- [ ] Chuyển AI contract, sample, profile, dashboard và test sang kết quả chủ đề theo cây.
- [ ] Chốt schema event và quy tắc version/idempotency.
- [ ] Dựng luồng collector/replay → Kafka → Spark → storage.
- [ ] Khóa các mục tiêu pilot và tiêu chí nghiệm thu định lượng.

## Thứ tự tích hợp

Hợp đồng và ví dụ đa phương thức đã có trong `projects/kol_content_intelligence/src/kol/multimodal.py`, `contracts_api.py` và [tài liệu V2](15-multimodal-system.md). Các phần còn lại cần triển khai theo thứ tự: nguồn media thật → STT/OCR provider → model text/ảnh → V2 streaming envelope/sink → profile/dashboard và sensor mới. Fixture bốn nền tảng không thay collector thật.

1. Collector/replay → Kafka → Spark → dữ liệu chuẩn hóa.
2. AI request → worker/service → output được kiểm tra schema.
3. AI result → profile có idempotency → API.
4. Dashboard → dẫn chứng → số liệu freshness và xử lý chưa hoàn tất.
5. Kiểm thử lỗi, đo tải và so sánh AI.

## Bộ sản phẩm bàn giao

- Proposal: bối cảnh, nguồn dữ liệu, AI workload và lý do dùng Big Data.
- Data plan và dataset manifest; hướng dẫn nhãn, thống kê và cách chia tập.
- Sơ đồ kiến trúc, hợp đồng sự kiện và mô tả triển khai AI.
- Source code, cấu hình mẫu không chứa secret, hướng dẫn chạy và demo.
- Báo cáo AI và hệ thống, baseline/ablation, phân tích lỗi và giới hạn scale-up.
- Slide và kịch bản demo end-to-end.

## Điều kiện mở rộng

Transcript, thumbnail và ảnh đính kèm đã thuộc thiết kế mục tiêu; triển khai theo khả năng truy cập và dữ liệu gán nhãn. **Keyframe/chuỗi frame không thuộc phạm vi hiện tại.** Chỉ mở rộng nền tảng/media khi có adapter kiểm chứng, dataset provenance và phép đo; nếu đổi phạm vi thì cập nhật proposal/đánh giá trước.
