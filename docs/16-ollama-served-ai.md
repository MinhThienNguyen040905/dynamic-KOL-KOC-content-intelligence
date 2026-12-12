# Served AI V2 với Ollama chạy local

**Cập nhật 11/12/2026:** đã thêm vision bằng `OLLAMA_VISION_MODEL`, OCR tại `/v2/ocr`,
chunk/fusion tại `/v2/analyze-content` và sink/profile V2 ở application service.
Script AI mặc định dùng `qwen3-vl:2b-instruct` cho ảnh, `llama3.2:3b` cho text. Prompt mới
`ollama-topics-content-v2` dùng mã node ngắn có enum, service dựng ID/path thật bằng
snapshot đã pin. Xem [vận hành mới](19-v2-pipeline.md); text-only bên dưới mô tả baseline trước đó.

**Bổ sung 11/12/2026:** script khởi động bật [taxonomy tự mở rộng](18-automatic-taxonomy.md).
`/v2/analyze` có thể thêm tối đa hai lượt model để đề xuất/review nhánh, lưu snapshot
experimental riêng và dùng ở request kế tiếp. Dùng `-DisableAutoExpansion` để tắt;
client CLI mặc định timeout 1.000 giây. Cây gốc không được tự đổi thành approved.

**Cập nhật 11/12/2026:** service có thêm `/v2/transcribe` qua Groq Whisper, xem
[STT](17-speech-to-text.md). STT chạy riêng trước classifier; `/v2/analyze` không tự
gọi STT. Code adapter đã kiểm tra bằng mock, chưa gọi Groq thật.

Quyết định ngày **10/12/2026**: hệ thống gọi AI service qua HTTP; service gọi Ollama.
Máy hiện tại có khoảng 16 GB RAM và Intel Iris Xe, nên cấu hình thử dùng CPU với
**`llama3.2:3b`**, model text. Đây là baseline thử nghiệm, chưa có kết quả đánh giá
tiếng Việt hoặc F1. Không thay đổi trạng thái draft của taxonomy.

```text
HTTP client → AI service :8002 /v2/analyze → Ollama :11434 /api/chat
            ← analysis V2 đã kiểm tra input version và đường dẫn taxonomy
```

## Phần đã triển khai

- `kol.ollama_service`: service độc lập, nhận `PreparationRequest` V2, chuẩn bị text
  nguồn/transcript/OCR, gửi taxonomy và JSON Schema đến Ollama.
- Model chọn node kết thúc; service dựng đường dẫn bằng cây thực, kiểm tra quan hệ
  cha–con, trạng thái, trùng/tổ tiên dư thừa và modalities. Không gửi creator ID,
  platform ID, URL bài hoặc storage URI làm feature. Nội dung nguồn vẫn có thể chứa tên
  creator/footer; chưa có chính sách làm sạch chúng.
- Trả `analysis` cùng model/digest, prompt version, input policy, modalities ảnh bị bỏ
  qua, `taxonomy_status=draft`, `persisted=false`. `used_modalities` do model khai báo,
  không phải bằng chứng model thực sự sử dụng hiệu quả các nguồn.
- `/v2/analyze` chỉ dùng text; **không tải/đọc/gửi ảnh**, không tự gọi STT/OCR. Ảnh ready được báo trong
  `omitted_modalities`; image-only/không có text trả `insufficient_information` mà không
  gọi model. Model version của trường hợp này là policy `no-text-v1`, không giả digest.
- Mỗi lần phục vụ tối đa một inference; request đồng thời khác nhận HTTP 429. Không
  tự retry. Timeout mặc định 300 giây. Model thiếu/offline trả 503, timeout 504,
  output sai/không hoàn tất trả 502; không đổi lỗi kỹ thuật thành nhãn.
- Text tối đa 8.192 byte UTF-8. Context 8.192 token và output tối đa 512 token.
  Yêu cầu Ollama **0.40.21 trở lên** (bản đã cài/kiểm tra); request đặt `truncate=false`,
  `shift=false` để Ollama từ chối vượt context thay vì cắt nội dung. Vượt giới hạn byte
  hoặc Ollama báo vượt context trả 413. Chưa triển khai chunk/pooling.
- `model_version` chứa model digest và hash prompt/schema/tham số/policy. Kiểm tra
  digest trước/sau inference để phát hiện tag model bị đổi giữa request.

Service không ghi analysis vào PostgreSQL, không publish Kafka; registry taxonomy
tự mở rộng dùng SQLite local riêng khi được bật. Worker V1 vẫn gọi `/analyze` trên service
`rules-v1` cổng 8001. **Không đổi `AI_SERVICE_URL` của worker V1 sang service V2**:
cần envelope/worker/sink/profile V2 trước khi nối streaming. Main API và AI V1 vẫn
báo đúng capabilities riêng; capabilities của service mới ở cổng 8002.

## Cài Ollama và tải model

Có thể dùng Ollama cài sẵn hoặc bản standalone Windows chính thức. Trên máy hiện tại,
binary CPU được đặt tại `.local/ollama/`, model tại `.local/ollama-models/`; các thư mục
này bị loại khỏi Git và Docker build context. Không sửa PATH hoặc biến môi trường hệ
thống. Thông tin nguồn binary và checksum từng file nằm trong
`.local/downloads/cpu-install-manifest.json` nếu dùng bản portable đã chuẩn bị. Bản
portable hiện tại là Ollama 0.40.21; chữ ký Authenticode của `ollama.exe` hợp lệ, signer
Ollama Inc. Thành phần CPU lấy từ archive release chính thức bằng range, qua ZIP CRC
và ghi SHA-256 từng file; không tuyên bố đã kiểm tra digest toàn archive 1,7 GB.

Trên máy mới, lấy `ollama-windows-amd64.zip` từ [release chính thức](https://github.com/ollama/ollama/releases),
kiểm tra SHA-256 với release rồi giải nén vào `.local/ollama/`; hoặc cài theo
[hướng dẫn Windows](https://docs.ollama.com/windows). Không commit binary/model.

Mở PowerShell tại repository, khởi động Ollama:

```powershell
.\scripts\local\start-ollama.ps1
```

Trong PowerShell khác, tải model **một lần** (khoảng 2 GB):

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11434'
.\.local\ollama\ollama.exe pull llama3.2:3b
```

`start-ollama.ps1` cấu hình storage local, tắt tính năng cloud cho process này và giới
hạn một model/một request chạy đồng thời. Nếu đã có Ollama chạy ở 11434, dùng instance
đó hoặc chọn `-Port` khác; không khởi động hai instance trên cùng cổng. Model đã tải
ở storage khác không tự xuất hiện trong `.local/ollama-models/`.

## Khởi động AI service và gọi API

Project cần `.venv` và `pip install -e '.[dev]'` theo tài liệu phát triển. Không cần Docker,
Kafka hoặc PostgreSQL cho service này.

```powershell
.\scripts\local\start-ai-service.ps1
```

- API docs: <http://127.0.0.1:8002/docs>.
- `GET /health`: process service còn hoạt động; không khẳng định model đã sẵn sàng.
- `GET /ready`: kiểm tra kết nối Ollama và model đã được tải; chưa warm-up/đánh giá chất lượng.
- `GET /v2/capabilities`, `/v2/taxonomy`, `POST /v2/prepare`, `/v2/validate-analysis`.
- `POST /v2/analyze`: body là `PreparationRequest`, **không phải event V1**.

Thử một request bằng client của hệ thống (output phải là file mới):

```powershell
.\.venv\Scripts\python.exe -m kol.inference_client `
  --file data/samples/ollama-text-v2.jsonl `
  --output data/experiments/ollama-demo-01.jsonl `
  --service-url http://127.0.0.1:8002 `
  --limit 1
```

Fixture có `data_origin=synthetic`. Client kiểm tra response khớp content/input version,
ghi `label_origin=model_inference`, `review_status=pending`; không tạo ground truth.
Mặc định chỉ gửi 1 request và không retry. Có thể dùng export V2 thật của tool khi
đã xác định dữ liệu phù hợp. Không gửi nội dung V1 hoặc fixture ảnh để chứng minh vision.

Khi tích hợp bằng HTTP client khác:

```python
import httpx

from kol.inference_client import analyze
from kol.multimodal import PreparationRequest

request = PreparationRequest.model_validate(v2_request_dict)
with httpx.Client(base_url="http://127.0.0.1:8002/", timeout=360) as client:
    result = analyze(client, request)
    paths = result.analysis.topic_paths
```

## Cấu hình và chuyển máy

Script nhận `-OllamaUrl`, `-Model`, `-Port`, `-BindAddress`. Mặc định chỉ bind loopback.
Các biến môi trường process được service đọc lúc khởi động:

| Biến | Mặc định |
| --- | --- |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` |
| `OLLAMA_MODEL` | `llama3.2:3b` |
| `OLLAMA_TIMEOUT_SECONDS` | `300` |
| `OLLAMA_NUM_CTX` | `8192` |
| `OLLAMA_MAX_TEXT_BYTES` | `8192` |

Service không tự đọc `.env`, không cần API key. `MODEL_VERSION` và `AI_SERVICE_URL`
của V1 không điều khiển service này. Khi chuyển server, cấu hình URL của client đến
AI service; Ollama có thể tiếp tục chỉ bind localhost trên server đó. Truy cập từ
container cần địa chỉ host phù hợp và mount/storage khi triển khai vision sau này.
API hiện dùng cho local, chưa có xác thực ứng dụng hoặc triển khai public.

Đổi sang model text khác phải kiểm tra lại ngân sách context/chất lượng. Đổi model
sang tên vision **không tự bật xử lý ảnh**; cần thêm adapter đọc media có checksum,
giới hạn input và đánh giá. Kiến trúc encoder/fusion tự huấn luyện trong tài liệu 05/15
là phương án nghiên cứu trước đó; hướng hiện tại là LLM qua Ollama, chưa fine-tune.
Vẫn cần nhãn đã duyệt, baseline, ablation và đánh giá phân cấp trên split khóa.

## Kiểm chứng

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
```

Test local dùng HTTP mock để kiểm tra client → service → Ollama, provenance, output
sai cây, model tag đổi, dữ liệu thiếu, ảnh bị bỏ qua, giới hạn và lỗi backend. Kiểm tra
model thật được ghi riêng trong `PROJECT_CONTEXT.md`; không suy chất lượng AI từ test
hợp đồng hoặc một request demo. Chưa có V2 streaming/profile end-to-end.

Thử thật ngày 10/12/2026: client gọi service/Ollama 0.40.21 với Llama 3.2 3B
Q4_K_M, digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72`.
Lượt đầu context 32K trả một response hợp lệ sau 136,4 giây, nhưng gán bài mẫu tẩy
trang sang `technology.devices.smartphones.android_phones`: **sai về nội dung**.
Artifact local: `data/experiments/ollama-local-smoke-20261210.jsonl`, giữ pending review.
Sau quan sát áp lực RAM, mặc định giảm context xuống 8K và tắt truncation/shift.
Lượt kiểm tra cấu hình cuối trả HTTP 200 sau **130,62 giây**, vẫn cùng nhãn sai;
log runner có 5.694 prompt tokens và `truncated=0`. Artifact:
`data/experiments/ollama-local-smoke-8k-20261210.jsonl`. Hai lần đo đều chưa có cache
prompt; chưa benchmark warm requests hoặc streaming. Service `/ready` đạt sau thử.
Đây là minh chứng kết nối, đồng thời là lỗi chất lượng quan sát được; chưa đủ đánh
giá model bằng một mẫu. Cần đánh giá/tinh chỉnh prompt hoặc model trên tập đã duyệt.

Tham khảo: [Ollama Chat API](https://docs.ollama.com/api/chat),
[structured outputs](https://docs.ollama.com/capabilities/structured-outputs),
[Llama 3.2 text](https://ollama.com/library/llama3.2).
Các cờ truncate/shift tham chiếu [Ollama API types](https://github.com/ollama/ollama/blob/v0.40.21/api/types.go).
