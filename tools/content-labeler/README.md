# Content Collector & Labeler

Workspace riêng cho tool thu thập nội dung và hỗ trợ gán nhãn dataset KOL/KOC. Bản khởi tạo ngày **29/11/2026**. Chạy độc lập qua CLI, không cần khởi động Kafka, Spark, PostgreSQL hoặc Airflow.

Tool nằm trong repository để tái sử dụng hợp đồng V2 và taxonomy của `kol`; chưa là repository hoặc ứng dụng web riêng. Có Python package, virtual environment, `.env`, cấu hình nguồn và dữ liệu chạy riêng. Không thay `.env`, dữ liệu pilot hoặc pipeline chính.

## Đã chạy được và phần còn thiếu

| Thành phần | Trạng thái |
| --- | --- |
| Cấu hình nguồn và credential, doctor | Đã có; không in giá trị secret |
| Demo offline | Chuẩn bị 6 nội dung fixture tổng hợp, không gọi API |
| Collector YouTube theo channel ID/@handle/URL kênh | Đã nối collector hiện có; thu text và reference thumbnail |
| Chuẩn bị V2, prompt bundle và hàng chờ rà soát | Đã có; một bài gốc là một đơn vị |
| Provider model | Có interface, chưa chọn model và chưa có adapter chạy thật |
| Gán nhãn tự động | Chưa triển khai; lệnh `label` báo rõ và không gửi request |
| TikTok, Facebook, Instagram | Có mục cấu hình tắt mặc định, chưa có collector; bật sẽ bị chặn trước thu thập |
| Tải media, STT, OCR | Chưa triển khai; URL ảnh/video chỉ là reference pending |
| Giao diện rà soát, export dataset đã duyệt, resume/scheduler | Chưa triển khai; đã có schema hàng chờ cho bước tiếp theo |

Đích đến: cấu hình kênh/tài khoản/từ khóa → thu thập → xử lý media → model ngoài đề xuất nhãn → người duyệt → dataset. Bản đầu chỉ thu YouTube theo kênh; tìm kiếm từ khóa và browser collector sẽ là adapter riêng, không giả định đã có.

## Thiết lập trên Windows

Từ thư mục gốc repository:

```powershell
cd tools/content-labeler
./setup.ps1
./run.ps1 doctor
./run.ps1 demo
```

`setup.ps1` tạo `.venv` trong folder tool, cài editable project chính và tool, tạo `.env` từ mẫu nếu chưa tồn tại, rồi chạy doctor. Có thể chỉ rõ Python 3.10–3.12:

```powershell
./setup.ps1 -Python 'C:/path/to/python.exe'
```

Script không reset file `.env` hoặc xóa virtual environment đang có. Khi đã cài, cũng có thể chạy trực tiếp:

```powershell
./.venv/Scripts/python.exe -X utf8 -m content_labeler doctor
./.venv/Scripts/kol-labeler.exe demo
```

## Cấu hình

Sửa file `.env` **trong folder tool**:

```dotenv
YOUTUBE_API_KEY=
LABELER_PROVIDER=unconfigured
LABELER_API_KEY=
LABELER_MODEL=
LABELER_API_BASE_URL=
```

Chưa xác định model nên giữ provider `unconfigured`; có key không có nghĩa đã có adapter. Không điền tên model giả để bật gán nhãn. Khi chọn dịch vụ sẽ bổ sung adapter đúng API, khả năng đọc ảnh, giới hạn/retry và usage.

YouTube key được lấy từ biến môi trường process trước, sau đó `.env` của tool; nếu chưa có/để trống thì dùng **riêng YouTube key** từ `.env` gốc repository. Biến môi trường process đặt chuỗi rỗng sẽ chủ động tắt fallback. Không sao chép secret gốc vào tool; các credential model chỉ đọc cấu hình tool/process.

Các file `.env`, `data/`, `sessions/`, `logs/` trong tool được gitignore. Parser `.env` hỗ trợ dòng `KEY=value` và cặp dấu nháy, không thực thi lệnh/nội suy và không hỗ trợ chú thích cuối giá trị.

## Thu thập YouTube

`config/sources.json` có một kênh YouTube mẫu bật sẵn, giới hạn **5 video**. Ba nền tảng khác tắt sẵn. Ví dụ nguồn:

```json
{
  "sources": [
    {
      "platform": "youtube",
      "target": "https://www.youtube.com/@realvatvostudio",
      "enabled": true,
      "limit": 5
    }
  ]
}
```

Sau khi sửa nguồn theo nhu cầu:

```powershell
./run.ps1 collect
```

Lệnh này thực sự gọi YouTube API bằng key đã cấu hình. Thu theo thứ tự uploads playlist, không phải mẫu ngẫu nhiên. Có thể chọn file cấu hình khác:

```powershell
./run.ps1 collect --sources config/sources.json
```

Kênh lỗi được ghi mã lỗi trong manifest; các kênh còn lại tiếp tục. Nếu tất cả kênh lỗi/không có dữ liệu thì run là `collection_failed`, không báo đã chuẩn bị thành công. Chưa có resume giữa trang; chạy lại tạo run mới. Collector tái sử dụng retry có giới hạn của `kol.pilot`.

## Chuẩn bị dữ liệu đã có

```powershell
./run.ps1 prepare --input ../../data/samples/multimodal-v2.jsonl
```

Input phải là JSONL `PreparationRequest` V2. Không trực tiếp nhận `content.jsonl` V1 hoặc output `PreparedInput`. Với pilot YouTube mới, dùng sidecar `multimodal.jsonl`. Dữ liệu nhập được kiểm tra trước tạo run; bài trùng cùng input chỉ có một queue entry, nhiều revision khác nhau của cùng bài sẽ bị từ chối để chọn phiên bản hiện hành.

## File đầu ra của mỗi lượt

```text
data/runs/<thời-gian-UTC>-<mã-ngẫu-nhiên>/
├── manifest.json
├── content.jsonl
├── prepared.jsonl
├── review_queue.jsonl
└── prompts/
    └── <content_key>.json
```

- `content.jsonl`: dữ liệu gốc theo hợp đồng V2 cùng media/extraction hiện có.
- `prepared.jsonl`: text blocks, ảnh ready, modality states và input version.
- `prompts/`: hướng dẫn nhãn, cây draft, text/ảnh reference và mô tả output; chưa gửi tới model. Một URI ảnh trong file không có nghĩa model đã nhìn thấy ảnh.
- `review_queue.jsonl`: `waiting_for_provider`, `unreviewed`, `proposed_analysis=null`, `reviewed_analysis=null`. Không biến fixture thành nhãn model hoặc ground truth.
- `manifest.json`: nguồn, số bài, checksum dữ liệu/queue, taxonomy/prompt version, trạng thái và số model call (hiện luôn 0).

Demo là dữ liệu tổng hợp có URL `example.invalid` và một transcript fixture; không phải kết quả STT thật. Prompt không đưa creator ID làm feature; source text có thể còn footer và cần chính sách chuẩn hóa khi tích hợp model.

## Kiểm tra

Trong folder tool:

```powershell
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/ruff.exe check .
./.venv/Scripts/ruff.exe format --check .
```

Test không gọi mạng/model. Kiểm tra cấu hình, preflight nền tảng chưa hỗ trợ, lỗi từng nguồn, dữ liệu trùng và demo không sinh nhãn giả. Test chính của project vẫn chạy riêng ở root. CI cài thêm tool và chạy bộ test này.

## Điểm nối cho bước tiếp theo

- `collectors/`: adapter nguồn trả `PreparationRequest` và thống kê thu thập; YouTube đã có, nguồn khác cần xác minh cách truy cập.
- `providers/`: `LabelingProvider` và `LabelProposal`; response sau này phải qua `validate_proposal` để kiểm tra content/input/taxonomy và modality.
- `prompts.py`: prompt phiên bản `labeling-draft-v1`; các quy tắc vẫn theo taxonomy draft và chưa thay codebook đã duyệt.
- `workflow.py`: quản lý run, provenance và hàng chờ. Nối provider rồi mới thêm lịch sử proposal/reviewer, cache, hạn mức chi phí và export.

Thiết kế nền tảng ở [tài liệu hệ thống đa phương thức](../../docs/15-multimodal-system.md). Sau khi chọn model, bước kế tiếp là adapter API và một lượt thử nhỏ có kiểm tra nhãn; media download/STT và UI được triển khai thành các phần riêng.
