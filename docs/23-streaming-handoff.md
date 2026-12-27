# Xử lý cuốn chiếu từng bài V2

Cập nhật 15/12/2026. Thiết kế này giữ phạm vi phân loại chủ đề và đơn vị một bài
gốc, không chuyển video thành luồng frame. Nguồn được poll theo lịch hiện có;
near-real-time sau khi phát hiện bài không đồng nghĩa phát hiện bài ngay khi đăng.

## Luồng hiện hành

Từ 16/12/2026, [Airflow quản lý lịch thu thập](28-airflow-collection-scheduling.md)
và giao task cho collector. Luồng bàn giao từng bài bên dưới không đổi.

```text
Collector phát hiện/tải bài 1 → checkpoint nguyên tử → V2 raw outbox
Collector tiếp tục bài 2                 ↓
                            outbox-v2 → Kafka → Spark → job
                                                     ↓
                                           worker STT/OCR/Ollama
                                                     ↓
                              result outbox → Kafka → Spark sink
                                                     ↓
                          canonical + đóng góp profile + bucket ngày
                                                     ↓
                                          API và dashboard
```

`kol.collector_agent.CheckpointPump` kiểm tra checkpoint khoảng mỗi giây trong
khi subprocess crawler còn chạy. Tool hiện có ghi `content.jsonl` bằng file tạm
rồi atomic replace; chỉ đọc một generation hoàn chỉnh, không tail dòng JSONL đang
ghi. Mỗi generation được giữ dưới `source-content-<sha256>.jsonl`; collection item
giữ SHA/dòng nguồn. Tool ngoài repo và snapshot source của nó không bị sửa.

Trong lúc cào, bài còn media pending được giữ chờ. Khi các media đã có trạng thái
kết thúc, bài hợp lệ được ghi item + raw outbox trong cùng transaction, có kiểm tra
claim token và watch còn bật. Cuối lượt vẫn đối soát toàn checkpoint; bài còn
pending được chuyển với đúng trạng thái để pipeline áp dụng policy nguồn thiếu.
Không tự đổi URL pending thành ready. Media bytes/root/checksum tiếp tục được
worker xác minh trước inference. Một bài nhiều media vẫn là một đơn vị.

`outbox-v2` là service riêng, không chờ kết thúc crawler hay inference. Cơ chế
`FOR UPDATE SKIP LOCKED`, event key ổn định và sink idempotent giữ giao hàng
at-least-once; không tuyên bố exactly-once qua broker/model/database. Các bộ phát
outbox cũ trong Spark/worker vẫn có thể cùng hoạt động mà không claim chung row.
Khi publisher gặp lỗi, service tạo publisher mới để không giữ danh sách lỗi cũ.

## Backpressure và giới hạn

- `COLLECTOR_MAX_PENDING=100`: hoãn claim lượt mới khi raw chưa được Spark tiếp
  nhận + các job queued/running/awaiting_sink đạt ngưỡng. Raw đã giao Kafka vẫn
  tính chờ cho đến khi có normalization receipt; không cộng lại raw và job đó.
- `COLLECTOR_MIN_FREE_MB=1024`: hoãn/tạm dừng cào khi filesystem raw còn dưới
  mức dung lượng trống này. Không tự xóa raw/media hoặc volume để giải phóng chỗ.
- Nếu đầy giữa lượt, collector ghi cooperative pause qua control file của tool;
  chỉ tự bỏ pause do chính claim token này đặt, không ghi đè cancel/pause khác.
  Request đang thực hiện có thể cần đến điểm kiểm tra/timeout mới dừng. Đây là
  ngưỡng điều tiết, không phải giới hạn cứng số bài hoặc byte đang truyền.
- Heartbeat/kiểm tra watch vẫn tiếp tục khi backpressure; tối đa 6 giờ chờ áp lực
  mỗi lượt, tách khỏi ngân sách 30 phút chạy crawler. Hết hạn lưu partial để giữ
  dữ liệu, không retry dồn. Thiếu dung lượng cần người vận hành xử lý lưu trữ.
- Một collector và một download worker; worker AI xử lý tuần tự từng bài. Tải
  bài tiếp theo và phân tích bài trước có thể chồng lấp. Không mặc định tăng
  concurrency Ollama trên máy CPU.

## Profile được cập nhật theo kết quả

Migration mới `006_streaming.sql` giữ nguyên 001–005. Có:

- `v2_raw_receipts`: xác nhận raw đã được normalization tiếp nhận, cả duplicate
  và stale input; các job lịch sử có origin riêng và received_at NULL.
- Các thời điểm ingested/started/finished và mode trên job mới. Không điền giả
  thời gian chạy cho job lịch sử.
- `v2_profile_contributions`: mỗi content_key có tối đa một đóng góp, chọn nguồn
  hiện hành xuyên run theo policy của docs 21.
- `v2_profile_buckets`: số bài theo source/account/ngày UTC+7/taxonomy/model và
  từng node hoặc trạng thái phân loại. Node chung của nhiều path chỉ tính một lần.

Submit revision/job mới rút đóng góp cũ nếu nó trở thành nguồn hiện hành. Kết quả
chỉ thêm đóng góp khi canonical hiện hành đã completed; kết quả cũ đến muộn không
khôi phục nhãn revision cũ. Chuyển creator/model/cây sẽ trừ bucket cũ trước khi
thêm bucket mới trong cùng transaction. Khóa content và khóa tài khoản theo thứ
tự ổn định bảo vệ cập nhật đồng thời. Migration backfill từ dữ liệu canonical có
sẵn; giữ lịch sử và không gọi lại model.

`GET /v2/pipeline/streaming/profile` đọc bảng bucket, hỗ trợ source, creator_id,
since/until dạng ngày UTC+7 (until loại trừ), limit/offset. Đây là profile kết quả
hiện hành; lịch sử version, chi tiết bài và person mapping vẫn dùng API hồ sơ
hiện có. Không cộng các hàng khác taxonomy/model thành một phân bố chung. Dashboard
hồ sơ cũ vẫn query chi tiết; trang streaming hiển thị trực tiếp các bucket mới.

## Theo dõi và replay

**Cập nhật chế độ liên tục 18/12/2026:** form mặc định chọn Chạy liên tục.
Phiên gửi các bài/revision chưa ghi nhận trong lượt Drive được chọn, theo các đợt
tối đa 1000 bài. Khi hết dữ liệu thì chuyển waiting và kiểm tra metadata Drive
mỗi 60 giây; checksum không đổi thì không tải lại content.jsonl.
Tạm dừng giữ vị trí; Tiếp tục hoạt động trong cùng phiên, kể cả sau restart.
Dừng kết thúc phiên. POST simulations/{id}/pause và /resume điều khiển pause/resume.
Migration 013 bổ sung continuous/waiting/paused; phiên cũ giữ chế độ hữu hạn.
Chưa tự quét các thư mục run Drive khác. Bỏ chọn Chạy liên tục để dùng số bài
giới hạn như mô tả bên dưới.

Dashboard Tổng quan có mục **Nguồn bài gửi vào hệ thống**. Chọn **Giả lập streaming từ Drive**,
chọn lượt dữ liệu, **Creator**, số bài (1–1000) và khoảng cách gửi (1–3600 giây), rồi bấm
**Bắt đầu gửi bài**. Mặc định 10 bài, 30 giây/bài, OCR bật và STT tắt.
Một lượt chạy hữu hạn, dừng khi đạt giới hạn hoặc hết bài hợp lệ. Chỉ một lượt
đang phát tại một thời điểm; không tự lặp vô hạn dữ liệu cũ.

Danh sách creator lấy từ metadata `content.jsonl` của lượt Drive đang chọn.
Chọn riêng một creator sẽ lọc theo cặp nền tảng và ID trước khi giới hạn số bài.
Chế độ liên tục cũng giữ bộ lọc này khi kiểm tra bài mới trong cùng lượt Drive.
Migration `014` lưu cặp định danh cho mỗi phiên giả lập. Các phiên cũ và lựa chọn
**Tất cả creator** vẫn dùng toàn bộ lượt Drive.

Service `stream-simulator` chuẩn bị metadata Drive, lưu cursor trong PostgreSQL,
rồi bàn giao từng envelope mode replay vào raw outbox. Cursor và sự kiện commit
trong cùng transaction để phục hồi sau restart. Nhịp thực có thể chậm hơn cấu hình;
khi backlog job từ 100 trở lên, việc phát chờ giảm tải. Outbox → Kafka → Spark →
worker AI vẫn xử lý thật; giữ thời điểm nguồn và checksum.

**Dừng gửi thêm** ngừng tạo sự kiện tiếp theo. Bài đã vào outbox hoặc pipeline tiếp
tục được phân tích. Chọn lại chế độ Theo dõi nguồn thực chỉ đổi form hiển thị;
muốn kết thúc lượt đang chạy dùng nút Dừng. Nguồn creator thật vẫn theo lịch độc lập.
Đóng tab không dừng simulator. Khối tiến độ phân biệt bài đã bàn giao và job đã
hoàn tất/lỗi; trạng thái Đã bàn giao hết bài chưa đồng nghĩa AI xử lý xong.

API `GET/POST /v2/pipeline/simulations` đọc/tạo lượt, và
`POST /v2/pipeline/simulations/{id}/stop` dừng. Lịch sử lưu trong
`v2_stream_simulations` (migration 012); UI hiển thị lượt mới nhất.

Mở `/streaming` từ sidebar dashboard. Trang cập nhật mỗi 5 giây, hiển thị backlog
toàn hệ thống, tuổi job/raw chờ lâu nhất, outbox chưa phát, heartbeat collector,
latency p50/p95 và throughput job theo live/replay trong 60 phút. Bộ lọc run chỉ
áp dụng số liệu xử lý; backlog/collector/bucket vẫn có phạm vi toàn hệ thống và
được ghi rõ. API `/v2/pipeline/streaming/metrics?minutes=60&run_id=...` cho phép
chọn cửa sổ 1–1440 phút.

Backlog này không phải Kafka offset lag. Throughput tính job, nên reprocess có
thể tính cùng bài lần nữa. Raw replay phát trực tiếp vào Kafka chỉ có mặt trong
backlog job sau normalization; phần raw chờ ở đây chỉ đo outbox bền vững của main.
Tuổi nguồn observed_at − published_at có cả dữ liệu
backfill, không dùng như benchmark phát hiện bài mới. Chưa có benchmark tài nguyên,
STT, chất lượng AI hoặc hiệu năng quy mô lớn từ việc thêm số liệu này.

Replay có nhịp dùng JSONL `PreparationRequest` V2, giữ nguyên source timestamps,
checksum/revision; envelope ghi mode replay và thời điểm ingest mới:

```powershell
# Chỉ validate/lập kế hoạch, không gọi Kafka/model/STT:
.\.venv\Scripts\python.exe -m kol.streaming_replay `
  --file data/samples/multimodal-v2.jsonl --run-id stream-check `
  --limit 3 --interval 2 --dry-run

# Phát bài thật đã chuẩn bị vào Kafka V2; đây là lệnh xử lý thật:
# docker compose run --rm --no-deps api python -m kol.streaming_replay `
#   --file /app/data/raw/DUONG_DAN_V2.jsonl --run-id stream-demo --limit 3 --interval 2
```

STT/OCR mặc định tắt cho CLI replay mới; `--stt` có thể tiêu quota provider,
`--ocr` bật xử lý ảnh. Giữ giới hạn nhỏ; dùng `--report TEN_FILE_MOI.json` để lưu
job IDs/hash input/thời điểm. Cùng run/input/policy tạo lại job ID ổn định khi
replay lại sau lỗi; thời điểm nguồn không bị sửa để giả thành bài vừa đăng.
Không dùng `kol.replay` V1 cho các file này. Fixture synthetic chỉ kiểm tra luồng.

## Kiểm chứng

```powershell
# Schema PostgreSQL riêng, tự tạo/dọn; worker live không thấy job test:
.\.venv\Scripts\python.exe scripts/check_streaming.py `
  tests/test_streaming.py tests/test_automation.py `
  tests/test_creator_profiles.py tests/test_v2_database.py
```

Test bao phủ phát từng checkpoint, chờ media pending, resume/chống trùng,
normalization receipt, revision pending/late result, model partition, attribution,
migration backfill, timing và phục hồi lease. Test subprocess Linux kiểm tra phân
tích trong khi crawler giả còn chạy; nhãn và crawler là giả lập, không chứng minh
nguồn TikTok/model thật. Hướng dẫn chi tiết kết quả quan sát nằm trong context.

Demo thật cần nguồn thu được bài: cho thấy bài đầu có kết quả trước lúc kết thúc
lượt cào, backlog khi AI chậm, restart/recovery và revision thay đóng góp. Lỗi đọc
feed TikTok đã ghi nhận trước đây chưa được giải quyết bằng thay đổi streaming này.
