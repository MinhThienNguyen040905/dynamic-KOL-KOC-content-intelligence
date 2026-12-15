# Phân loại chủ đề có bằng chứng nguồn

Từ 15/12/2026, prompt `ollama-topics-content-v4`, decision policy
`hierarchical-source-evidence-v2` thay cách chọn trực tiếp từ toàn bộ cây bằng
hai bước trong `kol.ollama_service`:

1. **Route:** chỉ gửi các nhóm cấp 1 để chọn chủ đề rộng.
2. **Refine:** chỉ gửi các nhóm đã chọn và hậu duệ của chúng. Node cha vẫn là
   câu trả lời hợp lệ nếu nội dung không đủ chi tiết để đi sâu.

Tối đa hai lần gọi model cho một input/chunk, cùng model/digest/taxonomy đã pin và
cùng semaphore toàn service; không retry ngầm. Structured JSON dùng node ID thật,
giới hạn enum theo cây/subtree đang cung cấp. Không dùng tên creator, platform,
URL hoặc thương hiệu để suy chủ đề. Video vẫn chỉ dùng text, transcript STT ngoài
nếu đã có, một thumbnail; không đọc chuỗi frame hoặc tạo keyframe.

## Kiểm tra bằng chứng

Mỗi node đề xuất cần `evidence` gồm `node`, `source_id`, `quote`:

- Text/caption/transcript/OCR: source_id trỏ đúng block đã gửi; quote phải có thật
  sau chuẩn hóa Unicode NFC và khoảng trắng. Không chấp nhận bản dịch hoặc câu bịa.
- Image: source_id trỏ đúng ảnh đã cung cấp; quote là mô tả hình ảnh do model đề
  xuất, **không phải trích đoạn ảnh đã được kiểm chứng ngữ nghĩa độc lập**.
- Modality khai báo phải có trong input. Node phải thuộc subtree đã gửi, có đường
  dẫn hợp lệ. Root kỹ thuật, node lạ, sai trạng thái/modalities/model/digest hoặc
  response thiếu hoặc sai cấu trúc vẫn là lỗi kỹ thuật, không biến thành nhãn giả.
- Nếu Ollama trả tín hiệu rõ `done=true, done_reason=length` từ đúng model, đó là
  model đã chạm ngân sách output. Không parse/tận dụng JSON dở dang: guard trả
  needs_review/paths rỗng, lưu raw fragment/metrics và `decision_origin=output_budget_guard`.
  Đây là abstention do tài nguyên, không tuyên bố model đã tự kết luận review.
  Timeout/kết nối/model sai/done=false và reason khác vẫn là lỗi kỹ thuật.
- Ancestor dư thừa/nhãn trùng được chuẩn hóa như trước. Sau chuẩn hóa, thiếu bằng
  chứng, sai nguồn/quote hoặc dùng cùng nguồn+cùng quote cho nhiều terminal độc lập
  chuyển cả kết quả sang `needs_review`, paths rỗng. Không cắt ngẫu nhiên lấy top N.
- Route quá 3 nhóm lớn cũng sang review; đây là guardrail thận trọng của sản phẩm,
  chưa phải ngưỡng đã hiệu chỉnh từ dataset hoặc được giảng viên duyệt. Nội dung
  tổng hợp nhiều lĩnh vực hợp lệ cũng có thể cần được duyệt thủ công.

`processing_details` lưu raw terminal nodes, các stage, citations, source_manifest,
guard_issues và token/duration metrics mà Ollama thực sự trả. Source manifest không
chứa URI local; quote không đổi raw, source revision, input_version hay provenance.
Kết quả gộp chunk giữ processing_details từng chunk. Needs_review hoàn tất job nhưng
không cộng nhãn vào profile; lịch sử model/prompt cũ vẫn được giữ riêng.

## Giới hạn chất lượng

Quote có thật **không chứng minh nó hỗ trợ đúng chủ đề**. Mô tả ảnh, routing và mức
độ liên quan vẫn phụ thuộc model; guard không phải semantic entailment oracle hoặc
confidence đã hiệu chỉnh. Hai chủ đề với các quote khác nhau nhưng không liên quan
vẫn có thể được đề xuất sai. Prompt yêu cầu bỏ chi tiết phụ như mặt người, quần áo,
bối cảnh và đồ vật dùng để quay nếu không phải trọng tâm. Cần đánh giá trên tập có
nhãn người duyệt, đo false positives/coverage/review rate trước khi kết luận tốt.

Không thay model pretrained, không train/fine-tune, không sửa/duyệt taxonomy draft,
không gọi API annotation ngoài. STT thiếu vẫn thiếu; không bịa transcript. Chi phí
CPU có thêm bước routing, đổi lại prompt refinement nhỏ hơn; chưa có benchmark
latency/throughput toàn bộ hệ thống để tuyên bố cải thiện tốc độ.

## Thử thật và triển khai

Pilot dùng hai request đã lưu, OCR có sẵn và thumbnail local, không cào/STT/OCR
mới và không ghi kết quả vào DB live:

- Siri `7719273080622763272`: từ 12 paths cũ thành một path
  `technology → technology.ai → technology.ai.assistants`; quote refinement khớp
  OCR “iOS 27.3 chính thức / Siri AI hỗ trợ tiếng Việt”. Model thực tế qwen3-vl:2b-instruct.
- Màn hình `7716684396480236818`: model route chọn quá nhiều nhóm và tái sử dụng
  bằng chứng; guard trả needs_review/paths rỗng, không tiếp tục gán nhánh sâu.

Đây là hai ca quan sát, không phải ground truth/F1 hoặc bảo đảm mọi bài được phân
loại đúng. Artifact `data/experiments/grounded-classifier-pilot-20261215-931e6d66aea24ea99488f64542a45345.json`;
helper `.local/grounded_classifier_pilot.py` chạy tối đa hai bài đã định, có gọi
model local nên không chạy lại nếu chỉ cần xem artifact.

Build image app, recreate AI/API; worker nhận release mới theo readiness và
reconcile. Reprocess tạo job mới, giữ job/result cũ bất biến. Canonical/profile
chỉ dùng phiên bản hiện hành, không cộng hai lần. Không migration hoặc reset volume.
Dashboard mở kết quả hiện hành, thu gọn các lượt cũ và cho mở citations đã dùng.

Rollout cuối policy V2 đã xử lý lại 7 bài qua pipeline: **3 classified,
4 needs_review**, không lỗi/chờ ở desired jobs hiện hành; profile vẫn 7 bài gốc.
Một job lỗi budget ở rollout V1 và các nhãn cũ được giữ trong lịch sử. Artifact
final `data/experiments/grounded-classifier-release2-20261215.json` phân biệt rõ
với artifact pilot V1 và monitor lịch sử.

```powershell
python -m pytest -q tests/test_ollama_service.py tests/test_v2_pipeline.py tests/test_taxonomy_evolution.py
python scripts/check_streaming.py tests/test_creator_profiles.py tests/test_v2_database.py tests/test_streaming.py
node scripts/check_dashboard.cjs
```

Tests dùng model mock chỉ xác nhận quy tắc kỹ thuật: quote/nguồn, đa nhãn độc lập,
node cha, subtree, model stability, policy/hash, failure budgets và profile/history.
Không lấy test hợp đồng làm bằng chứng chất lượng model. Khi đổi prompt/schema/
guard phải đổi version/fingerprint, giữ release cũ để so sánh và rollback.
