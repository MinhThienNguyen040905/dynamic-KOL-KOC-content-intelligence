# Gán nhãn đề xuất cho dữ liệu Drive

Thiết lập ngày 19/12/2026. CLI `kol.dataset_annotation` dùng phần chuẩn bị của
`kol.media_pipeline.Pipeline`: materialize Drive/checksum → audio/STT nếu bật →
OCR nếu bật → phân loại. Đây là luồng tạo dataset riêng, không enqueue job vào
Kafka/PostgreSQL hoặc cộng nhãn vào profile. Bình luận tiếp tục tắt.

## Model và cây chủ đề

- Mặc định `claude-local`: Claude Messages-compatible trước, local khi chưa có key,
  đạt giới hạn request đã đặt hoặc API trả HTTP **402/429**. Một lỗi 429 cũng có thể
  chỉ là giới hạn tốc độ; policy thận trọng chuyển phần còn lại của đợt sang local,
  không retry dồn và không tuyên bố đã xác minh tài khoản hết tiền.
- HTTP 401/403, lỗi mạng, output sai hoặc lỗi kỹ thuật khác: lưu lỗi và dừng lô,
  không tự xem như hết quota. Lô đó có thể chạy tiếp; request API đã thử không được
  tự gọi lại, bài chưa có proposal chuyển local với lý do lần thử trước chưa có kết quả.
- Local đi qua chính AI service V2, giữ semaphore, route/refine, guard evidence và
  chunking sẵn có. Có ảnh ready thì cần Qwen vision; chỉ chữ dùng Llama.
  Không mở process Ollama/worker riêng hoặc tải model mới.
- Mỗi đợt cố định cây đóng gói `draft-0.2`, lưu checksum và snapshot. AI service phải
  trả đúng cây này. Request dataset đặt `observe_taxonomy=false`, không dùng dataset
  làm bằng chứng tự mở rộng cây. Client kiểm tra capability mới trước khi xử lý thật,
  tránh vô tình gọi service cũ chưa hỗ trợ cách ly này.
- Claude nhận text/transcript/OCR thực có và ảnh đã kiểm checksum/chuẩn hóa. Không
  gửi video/audio, creator ID hoặc đường dẫn storage làm đặc trưng. Claude dùng một
  request với toàn cây/bài; giới hạn 8 ảnh và 131.072 byte chữ, vượt thì báo lỗi,
  không cắt âm thầm. Local tiếp tục dùng chunking của V2.
- Transcript cần STT được cấu hình trong `.env.stt`. Thiếu key/quota hoặc lỗi media
  được ghi ở preparation_stages và trạng thái extraction; không bịa transcript.
  Video chỉ dùng một thumbnail cho mỗi video nguồn, không lấy keyframe.

## Chạy trên Windows

### Beeknoee và model người dùng chọn — 19/12/2026

Người dùng đã điền key trong `.env.beeknoee` local và chọn đúng model
**`bee-tok/deepseek-v4.1-flash-1214`**. Đã kiểm tra authenticated model list HTTP 200,
ID này có supports_vision=true. Key không vào Git; file mẫu
`.env.beeknoee.example` không chứa key. Không đổi cấu hình IDE/agent của nhà cung cấp.

Adapter `kol.beeknoee_annotation` dùng [Chat Completions JSON + ảnh base64](https://platform.beeknoee.com/docs/chat-completions),
`POST https://platform.beeknoee.com/v1/chat/completions`, Bearer auth. Mẫu multipart
`/v1/extract/invoice` mà người dùng gửi thuộc Document AI, không dùng để gán nhãn
topic. Không thêm tác vụ trích xuất hóa đơn/CCCD vào dự án.

`--beeknoee-env-file` / launcher `-BeeknoeeEnvFile` đọc whitelist BEEKNOEE_API_KEY,
BEEKNOEE_BASE_URL, BEEKNOEE_MODEL, BEEKNOEE_MAX_REQUESTS. Chỉ chấp nhận HTTPS đúng
host platform.beeknoee.com và path /v1 hoặc /api/v1; không redirect credential.
Model theo cấu hình tường minh, không tự đổi model. `--max-beeknoee-requests` /
`-MaxBeeknoeeRequests` ghim cap riêng; đợt hiện hành **1785**. Mặc định chỉ dùng cho
bài chưa có proposal; quality pass bên dưới có thể xét bài cũ chưa classified.
Request dùng text/ảnh sẵn có, không tải hoặc gửi video/audio.

Một HTTP call/bài với cây đã ghim và schema ModelDecision. Stream SSE để tránh
timeout upstream khi model suy nghĩ; giới hạn tổng phản hồi/thời gian, chỉ nhận
finish_reason=stop và [DONE]. Bỏ reasoning_content, không lấy JSON bị cắt. Nếu
gateway trả JSON thường hoàn chỉnh thì kiểm finish_reason như cũ. Requested và
reported model phải cùng tên phiên bản (cho phép prefix provider khác), lưu cả hai.
Giữ guard cây, input identity, nguồn/quote/modalities. Không đồng nhất mô tả ảnh
của model với kiểm chứng ngữ nghĩa hoặc human approval.

Chuỗi hiện hành **Beeknoee → Claude → Groq → local**; quota/cooldown/auth/transport
được lưu riêng từng provider. Local vẫn là dự phòng cuối. Cap/reservation ghi
`secondary_attempts(provider=beeknoee,stage=label)` trước HTTP, không retry tự động
request có thể đã tính phí. `beeknoee_extension` ghim public config/model/prompt/cap;
base fingerprint, các counter và kết quả cũ giữ nguyên. Counter/disabled/cooldown
Beeknoee có tên riêng trong manifest. Lỗi response/bị cắt fallback riêng bài đó,
quota hoặc lỗi cấu hình/kết nối chuyển provider; không auto-nạp tiền.
Lỗi stream quá 240s/4MB (`beeknoee_stream_limit`) hoặc response quá lớn chỉ fallback
bài đang xử lý; không đóng circuit cho các bài khác. Không nhận output bị cắt,
không nới giới hạn và không tự retry bài đã reserve. Sửa lỗi này ngày 19/12 sau khi
người dùng yêu cầu mở lại Bee; journal lưu `beeknoee_manual_reopen` và backup
`state.before-beeknoee-reopen-20261219.sqlite3` trước khi mở circuit.

Container trước tăng tốc **`kol-annotation-drive-beeknoee-20261219`**, cùng output
`data/annotations/drive-all-fast-auto-20261219/`; container Groq cũ đã dừng an toàn.
Watcher đã chuyển sang tên này, kèm Beeknoee env/cap khi recovery, vẫn guard disk
2 GiB/2,5 GiB. Có backup `state.before-beeknoee-20261219.sqlite3` và
`before-beeknoee.json`; đã xác nhận **717 proposal trước nâng cấp giữ nguyên**.
Không chạy các container gán nhãn cũ song song. Đã có nhãn thật từ model được
chọn, bao gồm bài dùng ảnh; đây không phải benchmark chất lượng.

**Tận dụng khuyến mãi (19/12):** container hiện hành là
`kol-annotation-drive-bee-resume-20261219` (thay container promo sau khi mở lại Bee),
thêm `--beeknoee-workers 8 --beeknoee-rpm 45
--beeknoee-quality-pass`. Launcher/watcher có tham số tương ứng
`-BeeknoeeWorkers 8 -BeeknoeeRpm 45 -BeeknoeeQualityPass`. Pool yêu cầu automatic,
model đúng ID trên, tối đa 8 worker, 50 RPM và cap 2000. Cấu hình thực tế dùng
45 RPM, cap dataset 1785, giữ khoảng trống dưới hạn tài khoản 50 RPM/2000 RPD.
Pacing tính reservation gần nhất khi restart; chỉ HTTP chạy song song.
Management API đã xác nhận hạn tài khoản và usage costVND=0. Khuyến mãi theo ảnh
người dùng hết ngày 25/12/2026 Việt Nam; pool dừng admission từ 26/12 và fallback.

Sau phần chưa có proposal, quality pass xét kết quả cũ chưa classified và chưa
từng reserve Bee. Chỉ candidate classified qua guard mới thay proposal canonical;
SQLite `proposal_revisions` giữ cả bản trước/candidate và quyết định. Không gọi
lại Bee cho bài đã thử, không thay bài đã classified, không nhân đôi content.
Backup trước tăng tốc: `state.before-promotion-20261219.sqlite3` và
`before-promotion.json` (776 kết quả/567 classified). Nhãn vẫn có nguồn AI,
không phải human ground truth. Các kiểm tra concurrency, pacing, journal, quality,
quota/expiry/fallback nằm ở `tests/test_annotation_parallel.py`.

### Lượt đánh giá lại needs_review có ủy quyền

Module `python -m kol.annotation_review --source OUTPUT_CHINH --output OUTPUT_MOI
--env-file FILE_BEE` chỉ chạy khi source đã finished và lấy tối đa 200 bài
needs_review. Đây là lượt API mới người dùng yêu cầu, có journal/cap/snapshot và
prompt version riêng; không reset reservation đợt cũ. Đợt 19/12 cap 106 calls.
Dùng media đã chuẩn bị, guard không đổi; chỉ candidate classified mới thay nhãn
canonical, mọi candidate đều có lịch sử trong proposal_revisions. Không ép các
bài thiếu căn cứ thành classified. Backup nguồn trước merge trong output mới.
Chạy lại cùng output không gọi lại reservation và không merge lặp.

### Thêm Groq cho đợt đang chạy — 19/12/2026

Theo yêu cầu dùng key Groq đã có, chuỗi provider mở rộng thành **Claude → Groq →
local**. Claude của đợt này đã bị giới hạn nên phần còn lại đi qua Groq trước.
Adapter `kol.groq_annotation` dùng `qwen/qwen3.8-27b`, có trên model list tài khoản
và nhận ảnh + chữ theo [hợp đồng vision Groq](https://console.groq.com/docs/vision).
Không dùng model comment `gpt-oss-20b` để giả nhận ảnh. Nhánh bình luận vẫn tắt.

`--groq-env-file` / launcher `-GroqEnvFile` đọc whitelist `GROQ_API_KEY` và
`ANNOTATION_GROQ_MODEL` từ file local (hiện mount `.env.comments` read-only).
Không đổi credential hoặc cấu hình comment. Dataset chỉ hỗ trợ model vision đã
kiểm trên; muốn model khác cần adapter/policy được kiểm chứng riêng.

Groq route 16 nhóm cấp 1 rồi refine trong subtree, tối đa hai HTTP calls/bài,
không retry. Giữ checksum, cây và guard evidence hiện có. Tối đa 3 ảnh và 8192 byte
chữ; vượt thì dùng local, không bỏ ảnh hoặc cắt text để lách giới hạn. Dùng
reasoning_effort=none và JSON mode; output bị cắt hoặc sai cây/quote không trở
thành nhãn giả. Mô tả ảnh vẫn là model proposal, không kiểm chứng ngữ nghĩa độc lập.

`--max-groq-requests` / `-MaxGroqRequests` là cap HTTP attempts riêng, mặc định 10;
đợt hiện hành đặt **3570** (tối đa 2 lần x 1785 bài), chỉ gọi cho bài chưa có kết quả.
`secondary_attempts` trong journal reserve từng stage trước HTTP; resume không
gọi lại stage/bài có attempt chưa lưu proposal. Lượt lỗi cũ được xếp sau bài chưa
thử trong chế độ automatic, và vẫn có recovery có giới hạn. Provider trả kết quả
needs_review hợp lệ thì lưu nguyên, không coi đó là lỗi cần ép nhãn khác.

Theo header remaining/reset token, client giãn nhịp trước call mới tối đa 65 giây.
429 ngắn có Retry-After <=120 giây tạo cooldown; bài đó dùng local và các bài sau
có thể dùng Groq khi cooldown hết. Quota dài/không có thời gian reset hoặc lỗi
auth/kết nối tắt Groq cho phần còn lại. Request quá lớn theo error category chỉ
fallback riêng bài đó. Không lưu body lỗi: diagnostic chỉ có mã cố định và số
Limit/Requested/Used. Không thay reset/thời gian để vượt quota.

Đợt nâng cấp giữ base fingerprint cũ và ghi `groq_extension` riêng gồm fingerprint
config/model/prompt/cap/activation. Đây là rollout provider được người dùng yêu cầu,
không diễn giải lại nhãn cũ. Không được thay config/cap extension âm thầm khi resume.
Có snapshot `state.before-groq-20261219.sqlite3`, `before-groq.json`; đã đối chiếu
602 proposal cũ giữ nguyên. Manifest có groq_api_attempts_reserved,
groq_disabled_reason, groq_not_before và extension; api_attempts_reserved cũ vẫn là
counter Claude. Kết quả mới ghi backend/model/evidence và provider_chain/fallback.

Container hiện hành **`kol-annotation-drive-groq-20261219`**, cùng output cũ
`data/annotations/drive-all-fast-auto-20261219/`. Watcher đã chuyển sang container
này và truyền đúng Groq env/cap khi recovery; ngưỡng dung lượng vẫn giữ nguyên.
Không chạy lại container fast cũ song song. Đã có bài thật Groq classified dùng
image+text qua đủ 2 stages; đây không phải nghiệm thu độ chính xác.

**Chế độ tự động được người dùng yêu cầu ngày 19/12:** thêm `--automatic` /
`-Automatic`, không có bước chờ người duyệt. Nhãn giữ `label_origin=llm_proposal`,
đánh dấu `label_acceptance=automatic`, `review_status=not_requested`; không khai là
human approved hoặc ground truth. Trạng thái model `needs_review` vẫn có thể xuất
hiện để chỉ sự không chắc chắn, nhưng không tạo tác vụ chờ người dùng.
Chế độ này tiếp tục bằng local cả khi Claude lỗi auth/mạng/output, lưu nguyên mã
lý do chuyển provider. Quota/auth/kết nối sẽ tắt Claude cho phần còn lại của đợt;
output sai, output bị cắt hoặc input vượt giới hạn chỉ chuyển riêng bài đó sang
local, bài kế tiếp vẫn có thể dùng Claude trong request cap. Không tự gọi lại
request có thể đã tính phí. JSON có wrapper ```json được tháo wrapper trước khi
validate, không sửa nội dung JSON hoặc tận dụng output bị cắt.
Chế độ mặc định không có `--automatic` giữ policy dừng
lô khi lỗi kỹ thuật như mô tả ở trên.

`-AllDriveRuns` / `--all-drive-runs` đọc các thư mục run của Drive root đã cấu hình,
lưu danh sách tại `drive-selection.json` để resume đúng snapshot. `-Detached` chạy
container nền; đóng chat hoặc terminal sau khi container đã tạo không dừng đợt.
`-Limit 10000` đủ xử lý toàn bộ tập hiện có trong một invocation, không dừng sau 10 bài.

Service `annotation-ai` ở profile tools là AI riêng dùng source mount read-only,
cùng Ollama/model có sẵn, không public port và tắt taxonomy evolution. Khi dùng nó,
đặt `-ServiceUrl http://annotation-ai:8002`. Không chạy đồng thời các worker AI khác
trên cùng Ollama để tránh tranh tài nguyên. Nó dùng factory `create_app --factory`.
Trong lượt chạy 19/12 chỉ bật postgres, ollama-v2 và annotation-ai; các lịch cào,
worker pipeline, retention và bình luận trước đó đang dừng được giữ dừng.

STT hiện chưa có key nên lượt toàn bộ dùng `--no-stt`. Trong prepare-only,
video không cần cho STT được giữ đúng URI/trạng thái nguồn và bỏ bước tải; vẫn tải
thumbnail, OCR và phân loại với các nguồn thực có. Không tuyên bố đã đọc lời nói.

**Đợt toàn bộ đang chạy ngày 19/12:** sau khi thử OCR local và thấy có lượt sinh
dài rồi thất bại, chọn `--no-ocr --no-stt` cho đợt `drive-all-fast-auto-20261219`.
Claude đọc trực tiếp caption và ảnh/thumbnail đã tải/check checksum; fallback Qwen
cũng nhận ảnh trực tiếp. Llama chỉ dùng khi không có ảnh ready. Đây là thay đổi
policy tốc độ theo yêu cầu người dùng, không phải đã đánh giá chất lượng ngang
luồng có OCR/transcript. API cap đợt này là **1.785 attempts**, tương ứng tối đa
một lần/bài hợp lệ, thay mức mặc định 10. Không auto-topup, không retry API vô hạn.
Khi quota hết hoặc lỗi cấu hình/kết nối, local xử lý phần còn lại.

Run dùng raw snapshot của 7 run đã xác minh/tải từ Drive trong
`data/annotations/drive-all-auto-20261219/imports/*/source-content.jsonl`;
không đọc lại nguồn đang biến đổi giữa chừng. Tổng snapshot 1.834 records,
1.819 bài nguồn duy nhất: 1.785 TikTok hợp lệ và 34 Facebook thiếu metadata bị
quarantine. File raw/cache ban đầu giữ nguyên. Container nền đang chạy là
`kol-annotation-drive-fast-20261219`, kết quả/tiến độ ở
`data/annotations/drive-all-fast-auto-20261219/`.

`scripts/watch-annotation-run.ps1` đang theo dõi container chính bằng process host
ẩn, chờ đợt đầu kết thúc rồi tự chạy resume tối đa hai lượt nếu còn lỗi xử lý.
Giữ nguyên input/policy/cap/fingerprint, không gọi lại request API đã reserve và
không xóa lock đang tồn tại. Chỉ bỏ qua các proposal đã hoàn tất, không biến trạng
thái model không chắc chắn thành nhãn giả. Trạng thái watcher tại
`.local/annotation-recovery-20261219.json`, log `.out.log`/`.err.log` cùng prefix.
Máy/Docker cần hoạt động; watcher không phải service tự cài vào Windows startup.

**Chống đầy ổ (19/12):** watcher kiểm tra dung lượng ổ chứa repo mỗi 15 giây.
Nếu dưới **2 GiB**, pause đúng container gán nhãn; đạt **2,5 GiB** mới tiếp tục.
Chỉ unpause nếu chính watcher đã pause, không tự mở lại container do người dùng
pause. Cơ chế này cũng theo dõi các container recovery, không xóa raw/media/nhãn.
Đây là ngưỡng điều tiết theo polling, không phải quota filesystem cứng cho các
chương trình khác. Status ghi disk_free_bytes/pause_below_bytes/resume_at_bytes.
Guard là process host; nếu watcher/máy dừng thì guard không tiếp tục hoạt động.

Launcher chạy container một lần `dataset-annotator` trong profile `tools`, dùng
cùng raw/media mount, cấu hình STT/Drive và AI service Docker. Nó không tự khởi động
toàn stack hoặc thêm process model. Sau khi cập nhật code, build/recreate `ai-v2`
theo quy trình vận hành; giữ volume/model/checkpoint và các dịch vụ bình luận đang tắt.
Container annotator đọc source hiện tại qua mount read-only; image cần có dependencies
Drive/media như image app hiện hành. Container giữ shared media lock trong batch để
retention không xóa video đang dùng. Không có job hoặc nhãn mới trong PostgreSQL.

Launcher mặc định lấy metadata run `tiktok-3-12-5-18`, lập kế hoạch 10 bài,
giới hạn Claude 10 HTTP attempts **cho toàn đợt, kể cả resume**, không phải mỗi ngày.
Đây là budget riêng của dataset, không sử dụng quota/budget bình luận.

```powershell
# Chỉ tải metadata Drive và lập kế hoạch; không tải media/gọi OCR/STT/model:
.\scripts\annotate-drive.ps1 -Output data/annotations/drive-plan-01

# Xử lý thật tối đa 10 bài mới; có thể tiêu quota Claude và Groq STT:
.\scripts\annotate-drive.ps1 -Execute -Output data/annotations/drive-labels-01

# Tiếp tục cùng đợt, giữ nguyên provider, nguồn, STT/OCR và request cap:
.\scripts\annotate-drive.ps1 -Execute -Resume -Output data/annotations/drive-labels-01

# Chỉ dùng local; STT vẫn là Groq nếu không truyền -NoStt:
.\scripts\annotate-drive.ps1 -Execute -Provider local -NoStt `
  -Output data/annotations/local-labels-01
```

`-SourceRun @('run-a','run-b')` chọn nhiều run Drive. Mỗi snapshot metadata giới hạn
50 MB như Drive importer hiện có. Dataset kiểm tra lại toàn bộ raw snapshot; report
của importer riêng chỉ khảo sát tối đa 10.000 bài hợp lệ/run. Số bài dataset xem ở
plan/manifest của annotator. `-Limit` chỉ giới hạn số bài mới xử lý trong
mỗi invocation; `-MaxApiRequests` là cap toàn đợt. Dùng output mới khi đổi cấu hình.
Output dry-run và output xử lý thật phải là hai thư mục khác nhau.

Drive dùng `.local/drive-auth/google-drive.json` của main, refresh token riêng như
reader hiện có. Launcher mount read-only `.env.claude` đã có ở tool ngoài repo, không
copy/in key hoặc sửa tool. Dùng `-ClaudeEnvFile` khi đường dẫn khác; chuẩn bị cấu hình
Drive Docker bằng `scripts/prepare_docker.py` theo README nếu chưa có.
Không dùng credential hay scheduler bình luận. `-ClaudeEnvFile .env.annotation`
là lựa chọn nếu người vận hành đã chuẩn bị credential riêng.

Muốn kiểm tra hoàn toàn offline bằng cache crawler, dùng CLI trực tiếp:

```powershell
.\.venv\Scripts\python.exe -m kol.dataset_annotation `
  --raw-input 'D:/Data/Project/tool/crawl-data-for-se363/.cache/drive/tiktok-3-12-5-18/content.jsonl' `
  --output data/annotations/cache-plan-01
```

`--input` nhận PreparationRequest V2; `--raw-input` nhận schema crawler. Có thể lặp
các tham số này. Không đưa dữ liệu vào `kol.replay` V1. Bài trùng source ID cùng
revision được bỏ trùng xuyên run; nếu hai revision xung đột, bài đó không được gán
nhãn cho đến khi chọn một revision rõ ràng. Thiếu metadata hợp đồng vào quarantine,
không tự điền creator/ngày đăng. Raw snapshot vẫn giữ nguyên.

## Tiến độ và đầu ra

- `state.sqlite3`: checkpoint chuẩn bị dữ liệu, reservation API, proposal và lỗi.
  Reservation commit trước HTTP. Sau crash không tự gọi lại API có thể đã tính phí;
  lần tiếp theo dùng local cho bài chưa có proposal và ghi lý do rõ ràng.
- `proposals.jsonl`: request sau chuẩn bị, nhãn, evidence, model thực dùng,
  requested/reported model Claude, usage provider báo, fallback và nguồn thiếu.
  Mọi nhãn có `label_origin=llm_proposal`, `review_status=pending`.
  Với `--automatic`, review_status là not_requested; `labels.jsonl` được cập nhật
  sau mỗi bài cùng proposals.jsonl và manifest.json để xem tiến độ.
- `errors.jsonl`, `quarantine.json`: lỗi xử lý và vị trí metadata không hợp lệ.
  Không ghi body lỗi API hoặc credential. Proposal hoàn tất rồi không bị gọi lại.
- `taxonomy.json`, `manifest.json`: cây, checksum, số proposal/lỗi và số API attempts
  đã reserve, bao gồm attempt có thể chưa tới provider. Không ước lượng tiền từ cap.
- `imports/`: snapshot raw metadata Drive, report và provenance của importer hiện có.

Chỉ một process được ghi một output. Nếu process bị kill làm còn `annotation.lock`,
kiểm tra process đã dừng rồi gỡ đúng file lock trước khi resume; giữ database và
snapshot. Không chạy hai người/máy trên cùng output. Mỗi invocation mặc định 10 bài;
video có thể lớn tới giới hạn hiện hành của V2 (2 GB/media), cần theo dõi dung lượng.
Không có tự xóa dataset/media để giải phóng chỗ.

Checkpoint chuẩn bị giữ cả extraction failed. Resume dùng lại đúng checkpoint này;
muốn bổ sung transcript/OCR sau khi sửa provider cần đợt output mới, không tự sửa
đầu vào hoặc nhãn của đợt cũ.

Chưa có màn hình duyệt nhãn hoặc chức năng tự tạo train/dev/test. Chế độ automatic
không chờ người duyệt. Đánh giá chất lượng vẫn cần tập nhãn được người xác nhận,
khóa cây/split và xử lý cross-post; nhãn tự động không trở thành ground truth. Guard quote và
test mock xác nhận tính đúng kỹ thuật, không chứng minh nhãn đúng hoặc Qwen/Llama
có chất lượng tương đương Claude. Dataset có model/provenance từng bài để lọc và audit.

## Kiểm chứng

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_dataset_annotation.py tests/test_v2_pipeline.py tests/test_ollama_service.py tests/test_trained_classifier.py
```

Các test mock bao phủ quota/cap/resume/gián đoạn, identity/evidence, khóa output,
dedupe/quarantine, prepare-only và không observe taxonomy. Kết quả chạy thật và
giới hạn môi trường phải đọc trong `PROJECT_CONTEXT.md`.
