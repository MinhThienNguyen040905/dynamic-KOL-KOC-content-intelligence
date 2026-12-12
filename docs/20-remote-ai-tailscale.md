# Served AI trên hai máy Windows qua Tailscale

Cập nhật 12/12/2026. Theo yêu cầu người dùng tách model khỏi máy đang chạy toàn
stack. Hai máy có thể khác mạng Internet. Tailscale tạo đường mạng riêng; vẫn cần
chạy Ollama, cấu hình quyền chia sẻ và firewall trên máy đồng đội.

## Phân công hai máy

| Máy chính | Máy đồng đội |
| --- | --- |
| Kafka, Spark, PostgreSQL, Airflow, API/dashboard | Ollama native Windows và model text/vision |
| Worker Drive/media, FFmpeg/STT, AI FastAPI/OCR/taxonomy | Thực thi suy luận text/vision/OCR bằng model |
| Media raw, checksum, extraction cache, snapshot taxonomy | Model bytes và bộ nhớ CPU/GPU |

AI FastAPI vẫn đọc/kiểm tra media local, gửi text và ảnh đã chuẩn hóa qua Ollama
HTTP API. Không gửi video gốc hoặc toàn bộ kho dữ liệu, không cần shared folder.
STT vẫn gọi Groq khi có key; chưa chuyển audio extraction sang máy đồng đội.
Không đổi topic, checkpoint, volume, migration, phạm vi AI hoặc trạng thái draft.
Không mở public API, không dùng Tailscale Funnel, không cần port forwarding router.

## Máy đồng đội

Gửi riêng hai file trong [`scripts/tailscale/`](../scripts/tailscale/README.md):
`README.md` và `serve-ollama.ps1`. Làm theo README để:

1. Cài Tailscale/Ollama, đăng nhập tài khoản riêng, Share máy AI cho người dùng máy
   chính hoặc mời vào cùng tailnet với quyền phù hợp.
2. Lấy IP Tailscale của cả hai máy. Chạy script server với `-ClientIP` là IP máy chính;
   tạo firewall rule giới hạn đúng máy gọi. Server chỉ bind IP Tailscale.
3. Tải đúng model `llama3.2:3b` và `qwen3-vl:2b-instruct` nếu dùng cấu hình mặc định.
4. Giữ server chạy và gửi URL dạng `http://100.x.x.x:11434` cho máy chính.

Không dùng chung mật khẩu/auth key. Không tự gửi credential Drive/Groq cho máy AI.
Máy AI nhận nội dung text và ảnh đang phân loại nên hai bên cần thống nhất việc
chia sẻ dữ liệu. Giữ tag/digest và taxonomy/model version trong kết quả như trước.

## Máy chính: kiểm tra kết nối

Cài/đăng nhập Tailscale, nhận lời mời Share từ đồng đội. Lấy IP:

```powershell
& 'C:\Program Files\Tailscale\tailscale.exe' ip -4
```

Thay IP ví dụ dưới đây bằng IP thật của máy AI:

```powershell
& 'C:\Program Files\Tailscale\tailscale.exe' ping 100.64.0.10
python projects/kol_content_intelligence/src/kol/ollama_probe.py --url http://100.64.0.10:11434
```

Probe chỉ đọc `/api/version` và `/api/tags`, không inference/STT/pull model. Kiểm tra
Ollama >= 0.40.21 và có đúng tag/digest metadata. Có thể dùng Python chuẩn, không cần
dependency dự án. Nếu đổi model trong `.env`, truyền từng `--model TEN_MODEL` tương ứng.

## Khởi động chế độ remote

Khởi động Docker Desktop trước. Từ root repo:

```powershell
.\scripts\start.ps1 -RemoteOllamaUrl 'http://100.64.0.10:11434' -Build
```

Launcher giữ cấu hình Drive local đã chuẩn bị trước đó; có thể thêm `-DriveConfig`
nếu cần chuẩn bị lại. `-Build` cần trong lần đầu để image có module probe mới.
Lần sau có thể bỏ `-Build` nếu code/image không đổi.

Launcher dùng `docker-compose.yaml` + `docker-compose.remote-ai.yaml`. Override đưa
Ollama/model-init local vào profile không bật, bỏ dependency model-init khỏi AI API
và đổi `OLLAMA_BASE_URL` sang URL từ tham số. Các biến remote chỉ áp dụng cho process
launcher, không sửa `.env` hoặc cấu hình mạng hệ thống. Không bật profile
`local-ollama` khi vận hành remote.

Trước khi khởi động stack, launcher kiểm tra metadata từ **host**, rồi kiểm tra lại
từ **container**. Host kết nối được chưa chứng minh Docker Desktop định tuyến được
qua Tailscale. Preflight lỗi thì không gọi `up` toàn stack; không tự chạy model local
để thay thế. Một container probe tạm thời được tạo/xóa; không chạy inference.
Nếu container local từ lần cũ đang bật, sau khi preflight đạt launcher dừng worker/
Ollama/model-init local rồi mới khởi động stack remote.

Khi khởi động thành công, hàng đợi cũ tiếp tục được xử lý. Auto reconcile vẫn theo
cấu hình `V2_AUTO_REPROCESS` hiện có; model digest thay đổi có thể xếp job phân loại
lại. Giữ nguyên lịch sử và quy tắc một content/node một lần.

Kiểm tra API local và trạng thái:

```powershell
Invoke-RestMethod http://localhost:8002/ready
docker compose ps -a
docker compose logs --tail 50 ai-v2 worker-v2
```

Trên máy AI, `ollama ps` khi inference đang chạy cho biết CPU/GPU. Không suy tốc độ
từ tên laptop gaming; cần đo cùng bài mẫu và biết GPU/VRAM. Kiểm tra metadata không
đánh giá chất lượng model hoặc chứng minh GPU hoạt động.

## Dừng và quay lại local

```powershell
# Dừng container của project, giữ nguyên dữ liệu:
docker compose stop
# Chạy lại toàn bộ local khi chủ động muốn dùng CPU/model local:
.\scripts\start.ps1
```

Khi dùng remote, luôn khởi động bằng `-RemoteOllamaUrl`; `docker compose up -d` mặc
định vẫn là local. Không chạy cả hai chế độ đồng thời. Docker Desktop hiện có thể
đã giữ container cũ với restart policy; kiểm tra trạng thái khi mở Desktop trở lại.
Không xóa volume/checkpoint/model cache để chuyển chế độ.

Nếu máy AI sleep/offline, metadata/readiness có thể lỗi; job inference có timeout,
không giả thành nhãn thành công và không tự chuyển về CPU local. Khôi phục kết nối
rồi kiểm tra trạng thái job trước khi phân loại lại.

## Nguồn kỹ thuật

- [Tailscale Windows](https://tailscale.com/docs/install/windows)
- [Chia sẻ máy giữa tài khoản](https://tailscale.com/docs/features/sharing)
- [Ollama Windows](https://docs.ollama.com/windows)
- [Ollama environment/network và kiểm tra GPU](https://docs.ollama.com/faq)
