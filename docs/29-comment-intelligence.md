# Mở rộng phân tích comment qua API ngoài

**Tạm ngưng từ 17/12/2026 theo yêu cầu người dùng.** Cấu hình local
`COMMENTS_ENABLED=0`, hai DAG bình luận pause và hai service bình luận đã dừng.
Service thuộc profile Compose `comments`; dashboard ẩn điều hướng, nút và phần
bình luận của bài khi tính năng tắt. Code, dữ liệu, hàng đợi và credential được giữ lại.

Khi có yêu cầu bật lại, đặt `COMMENTS_ENABLED=1`, recreate API, khởi động
`docker compose --profile comments up -d comment-collector comment-worker` và
unpause hai DAG. Kiểm tra hàng đợi và request chưa xác định kết quả trước khi tiếp tục.

## Cấu hình hiện hành từ 17/12/2026

- Mỗi lượt lấy tối đa 100 bình luận TikTok cấp đầu theo thứ tự nguồn. Collector dùng cursor của nguồn, loại ID trùng, dừng khi hết dữ liệu, cursor lặp hoặc đạt 10 trang. Báo cáo mới có số trang, checksum từng trang và lý do dừng. Mẫu trước migration 011 giữ giới hạn cũ.
- Claude tối đa 10 HTTP attempts/ngày UTC+7. Nếu hết cap, nhận HTTP 402/429 hoặc thiếu key, lô tiếp tục qua Groq. Điền `GROQ_API_KEY` trong `.env.comments`; `COMMENT_GROQ_MODEL` mặc định `llama-3.3-70b-versatile`, `COMMENT_GROQ_DAILY_CAP` mặc định 10. Worker đọc lại file ở mỗi vòng. Thiếu key hoặc đặt cap Groq bằng 0 sẽ bỏ qua Groq.
- Khi Groq hết quota, Ollama xử lý từng lô nếu tại thời điểm nhận việc không có job bài/video queued/running. Job bài mới đến sau khi một lô local đã bắt đầu có thể phải chờ lô đó. Groq 429 có thời gian chờ ngắn thì chờ theo Retry-After; khi không có giá trị dùng 60 giây. Lỗi cấu trúc, xác thực, timeout được lưu để kiểm tra. Mỗi lần thử có bản ghi provider riêng; quota external vẫn tính các lần lỗi.
- Kết quả cùng comment/revision và cùng ngữ cảnh có thể dùng lại giữa các mẫu, kể cả khi vị trí hoặc nhóm batch đổi. Kết quả lưu model/fingerprint thực hiện; mỗi lô tối đa 5. Trang bình luận hiển thị số đã thu, chưa xử lý, đề xuất theo trạng thái và ngân sách.
- Lịch dispatch 5 phút và khoảng nghỉ lấy mẫu 6 giờ/bài tiếp tục áp dụng.

## Thiết kế và kiểm chứng ban đầu ngày 16/12/2026

Ngày 16/12/2026, người dùng yêu cầu triển khai nhánh comment riêng, dùng gateway
Claude đã cấu hình cho tool crawler, tối đa **20 comment/bài/lượt** và **10 HTTP
attempts/ngày**. Đây là phạm vi bổ sung của người dùng, chưa phải giảng viên duyệt.
AI local tiếp tục chỉ phân loại bài/video; nhánh mới không gọi Ollama.

## Mục tiêu và đầu ra

Phân biệt “creator đăng gì” với “người tham gia thảo luận khen/chê điều gì”.
Kết quả từng comment gồm trạng thái analyzed/needs_review/insufficient_information
và tối đa 4 ý kiến: đối tượng (sản phẩm/creator/nội dung/khác/chưa rõ), khía cạnh,
sắc thái (positive/negative/neutral/mixed/unknown), trích đoạn nguyên văn.

Một câu có thể khen sản phẩm nhưng chê nội dung quảng cáo. Không gộp thành điểm
uy tín creator, không suy mua hàng thật, nhân khẩu học hoặc toàn bộ khán giả.
Không thêm intent/emotion/recommendation trong lần mở rộng này.

Kết quả là `llm_proposal`, `review_status=pending`. Quote khớp nguồn chỉ xác nhận
tham chiếu, không chứng minh ngữ nghĩa/đối tượng đúng. Chưa có workflow người duyệt
hoàn chỉnh, dataset nhãn chuẩn hoặc F1 cho comment. Không dùng nhãn này làm ground truth.

## Luồng riêng

```text
Airflow comment schedule → PostgreSQL comment collection queue
    → comment-collector (browser TikTok, không tải video)
    → sample/observations theo collection + comment ID + revision
    → comment-worker (batch tối đa 5 comment)
    → gateway Messages-compatible → guard JSON/ref/quote
    → comment jobs/results + API + trang /comments
```

Nhánh comment dùng queue PostgreSQL riêng; không đưa comment vào event content V2
hoặc topic/checkpoint V1. Không tạo job phân loại lại bài/video để xử lý comment.
Lỗi nguồn/API/quota chỉ tác động nhánh comment, không thay status/profile bài gốc.
Worker API và browser worker riêng tiến trình; browser vẫn dùng CPU/RAM local,
nhưng không tranh slot inference Ollama. Chưa benchmark tài nguyên khi tải lớn.

## Thu thập và lấy mẫu

- Hiện hỗ trợ **TikTok**, từ URL bài đã nhập vào canonical, không nhận URL tùy ý.
- Browser session bình thường đọc metadata, mở vùng comment và đọc phản hồi
  comment cho đúng video. Nếu cần chỉ thử một request same-origin trang web.
- Không giải CAPTCHA, giả chữ ký truy cập, lấy cookie từ browser người dùng hoặc
  tự đăng nhập. Cookie tùy chọn do người vận hành chuẩn bị vẫn phải nằm dưới
  `/data/collector-auth`.
- Chỉ lấy trang đầu, comment gốc theo thứ tự nền tảng cung cấp. Không tuyên bố
  newest, ngẫu nhiên hoặc thu đủ. Chưa lấy replies và chưa có comment cha để gửi model.
- Tối đa 20 comment mỗi bài trong một lượt; chống trùng theo native comment ID,
  không gộp hai người viết cùng một câu. Giữ text nguồn, ID, thời điểm nguồn nếu
  có, observed_at, likes nếu có và hash revision. Không bịa timestamp thiếu.
- Không lưu author username/avatar/profile ID. `is_creator` chưa xác định giữ null.
  Giữ hash response và các trường nguồn cần thiết; không lưu toàn response có
  metadata cá nhân/credential. Cookie/headers không vào sample hoặc artifact.
- Nguồn bị chặn/JSON không hợp lệ báo failed, không biến thành mẫu 0 comment.
  Chỉ response nguồn hợp lệ xác nhận danh sách rỗng mới là mẫu rỗng thành công.

Khoảng nghỉ là **6 giờ mỗi bài**, cả khi lỗi nguồn, để tránh retry dồn. Đây là
lịch lấy lại mẫu comment của bài đã biết, độc lập chu kỳ tìm bài mới của creator.
Manual thu trong cửa sổ này trả collection đã có. Source revision đổi làm mẫu cũ
stale và không đóng góp thống kê; lượt lấy mới vẫn tuân thủ khoảng nghỉ.

## Cấu hình, request và ngân sách

`COMMENTS_ENABLED=1` trong `.env` bật nhánh. Mẫu mặc định 0. Key riêng ở
`.env.comments` (gitignore/Dockerignore), chỉ mount read-only vào `comment-worker`.
`scripts/prepare_docker.py` tạo file từ mẫu khi thiếu, không ghi đè cấu hình có sẵn.

```dotenv
COMMENT_API_BASE_URL=https://1gw.gwai.cloud
COMMENT_API_MODEL=claude-sonnet-4-6
COMMENT_API_AUTH_MODE=x-api-key
COMMENT_API_USER_AGENT=curl/8.7.1
COMMENT_API_VERSION=2023-06-01
COMMENT_API_KEY=DIEN_KEY_LOCAL_KHONG_COMMIT
```

Credential dùng riêng cho comment; không mount vào AI local, không sửa cấu hình
Claude Code/IDE/OpenClaw. Trong triển khai local đã được người dùng cho phép tái
sử dụng key gateway của tool; không đọc/in toàn bộ file credential để chẩn đoán.

- API là Messages-compatible `POST /v1/messages`, HTTPS, không theo redirect.
- Một request xử lý cùng lúc đối tượng/khía cạnh/sắc thái; không gọi riêng từng tác vụ.
- Batch tối đa 5 comment, mỗi comment tối đa 4.000 ký tự; quá giới hạn báo lỗi,
  không cắt comment lấy nhãn từ phần đầu. Hiện batch có comment quá dài sẽ bị từ chối.
- Ngữ cảnh dùng text bài hiện có, tối đa 6.000 ký tự, ghi rõ excerpt và fingerprint
  của nguồn đầy đủ. Không gọi model local để tạo ngữ cảnh, không gửi video/ảnh/audio.
- Payload gửi ref `c0`…`c4`, text comment và ngữ cảnh; không gửi native IDs,
  creator ID, URL bài hay URI storage làm metadata. Text nguồn vẫn có thể chứa
  thông tin do người viết tự nêu; đây không phải bộ ẩn danh PII trong văn bản.
- Tối đa 4.096 output tokens, timeout 90 giây, không retry HTTP tự động.
- Prompt đặt post/comment là dữ liệu không đáng tin, không phải chỉ dẫn cho model.
- Output phải JSON đúng schema, trả đủ ref không trùng; quote phải là span có thật
  trong chính comment sau chuẩn hóa NFC/whitespace. Trả thiếu/cắt max_tokens/sai
  quote/tool-use bị ghi lỗi, không tận dụng JSON dở dang tạo nhãn.
- Nếu gateway có block thinking/redacted_thinking kèm JSON cuối, parser chỉ đọc
  text cuối và loại bỏ reasoning, không lưu hoặc hiển thị chain of thought. Parser
  policy có version riêng trong fingerprint; tool-use vẫn bị từ chối.
- Cache batch theo comment revisions, ngữ cảnh bài và fingerprint endpoint/model/
  auth-mode/prompt/schema/tham số; không có key trong fingerprint. Lịch sử giữ lại.

**10 attempts/ngày tính theo UTC+7**, khóa transaction và reservation commit
trước HTTP. Timeout, 403/429/5xx và request có thể đã tính phí vẫn chiếm lượt.
Hai worker song song cũng không vượt cap. Nếu crash sau reservation, kết quả
không rõ được ghi outcome_unknown, không tự gửi lại để tránh tính phí hai lần.
Đây là giới hạn số request, không phải giới hạn tiền hay bảo đảm provider tính phí.
Với batch 5, trần lý thuyết là 50 comment/ngày, thực tế ít hơn nếu batch nhỏ/lỗi.

Hết ngân sách: job chờ `budget_wait`, tự có thể được xử lý ngày sau nếu mẫu và
source revision vẫn hiện hành. Không fallback local. Lỗi provider/schema không
được retry vô hạn. Request kết quả lỗi được giữ để kiểm tra; mẫu mới/context mới
có thể tạo job mới trong quota. Model gateway tự khai báo được lưu riêng với
requested model, không tuyên bố xác minh backend thật.

Nút **Thử lại API** tạo job mới cho batch lỗi đang thuộc mẫu/revision hiện hành,
giữ job/attempt lỗi cũ. Mỗi lần vẫn cần reservation trong quota; bấm lại cùng job
cũ không tạo thêm bản sao khi items đã được chuyển. Kết quả retry thành công có
thể được cache cho mẫu giống hệt. Retry API không tự đổi DAG run đã failed thành
success: có thể clear/retry sensor trong Airflow để đọc lại tiến độ, không cào lại
bài hoặc gọi model chỉ vì chạy lại sensor. Cap chỉ áp dụng nhánh comment main;
tool annotation ngoài repo dùng chung key có lưu lượng riêng.

## Airflow và vận hành

- `kol_comments_schedule`: mỗi 5 phút dispatch tối đa 1 bài đến hạn từ bài đã được
  watch enabled thu vào main; dispatch idempotent theo Airflow run ID.
- `kol_comments_run`: sensor reschedule chờ source sample + external analysis.
- Bài/video vẫn do DAG collection và pipeline cũ xử lý độc lập.
- Source/API failed làm workflow comment failed. Budget_wait là chờ; timeout DAG
  tối đa 12 giờ không hủy queue/API task, vì quota có thể hết đến ngày sau.
- Hai DAG mặc định pause khi tạo. Khi bật, giữ monitor DAG unpaused để thấy tiến độ.

```powershell
docker compose up -d --no-build api comment-collector comment-worker
docker compose exec -T airflow-scheduler airflow dags unpause kol_comments_run
docker compose exec -T airflow-scheduler airflow dags unpause kol_comments_schedule
```

Chỉ chạy sau khi có image/migration mới. Migration **010_comment_intelligence.sql**
thêm bảng riêng collections/dispatches/items/jobs/attempts/workers. Không sửa 001–009
hoặc reset DB. Sau khi 010 đã áp dụng, giữ nguyên file này như các migration cũ.

Tắt nhánh bằng `COMMENTS_ENABLED=0` rồi recreate API và hai comment service;
pause DAG lịch để ngừng dispatch. Không xóa dữ liệu/history hoặc dùng key khác để
lách cap. Những request đang thực hiện có thể vẫn hoàn tất. Khi đổi model/prompt,
job đã pin giữ lịch sử; mẫu mới tạo job theo config mới, không tự trộn phiên bản.

## Giao diện, API và tổng hợp

Mở **Thảo luận từ comment** ở sidebar hoặc http://localhost:8000/comments.
Trang có chọn creator/person, quota hôm nay, tình trạng worker, số mẫu/phân tích/
review, nhóm đối tượng–khía cạnh–sắc thái và comment minh chứng. Link bài nguồn
mở TikTok; không có điểm tổng hợp “creator tốt/xấu”.

Thống kê lấy mẫu mới nhất mỗi bài, cùng source revision hiện hành. Mẫu mới failed/
pending không được dùng kết quả mẫu cũ để che chỗ thiếu. Mỗi comment tính tối đa
một lần trong một nhóm, có số bài riêng; các provider/prompt fingerprint tách nhóm.
Không cộng comment vào topic tree, total_contents hoặc phân bố bài/video.

API `/v2/comments`:

| Route | Công dụng |
| --- | --- |
| `GET /status` | Enabled, heartbeat/configured worker, cap và số attempts/ngày |
| `GET /profile?creator_key=...` | Profile comment, bài, nhóm và bằng chứng; hỗ trợ account/person |
| `POST /collections` | Enqueue một content_key đã có, có cooldown và nguồn hỗ trợ |
| `GET /collections/{id}` | Tiến độ sample/API, không trả credential/claim token |
| `POST /jobs/{id}/retry` | Thử lại có chủ đích batch failed hiện hành, giữ lịch sử và quota |
| `POST /dispatch` | Airflow giao bài đến hạn; có tác động thật khi enabled |

API local như phần còn lại của ứng dụng, không có auth để mở Internet tùy tiện.
Profile giới hạn 500 bài và 500 evidence, không phải báo cáo toàn lịch sử vô hạn.
Chưa có UI chỉnh prompt/budget, annotation review hoặc export dataset chuẩn.

## Kiểm chứng

```powershell
python -m pytest -q tests/test_comments.py
python scripts/check_streaming.py tests/test_comments.py tests/test_creator_profiles.py tests/test_v2_database.py
node scripts/check_comments.cjs
node scripts/check_dashboard.cjs
```

Test HTTP mock kiểm tra ref/quote/schema/truncation, credential không vào payload/
lỗi, không redirect/retry. PostgreSQL schema tạm kiểm tra budget đồng thời, crash,
cache, source revision, mẫu mới lỗi, pause watch và profile bài không đổi. DOM mock
kiểm tra safe text/link, quota, filter, enqueue và stale state. Bằng chứng nguồn
thật/API thật, số request và giới hạn của rollout được ghi riêng ở PROJECT_CONTEXT.md.

Tham khảo giao thức: [Messages API](https://platform.claude.com/docs/en/api/messages).
TikTok có [Research API cho comment](https://developers.tiktok.com/docs/en/research-api-specs-query-video-comments)
với quyền truy cập riêng; adapter browser hiện tại không giả định người dùng đã có
quyền Research API và không bảo đảm nguồn công khai luôn đọc được.
