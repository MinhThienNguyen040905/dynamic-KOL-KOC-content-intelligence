# Quyết định và rủi ro

Cập nhật phạm vi ngày **25/11/2026**, theo thông tin mới từ nhóm về giới hạn giảng viên. Giữ lịch sử quyết định nhưng phân biệt lựa chọn đã bị thay thế và mục tiêu chưa triển khai.

## Nhật ký quyết định

**D-21 — 11/12/2026:** người dùng yêu cầu AI tự thêm/kích hoạt nhánh, không duyệt
từng lần. Đã thêm registry runtime versioned, evidence thresholds, model review và
rollback ở service V2; kiểm chứng mock. Chưa được giảng viên xác nhận, chưa kiểm
chứng chất lượng nhánh thật hoặc nối backfill/profile. Xem [docs 18](18-automatic-taxonomy.md).

| ID | Lựa chọn | Trạng thái | Căn cứ / khi xem xét lại |
| --- | --- | --- | --- |
| D-01 | Dynamic KOL/KOC Content Intelligence | Giữ hướng ứng dụng | Đầu ra hiện tập trung vào profile chủ đề |
| D-02 | Pilot YouTube trước | Chưa chốt nguồn cuối | Nhóm muốn mở rộng đa nền tảng; nguồn thật phụ thuộc khả năng truy cập |
| D-03 | Hai phần AI: nội dung và tuple ABSA | Đã bị thay thế | Giới hạn mới của giảng viên: chỉ phân loại chủ đề theo cây |
| D-04 | Served AI qua worker và Kafka request/result | Đã có bộ khung local | Tái sử dụng cho classifier chủ đề phân cấp |
| D-05 | PostgreSQL và archive raw Parquet | Đã có bộ khung local | Giữ version/idempotency khi đổi output |
| D-06 | Dashboard theo thời gian | Prototype cần chỉnh | Chuyển sang cây chủ đề, phân bố và nội dung nguồn |
| D-07 | Bắt đầu từ text, bổ sung media khi cần | Được thay bằng D-15 cho thiết kế mục tiêu | Text-only vẫn là baseline ablation; sản phẩm mục tiêu đa phương thức |
| D-08 | Không thêm RAG/recommendation/multi-agent | Giữ giới hạn | Không mở rộng AI ngoài chủ đề |
| D-09 | Airflow 3.1.8 và metadata DB riêng | Đã chạy DAG replay | Giữ orchestration, cập nhật manifest/test khi đổi schema |
| D-10 | AI chỉ phân loại chủ đề phân cấp | Phạm vi hiện hành | Theo chỉ đạo riêng cho đề tài mà nhóm xác nhận |
| D-11 | Taxonomy chưa có | Chờ xây dựng và xác nhận | Cây minh họa không phải cây được giảng viên cung cấp |
| D-12 | Comment/engagement không bắt buộc cho AI | Giả định lập kế hoạch | Chưa có yêu cầu phân loại riêng bình luận; ưu tiên bài đăng/video |
| D-13 | Pilot YouTube trên ba kênh, tối đa 70 mục uploads/kênh | Đã thu 206 video và audit ngày 29/11/2026 | Xem `12-youtube-pilot.md` và `13-pilot-findings.md`; cây/chính sách và nhãn vẫn chờ xác nhận |
| D-14 | Mở rộng thiết kế taxonomy v0.2 theo yêu cầu nhóm ngày 29/11/2026 | Đề xuất 16 lĩnh vực, 279 node, tối đa 4 tầng; chưa duyệt/kích hoạt | Xem `14-topic-taxonomy-v0.2.md` và JSON; cây rộng không đồng nghĩa pilot đủ dữ liệu cho mọi nhánh |
| D-15 | Video YouTube/TikTok, post Facebook/Instagram nhiều ảnh/video | Phạm vi nhóm thống nhất 29/11/2026 | Một bài gốc là một đơn vị; source access/collector phải kiểm chứng riêng |
| D-16 | STT ngoài cho audio; hình ảnh video chỉ dùng thumbnail/ảnh bìa | Thiết kế hiện hành; chưa có provider chạy thật | Không dùng chuỗi frame/keyframe; ảnh bài viết vẫn được xử lý theo bài |
| D-17 | Text/image encoder + fusion + classifier cây, OCR bổ trợ | Kiến trúc ứng viên, chưa chốt backbone/loss/fusion | So sánh từng modality trên cùng test, có xử lý thiếu nguồn |
| D-18 | Hợp đồng V2 song song prototype V1 | Schema/preparation/validation và YouTube sidecar đã có | Chưa có V2 inference/streaming sink/profile; giữ V1 để tránh phá dữ liệu/checkpoint |
| D-19 | Served AI qua Ollama theo yêu cầu người dùng 10/12/2026 | Service/client HTTP V2 riêng; Llama 3.2 3B text chạy CPU local | Xem docs 16; chưa vision, fine-tune/đánh giá hoặc tích hợp sink/profile streaming V2; thay phương án tự xây encoder/fusion cho baseline hiện tại |
| D-20 | STT qua Groq Whisper theo lựa chọn người dùng 11/12/2026 | Có API/CLI video local ready, cache/provenance và ghép transcript V2; kiểm tra mock | Xem docs 17; chưa gọi Groq thật, chưa tách/chia audio hoặc STT worker Kafka; không tự chạy STT khi gọi classifier |

## Rủi ro

| Rủi ro | Tác động | Hành động |
| --- | --- | --- |
| Cây chưa rõ ranh giới, số tầng hoặc chính sách đa nhãn | Nhãn không nhất quán | Xây định nghĩa/ví dụ và xác nhận trước khi gán nhãn lớn |
| Nhánh quá nhỏ/thiếu dữ liệu | Không đủ để train/đánh giá | Đo support, cân nhắc gộp nhánh bằng train/dev trước khi khóa taxonomy |
| Chọn sai node cha | Sai cả nhánh chi tiết | Báo lỗi từng tầng và đường dẫn; so sánh baseline phẳng |
| Thiếu caption/transcript/media | Không xác định được chủ đề | Ghi trạng thái thiếu thông tin; đo coverage |
| Cross-post và nội dung cắt lại | Rò rỉ train/test | Group theo nội dung gốc, rà soát duplicate đa nền tảng |
| Taxonomy đổi giữa các lượt phân tích | Profile không so sánh được | Version cây, mapping hoặc phân loại lại |
| Đa nhãn bị đếm trùng tại tổ tiên | Phân bố chủ đề sai | Một content/node chỉ đóng góp một lần |
| Giữ nhầm chức năng sentiment từ prototype | Sai phạm vi nghiệm thu | Chuyển schema/UI/test và loại khỏi luồng mục tiêu |
| Quota, inference chậm, backlog | Dữ liệu chậm hoặc thiếu | Pilot nguồn và đo tải trước khi mở rộng |
| Không lấy được audio/ảnh từ nguồn | STT hoặc fusion thiếu input | Kiểm chứng quyền truy cập; không coi URL/API key là có bytes media |
| Thumbnail quảng bá, transcript/OCR sai hoặc footer lặp | Gán sai chủ đề | Giữ provenance, đo ablation/coverage và các ca mâu thuẫn |
| Bài nhiều media bị đếm như nhiều bài | Sai profile và rò rỉ split | Đơn vị content gốc, hợp node duy nhất, group mọi attachment cùng bài |
| Artifact muộn hoặc provider đổi | Kết quả/profile stale | Version input theo feature và extractor; sink canonical V2 cần kiểm thử trước triển khai |

## Chưa chốt

- Cây chính thức: nhóm tự đề xuất để duyệt hay giảng viên sẽ cung cấp.
- Một hay nhiều nhánh mỗi content; cho phép dừng node cha; cách xử lý ngoài cây.
- Phạm vi chủ đề, nguồn và đơn vị phân loại cuối cùng.
- Nhân sự, tài nguyên, số mẫu, model và cách training/fine-tune.
- Mục tiêu AI/latency/throughput sau pilot.

Thay đổi phạm vi phải được phản ánh trong proposal, nhãn, hợp đồng AI, profile và đánh giá. Tài liệu cập nhật không đồng nghĩa runtime cũ đã được chuyển đổi.
