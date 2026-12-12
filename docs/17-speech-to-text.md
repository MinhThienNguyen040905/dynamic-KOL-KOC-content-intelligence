# Speech-to-text qua Groq Whisper

**Cập nhật 11/12/2026:** đã thêm `extract_audio=true` ở API và `--extract-audio` ở CLI,
FFmpeg tách/chia WAV 600 giây, cache từng đoạn và giữ checksum video riêng với audio.
Worker V2 tự gọi bước này khi policy STT bật; nhánh direct-video cũ vẫn giới hạn 24 MB.
Xem [pipeline V2](19-v2-pipeline.md) về source limits, provenance và cấu hình. Những
mô tả chưa có audio extraction/worker bên dưới là trạng thái trước bản cập nhật này.

Cập nhật **11/12/2026**. Theo lựa chọn người dùng, thêm adapter gọi Groq Whisper,
mặc định `whisper-large-v3-turbo`. Đây là bước chuẩn bị transcript cho classifier
chủ đề; không thêm tác vụ AI sản phẩm. Code ở `projects/kol_content_intelligence/src/kol/stt.py`.

```text
Video local đã ready và có checksum
  → kiểm tra media ID/revision/bytes
  → upload video đến Groq /audio/transcriptions
  → cache transcript + provenance
  → PreparationRequest V2 có transcript
  → /v2/analyze (gọi riêng) → classifier chủ đề
```

## Đã có và giới hạn

- HTTP endpoint `POST /v2/transcribe` trên AI service riêng cổng 8002 và CLI
  `python -m kol.stt`. Không cần Ollama đang chạy để thực hiện STT.
- Upload trực tiếp video **MP4, WebM, MPEG**, tối đa **24.000.000 byte**. Groq nhận
  file video/audio tại endpoint transcription; bản đầu chỉ chọn video attachment
  của hợp đồng V2, không tự coi audio track riêng là video.
- Chỉ đọc `file://` trong `STT_MEDIA_ROOT`, resolve đường dẫn và kiểm tra SHA-256.
  Không tự tải URL/Drive/S3; video `pending` không được biến thành `ready` để gọi API.
- Chưa tách audio bằng FFmpeg, chia đoạn, xử lý video lớn hoặc workflow Kafka/Airflow.
  File vượt giới hạn trả 413, không tự cắt bỏ phần cuối để qua giới hạn.
- Mỗi request xử lý **một media ID**; bài nhiều video vẫn giữ nguyên một content.
  Các transcript khác/OCR và metadata nguồn được giữ; chỉ transcript của video được
  chọn được thêm/thay. Bản transcript `ready` đã có chỉ được thay khi
  `replace_existing=true` hoặc CLI `--replace-existing`.
- `/v2/analyze` không tự kích hoạt STT hay tiêu thêm quota. Sau STT, dùng trường
  `request` trả về để gọi classifier. Transcript dài vẫn có thể vượt ngân sách text
  của classifier; chưa có chunk/tóm tắt hay cắt transcript tự động.
- Không đổi schema V2, taxonomy, migration/checkpoint hoặc pipeline V1.

## Cấu hình key local

Đã có `.env.stt` local với key trống trên máy triển khai; file bị gitignore và loại
khỏi Docker build context. Nếu chưa có file, sao chép template:

```powershell
Copy-Item .env.stt.example .env.stt
```

Mở `.env.stt`, điền **Groq API key** vào `STT_API_KEY`; không gửi key vào chat hoặc
commit. Nếu đã có file thì chỉnh file hiện tại, không chạy lệnh sao chép để ghi đè.
Key STT độc lập với key annotation Claude/gateway và Ollama.

```dotenv
STT_API_KEY=YOUR_GROQ_KEY
STT_BASE_URL=https://api.groq.com/openai/v1
STT_PROVIDER=groq
STT_MODEL=whisper-large-v3-turbo
STT_LANGUAGE=vi
STT_MEDIA_ROOT=data/raw
STT_CACHE_DIR=data/extractions/stt
STT_TIMEOUT_SECONDS=120
STT_MAX_UPLOAD_BYTES=24000000
```

Các giá trị đường dẫn tương đối được tính từ thư mục chạy process. Đổi
`STT_MEDIA_ROOT` sang đúng thư mục chứa media đã materialize nếu dùng output từ tool
ngoài repo. Video trong request phải có URI local đúng với file đó và checksum khớp.
Khi chạy Docker, cần mount media vào container và dùng URI/path trong container;
key chỉ truyền lúc chạy, không đưa vào image. Bản cập nhật này chưa thêm Docker STT.

`STTSettings.from_env()` đọc `.env.stt` hoặc đường dẫn trong `STT_ENV_FILE`; chỉ nhận
danh sách biến STT được hỗ trợ. Biến môi trường process ưu tiên hơn file. Không nạp
cấu hình hệ thống hoặc file credential của tool crawler. Để Groq tự nhận diện ngôn
ngữ, đặt `STT_LANGUAGE=`; trường language được lưu là hint gửi lên, không giả làm
ngôn ngữ đã được provider xác nhận.

Sau khi đổi key/config, khởi động lại service:

```powershell
.\scripts\local\start-ai-service.ps1
# Hoặc chọn file config riêng:
.\scripts\local\start-ai-service.ps1 -SttEnvFile .env.stt.local
```

`GET /v2/capabilities` có mục `stt.configured`; chỉ báo key đã cấu hình, không kiểm
tra hiệu lực key/quota. `/ready` của service vẫn kiểm tra Ollama, không tự gọi Groq.

## CLI: thử trước, rồi gọi STT

Input là `PreparationRequest` JSONL V2 từ export của tool hoặc dữ liệu đã chuẩn bị;
không đưa `content.jsonl` V1 vào đây. Chọn media ID có thật trong input. Ví dụ đường
dẫn bên dưới là chỗ điền dữ liệu của bạn, không phải bộ video đã thu sẵn.

```powershell
.\.venv\Scripts\python.exe -m kol.stt `
  --file data/normalized/TEN_RUN/multimodal.jsonl `
  --media-id MEDIA_ID_TU_INPUT `
  --output-dir data/experiments/stt-dry-run-01 `
  --limit 1 `
  --dry-run
```

Dry-run đọc và kiểm tra bytes/checksum/giới hạn, không cần key, không gọi mạng, không
tạo transcript hoặc cache. Output phải là thư mục mới. Bỏ `--dry-run` để gọi Groq:

```powershell
.\.venv\Scripts\python.exe -m kol.stt `
  --file data/normalized/TEN_RUN/multimodal.jsonl `
  --media-id MEDIA_ID_TU_INPUT `
  --output-dir data/experiments/stt-run-01 `
  --limit 1
```

Mặc định tối đa 1 bản ghi có media ID khớp, tối đa một lần gọi provider/bản ghi cache
miss, không retry tự động. `--limit` chỉ tăng khi chủ động mở rộng phạm vi. CLI chọn
đúng media ID, không tự xử lý tất cả video trong file. Có `--env-file PATH` để dùng
config khác. Output:

| File | Nội dung |
| --- | --- |
| `results.jsonl` | Updated request, extraction, provenance, input version, cache/dry-run flags |
| `multimodal.jsonl` | Request V2 để gọi `kol.inference_client` hoặc `/v2/analyze` |

CLI ghi từng kết quả đã xong. Nếu batch lỗi giữa chừng, output có thể chỉ chứa các
kết quả trước đó; exit code 1 và không coi batch đã hoàn tất. Chạy lại từ input gốc
với thư mục output mới để tận dụng cache. Không ghi nhãn chủ đề, không publish Kafka
hoặc lưu PostgreSQL; không biến transcript thành ground truth chủ đề.

## Gọi API

Body gồm request V2, media ID, và các tùy chọn:

```python
import json
from pathlib import Path
import httpx

request = json.loads(Path("data/normalized/TEN_RUN/multimodal.jsonl")
                     .read_text(encoding="utf-8").splitlines()[0])
with httpx.Client(base_url="http://127.0.0.1:8002", timeout=150) as client:
    response = client.post("/v2/transcribe", json={
        "request": request,
        "media_id": "MEDIA_ID_TU_INPUT",
        "dry_run": False,
        "replace_existing": False,
    })
    response.raise_for_status()
    updated_request = response.json()["request"]
    # updated_request có thể gửi tiếp đến /v2/analyze bằng client timeout phù hợp.
```

Bài có nhiều video: lấy `request` sau video thứ nhất làm đầu vào cho video thứ hai
để giữ cả hai transcript. Không tạo bài mới cho từng attachment. Nên gọi bước STT
trong media worker riêng khi nối streaming; không chặn từng dòng Spark bằng STT.

## Provenance, cache và lỗi

- `extraction.input_sha256` là hash **video nguồn**, khớp media của bài; model version
  chứa model ID cấu hình và adapter version. Không tuyên bố model ID là snapshot
  backend bất biến đã được nhà cung cấp xác nhận.
- Bản đầu upload nguyên bytes video nên `upload_sha256 == source_sha256`. Nếu sau
  này tách audio phải giữ hai checksum riêng, không thay checksum video bằng audio.
- Cache key gồm content key, source revision, media ID, checksum, endpoint/provider,
  model, language và adapter version. Cache dưới `data/extractions/stt/` giữ extraction
  và provenance, không giữ key/header hoặc toàn bộ response body tùy ý của provider.
- Retry cùng input dùng cache, không tăng phí; source revision/model/provider đổi
  tạo cache khác. Tạo input version V2 mới khi transcript thay đổi, không đổi source
  revision hay timestamp nguồn để ép hợp lệ.
- Lock theo cache key chặn hai process gọi trùng đồng thời (409). Cache hỏng hoặc
  lock còn lại sau crash yêu cầu kiểm tra trước khi thử lại; không tự xóa để gọi lại.
- API timeout có thể xảy ra sau khi provider đã xử lý/tính quota. Không có cam kết
  exactly-once qua mạng; không tự retry timeout/429/5xx. Lưu cache local không thay
  thế cơ chế canonical result/profile của streaming V2.
- HTTP 409: pending/checksum/ready transcript/cache/lock; 403: ngoài media root;
  404: file không đọc được; 413: quá giới hạn; 422: input/URI/container không hỗ trợ;
  503: thiếu key hoặc mất kết nối; 504: timeout; 429: quota; 502: lỗi provider/output.
  Lỗi vận hành trả HTTP error, không giả thành transcript rỗng hay `out_of_taxonomy`.
- Provider trả text rỗng vẫn là kết quả `ready` hợp lệ; không đánh dấu modality
  transcript khả dụng và không tự khẳng định đó là file không có lời nói.

## Kiểm chứng

Kiểm tra local 11/12/2026: **96 pytest passed, 3 PostgreSQL tests skipped**; Ruff check
và format đạt. 27 test mới dùng mock Groq, bao gồm multipart upload, checksum,
cache/version, nhiều media, dry-run CLI, secret không vào artifact, lỗi provider,
không retry và chặn request trùng đồng thời. Payload video test là bytes synthetic,
không chứng minh codec hợp lệ hoặc chất lượng nhận dạng lời nói.

Service local 8002 đã restart với endpoint mới. Capabilities báo `configured=false`;
HTTP smoke dùng fixture pending trả 409 trước khi upload. Không gọi Groq trong
smoke này. Log process ở `.local/logs/ai-stt.stdout.log` / `ai-stt.stderr.log`.

Chưa gọi Groq thật, chưa có transcript thật hoặc điểm WER; cần key và video local
hợp lệ để kiểm tra tích hợp thực tế. Chưa nối downloader/audio extraction, worker
Kafka, Airflow hoặc database/profile V2. Tool crawler bên ngoài không bị sửa.

Tham khảo hợp đồng API, model và giới hạn upload: [Groq Speech to Text](https://console.groq.com/docs/speech-to-text).
