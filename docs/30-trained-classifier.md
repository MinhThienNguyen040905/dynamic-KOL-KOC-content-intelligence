# Chọn model hiện tại hoặc model đã train

Cập nhật 19/12/2026 theo yêu cầu giữ kiến trúc hiện tại và bổ sung lựa chọn thử model train. Đã train baseline PhoBERT frozen + head cho 16 nhóm lớn; chưa có dịch vụ suy luận HTTP thật cho checkpoint đó.

## Predictor PhoBERT trên Windows — 27/12/2026

`kol.phobert_predictor` phục vụ checkpoint PhoBERT Colab 016 trên CPU. Predictor dùng VnCoreNLP đã ghim phiên bản, giữ cách chia token và gộp đặc trưng khi train, rồi chạy head cấp 1 và head nhãn con. Checkpoint chỉ nhận cây `draft-0.2` có checksum khớp. Nó phân loại từ văn bản nguồn, transcript và chữ OCR.

Máy dự án lưu đường dẫn môi trường Python, checkpoint, cache VnCoreNLP và digest của artifact trong `.local/phobert-predictor.json`. `scripts/start.ps1` gọi launcher local nếu file này tồn tại. Predictor bind `127.0.0.1:8003`. Docker Desktop gọi qua `TRAINED_CLASSIFIER_URL=http://host.docker.internal:8003/predict`. `/ready` của predictor báo digest đã nạp.

`V2_DEFAULT_CLASSIFIER=trained` chọn sẵn PhoBERT trên các form tạo lượt mới của dashboard khi endpoint đã cấu hình. Khi không đặt biến, dashboard dùng Ollama. Nguồn đã đăng ký lưu lựa chọn riêng qua API đổi mô hình. Giữ fallback Ollama để xử lý ảnh trực tiếp khi không có chữ hoặc khi predictor không dùng được. Các job đã xếp hàng và kết quả lịch sử vẫn gắn với policy của chúng.

## Hành vi

- Mặc định vẫn dùng `ollama`: Llama cho chữ, Qwen cho chữ + ảnh theo cơ chế hiện có.
- Lựa chọn `trained` gọi một endpoint phân loại **văn bản** tương thích hợp đồng bên dưới. Có thể nối PhoBERT đã fine-tune hoặc classifier văn bản khác. Không tải model, cài PyTorch hoặc huấn luyện khi khởi động stack.
- OCR và STT vẫn do các bước chuẩn bị hiện có thực hiện. Nhánh trained nhận chữ của bài và các trích xuất sẵn có, không nhận ảnh/video gốc, URL bài hoặc ID creator để suy luận. Metadata định danh đầu vào dùng để đối chiếu kết quả, không phải đặc trưng phân loại.
- Có thể cho phép chuyển về model hiện tại khi trained chưa cấu hình, quá thời gian, lỗi HTTP, đầu vào không phù hợp hoặc kết quả không hợp lệ. Tắt lựa chọn này thì công việc báo lỗi rõ, không âm thầm dùng model khác.
- `needs_review`, `insufficient_information`, `out_of_taxonomy` hợp lệ từ model trained được giữ nguyên, không coi là lỗi để chuyển model.
- Kết quả trained không được đưa vào cơ chế tự mở rộng cây hiện có. Không sinh trích dẫn giả để làm classifier giống model sinh văn bản.
- Nhánh bình luận tiếp tục tạm ngưng. Không thay đổi V1, topic, volume hoặc checkpoint.

## Thao tác trên giao diện

Trường **Mô hình phân tích** xuất hiện khi nhập Drive, giả lập streaming, đăng ký nguồn theo dõi và phân loại lại. Giá trị ban đầu lấy từ cấu hình dashboard. Khi chưa cấu hình endpoint trained, lựa chọn trained hiện **chưa cấu hình** và bị vô hiệu hóa.

Với nguồn theo dõi đã có: Vận hành → nguồn → **Đổi mô hình** → chọn model và chính sách dự phòng → **Lưu cho các lượt thu tiếp theo**. Việc này không thay đổi các job đã xếp hàng. Các job đó tiếp tục dùng policy đã lưu; collector chụp policy nguồn khi claim lượt thu mới. Các form nhập/giả lập/phân loại lại giữ lựa chọn cho chính lượt được tạo, không có công tắc toàn cục làm thay đổi các job khác.

Trong chi tiết bài, kết quả ghi model thực sự đã dùng và thông báo nếu đã chuyển về model hiện tại. Model trained dùng namespace phiên bản riêng `trained/<hash>`; profile vẫn chia theo model/taxonomy và chỉ đếm kết quả hiện hành. Phân loại lại thay đóng góp cũ khi job mới hoàn tất, không cộng cả hai kết quả.

Tự phân loại lại khi release Ollama thay đổi chỉ áp dụng cho job chọn `ollama`. Job chọn `trained`, kể cả đã fallback, cần yêu cầu **Phân loại lại** để thử checkpoint/cây mới. Không để vòng reconciliation của Ollama ghi đè lựa chọn trained hoặc liên tục tạo lại những job đó.

## Cấu hình khi đã có model train

1. Chuẩn bị checkpoint và dịch vụ phân loại dùng checkpoint đó. Dịch vụ phải kiểm tra cây chủ đề trùng phiên bản và checksum đã train, không tự nhận hỗ trợ nhánh mới chỉ vì đầu vào yêu cầu cây mới.
2. Đặt `TRAINED_CLASSIFIER_URL` trong `.env` local thành **địa chỉ POST đầy đủ**, ví dụ `http://host.docker.internal:8003/predict` khi chạy predictor trên host Windows và AI trong Docker. Không dùng URL chứa user/password, query hoặc fragment. Endpoint chỉ lấy từ cấu hình server, không do trình duyệt tùy ý truyền vào.
3. Tùy chọn `TRAINED_CLASSIFIER_TIMEOUT_SECONDS=120`, `TRAINED_CLASSIFIER_MAX_TEXT_BYTES=131072`. Giới hạn byte là giới hạn bàn giao, không phải độ dài token mà PhoBERT hỗ trợ. Predictor phải quản lý giới hạn tokenizer và chia đoạn đúng cách, không cắt âm thầm.
4. Build và cập nhật image ứng dụng theo quy trình vận hành của repo; cấu hình endpoint cần được nạp lại trong `ai-v2`. Khi service đang chạy với code mới, mở lại trang để đọc trạng thái cấu hình. Không bật trained làm mặc định cho dữ liệu thật chỉ để thử kết nối.

`GET /v2/classifiers` trên AI và `GET /v2/pipeline/classifiers` trên application API chỉ báo **đã khai báo kết nối**, không gọi predictor và không khẳng định checkpoint đã nạp hay chất lượng tốt. `/ready` hiện có vẫn kiểm tra Ollama; lựa chọn trained không thay đổi healthcheck mặc định của stack.

## Policy V2

Hai trường bổ sung, lưu trong JSON policy của job/watch/import/simulation hiện có, không cần migration:

```json
{
  "classifier_backend": "trained",
  "trained_fallback": true,
  "ocr": true,
  "stt": false
}
```

Giá trị backend hợp lệ: `ollama`, `trained`. Các payload cũ không có hai trường vẫn được hiểu là Ollama. Fingerprint job cũ với policy mặc định được giữ nguyên. Đổi backend hoặc chính sách dự phòng tạo identity job khác; không biến retry cùng lựa chọn thành bài mới.

AI endpoint: `POST /v2/analyze-content?classifier_backend=trained&trained_fallback=true`, vẫn nhận `PreparationRequest` như trước. `/v2/analyze` mức thấp giữ hành vi Ollama hiện có; lựa chọn mới đi qua endpoint cấp bài `/v2/analyze-content`.

## Hợp đồng POST tới predictor đã train

Payload do adapter tạo, ví dụ minh họa; các fingerprint phải được tính từ dữ liệu thật:

```json
{
  "schema_version": "1",
  "content_key": "<fingerprint bài>",
  "input_version": "<fingerprint đầu vào>",
  "taxonomy_id": "kol-content-topics",
  "taxonomy_version": "draft-0.2",
  "taxonomy_checksum": "<digest của toàn bộ document cây>",
  "text_blocks": [
    {"field": "text", "text": "Nội dung bài đăng", "media_id": null},
    {"field": "ocr", "text": "Chữ trích xuất từ ảnh", "media_id": "photo-1"}
  ]
}
```

Response:

```json
{
  "content_key": "<giống request>",
  "input_version": "<giống request>",
  "taxonomy_id": "kol-content-topics",
  "taxonomy_version": "draft-0.2",
  "taxonomy_checksum": "<giống request và khớp cây của checkpoint>",
  "model": "phobert-topic-classifier",
  "model_version": "<phiên bản checkpoint và quy trình suy luận>",
  "model_digest": "<SHA-256 artifact bất biến, 64 ký tự hex>",
  "status": "classified",
  "terminal_nodes": ["beauty.skincare"],
  "used_modalities": ["text", "ocr"]
}
```

- Predictor trả ID nhãn cuối đã học, không tự tạo nhãn theo tên tự do. Adapter dựng và kiểm tra đường dẫn theo cây đã ghim cho request.
- `classified` cần nhãn và nguồn đã dùng; các trạng thái còn lại không có nhãn. Không nhận nguồn `image` trong nhánh text. Nguồn khai báo phải hiện diện trong đầu vào.
- `model_version` phải đổi khi tokenizer, tiền xử lý, tách từ, chia đoạn, ngưỡng hoặc cách gộp thay đổi; `model_digest` gắn với checkpoint thực sự được dùng.
- Cây đầu vào khác cây checkpoint: predictor trả lỗi không tương thích, không chỉ echo checksum để qua kiểm tra. Adapter cũng chặn response không khớp identity/cây. Nếu cho phép, hệ thống quay về model hiện tại có thể dùng cây mới.
- Dịch vụ không được suy luận nhãn từ ID, creator hoặc kiến thức lấy ngoài đầu vào. Không có yêu cầu sinh lời giải thích bằng model; dự đoán classifier được ghi đúng bản chất.
- Timeout/HTTP lỗi không retry vòng vô hạn. Fallback chỉ thử luồng Ollama hiện có một lần; lỗi của luồng đó vẫn được báo.

## Vị trí code và kiểm chứng

Thiết lập training CPU/PhoBERT và train tiếp nằm ở [docs 32](32-phobert-training.md).
Ngày 19/12 đã train checkpoint thật với model local do người dùng tải, kiểm checksum
và nạp lại thành công. Test micro-F1 khoảng 0.450 theo nhãn AI; chưa predictor thật
và chưa đổi backend mặc định.

- Adapter và hợp đồng: `kol/trained_classifier.py`.
- Định tuyến AI: `kol/ollama_service.py`.
- Policy, bàn giao, giữ lựa chọn: `kol/v2_events.py`, `kol/media_pipeline.py`, `kol/automation.py`.
- Giao diện: `kol/static/v2.html`.
- Test mock: `tests/test_trained_classifier.py`, `scripts/check_dashboard.cjs`.

Các test mock kiểm tra định tuyến, fallback, lỗi, nhận dạng bài/cây và dữ liệu đầu vào. Chúng không chứng minh đã train PhoBERT, predictor hoạt động thật hay độ chính xác của nhãn.
