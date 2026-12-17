# Hướng dẫn làm việc cho AI agent

Áp dụng cho repository này. Đọc [ngữ cảnh và tiến độ](docs/PROJECT_CONTEXT.md) trước khi thực hiện công việc. Hướng dẫn của người dùng trong phiên làm việc được ưu tiên; không coi tài liệu cũ là bằng chứng code hiện đã hoàn thành.

## Bắt đầu một phiên mới

1. Đọc `docs/PROJECT_CONTEXT.md`, sau đó `README.md` và các tài liệu được dẫn cho công việc cụ thể.
2. Kiểm tra `git status --short`, code và dữ liệu liên quan. Giữ nguyên thay đổi có sẵn của người dùng.
3. Phân biệt thiết kế mục tiêu, code đã có, kết quả đã kiểm chứng và vấn đề còn mở. Không suy hoàn thành từ tên file, schema hoặc test hợp đồng.
4. Nếu làm phần crawler/gán nhãn, đọc tài liệu trong tool bên ngoài trước; đường dẫn và trạng thái nằm trong context. Tool có thể không tồn tại trên máy khác: báo rõ, không giả định đã có dữ liệu/credential.

## Phạm vi phải giữ

- Ngày 17/12/2026 người dùng yêu cầu tạm ngưng nhánh bình luận và tập trung vào
  phân tích bài/video. Giữ code/dữ liệu để nâng cấp sau; không tự bật lại.
  Local COMMENTS_ENABLED=0, service bình luận ở Compose profile comments, hai DAG pause.

- Đồ án SE363: phân loại nội dung KOL/KOC theo cây chủ đề và cập nhật profile chủ đề theo thời gian qua pipeline streaming/near-real-time.
- AI lõi chỉ phân loại chủ đề bài/video. Ngày 17/12/2026 người dùng mở rộng nhánh comment lên tối đa 100 bình luận
  cấp đầu/bài/lượt; ưu tiên Claude (10 request/ngày), Groq (quota riêng), rồi Ollama
  khi hàng đợi bài rảnh. Xem `docs/29-comment-intelligence.md`. Đây là phạm vi người dùng
  bổ sung, chưa được giảng viên duyệt. Kết quả comment tách khỏi profile nội dung. Không tự khôi phục toàn bộ ABSA/sentiment/brand extraction prototype V1.
- Một bài/video gốc là một đơn vị; nhiều ảnh/video đính kèm không được tính thành nhiều bài.
- Video dùng text nguồn, transcript từ STT ngoài và một thumbnail/ảnh bìa. Không tự mở rộng sang keyframe/chuỗi frame.
- Taxonomy `draft-0.2` chưa được duyệt. Đa nhãn và dừng tại node cha là đề xuất; không tự tuyên bố đã được giảng viên xác nhận.
- Không thêm RAG, recommendation, chatbot hoặc tác vụ AI ngoài phạm vi nếu người dùng chưa yêu cầu thay đổi.

## Ranh giới code và dữ liệu

- Người dùng đã yêu cầu AI tự thêm/kích hoạt nhánh ngày 11/12/2026. Service V2 có
  registry taxonomy runtime riêng, guard evidence và model review; xem
  `docs/18-automatic-taxonomy.md`. Đây chưa phải phạm vi được giảng viên duyệt.
  Không sửa hai mirror draft khi có release runtime; không coi auto activation là
  human approval. Giữ snapshot/version cũ để validate và rollback.

- V1 `rules-v1` vẫn giữ riêng. Từ 11/12/2026 đã thêm pipeline V2: nhập Drive,
  audio/STT/OCR, Ollama text/vision, Kafka/Spark, PostgreSQL canonical, profile/dashboard,
  reprocess và Airflow. Đọc `docs/19-v2-pipeline.md` và context để phân biệt code đã có,
  cấu hình cần thiết và kết quả đã chạy; không suy chất lượng AI từ chức năng/test.
- Tool bên ngoài có collector và API annotation riêng. Thành công bên tool không đồng nghĩa các chức năng đó đã được tích hợp vào repo này.
- `kol.replay` chỉ nhận V1. Không đưa normalized/export V2 vào topic/checkpoint/sink V1.
- `content.jsonl` của pilot V1 và `content.jsonl` của tool V2 có schema khác nhau. Kiểm tra nội dung, không nhận diện bằng filename.
- Giữ raw, source timestamps, checksum, revision và provenance. Không bịa metadata/transcript để qua validator; không biến pending URL thành media ready.
- Nhãn API là proposal chờ duyệt, không tự thành ground truth hoặc dataset training hoàn chỉnh.
- Profile mục tiêu đếm mỗi content/node tối đa một lần, không cộng cả kết quả cũ/mới và không trộn version taxonomy/model tùy tiện.

## Cấu trúc và runtime hiện hành

- Runtime mặc định chạy hoàn toàn bằng `docker-compose.yaml`: V2 + Airflow 3 CeleryExecutor, Redis, worker và triggerer. V1 ở profile `legacy`.
- Source: `projects/kol_content_intelligence/src/kol/`; DAG: `dags/`; Dockerfile: `base/`; launcher host tùy chọn: `scripts/local/`. Import Python vẫn là `kol`.
- Giữ project Compose `kol-intelligence`, tên volume và đường dẫn checkpoint cũ. Không chạy host và container đồng thời trên cùng port/model/state.

## Quy tắc triển khai

- Đọc module/test liên quan trước khi sửa. Thực hiện thay đổi cần cho yêu cầu, không tự chuyển toàn bộ V1 sang V2 như một tác vụ phụ.
- Migration đã áp dụng trong `projects/kol_content_intelligence/src/kol/sql/` phải giữ nguyên; thay đổi schema bằng file migration đánh số mới. Không xóa volume/checkpoint để sửa lỗi mặc định; thiết kế version/replay khi chuyển schema.
- Taxonomy có hai bản mirror: `data/taxonomies/` và `projects/kol_content_intelligence/src/kol/taxonomies/`. Khi thay đổi phải đồng bộ, xác định version/chính sách và ảnh hưởng dataset; không tự đổi trạng thái draft thành approved.
- Không đọc/in credential ngoài nhu cầu công việc. Không ghi key vào code, báo cáo, chat hoặc dataset. Chỉ dùng file local/biến môi trường được cấu hình cho tác vụ; không tự sửa cấu hình hệ thống/Claude Code/VS Code/OpenClaw để chạy tool.
- Cào thật hoặc gọi API có thể tiêu quota/phí. Chỉ chạy trong phạm vi người dùng đã ủy quyền, đặt giới hạn phù hợp; ưu tiên test local/dry-run khi chỉ kiểm tra code. Không yêu cầu lại quyền đã được cấp trong phiên.
- Báo cáo bằng tiếng Việt, nêu rõ thay đổi, kiểm chứng và giới hạn. Không khẳng định chất lượng model từ việc output qua validator.

## Kiểm tra và cập nhật bàn giao

- Lệnh kiểm tra main repo và tool nằm trong `docs/PROJECT_CONTEXT.md`. Chạy kiểm tra phù hợp thay đổi; test PostgreSQL/smoke cần dịch vụ thật và có tác động riêng.
- Không cần chạy lại toàn bộ stack hoặc thêm test cho thay đổi chỉ sửa tài liệu. Kiểm tra link/đường dẫn, nội dung và diff.
- Khi thay đổi trạng thái triển khai, cập nhật `docs/PROJECT_CONTEXT.md` với ngày, bằng chứng kiểm chứng và việc còn lại; sửa tài liệu thiết kế/vận hành liên quan nếu hành vi đổi.
- Không ghi mọi cuộc hội thoại vào context. Giữ quyết định hiện hành, vị trí code/artifact, giới hạn và bước tiếp theo để agent khác tiếp tục được.
