# Bộ điều phối học liên tục

**Lưu trữ checkpoint 24/12:** trước mỗi campaign, nếu ổ training còn dưới
12 GiB, Windows tự thử nén NTFS các object checkpoint có tên SHA-256 thuộc
run đã finished và xác nhận cleanup. Kiểm tra hash trước/sau nén, giữ nguyên
đường dẫn và dữ liệu, ghi audit sau từng file, dừng khi đạt 13 GiB
hoặc hết object/ngân sách. Chỉ tiếp tục khi thực tế còn ít nhất 12 GiB trống;
nếu thiếu vẫn báo `CampaignDiskSpaceError`. Không xóa checkpoint/raw/volume.

**Dataset continuation21/12:**010 từng bị chặn do duplicate conflict làm rơi1
mẫu train frozen. Đã sửa policy giữ mọi row cũ và quarantine bài nối mới, kiểm
dataset3312/142/141 +hierarchy projection đạt, resume010. [Chi tiết](48-frozen-dataset-continuation.md).

**Khôi phục mạng21/12,13:39:**010 từng bị lỗi DNS sau khi người dùng tắt mạng.
Đã kiểm DNS/HTTPS200 tới YouTube/Bee và resume đúng campaign có recovery audit,
giữ raw/identity/journal/budget. Hiện đang gán nhãn997 request từ999 raw; chưa
có model010. Không xóa journal hoặc tạo campaign khác để xử lý sự cố mạng.

**Thay đổi mới21/12:** model chính chuyển sang [PhoBERT trên Colab](46-phobert-switch.md),
giữ SVC làm baseline. Bootstrap train seed đã hoàn chỉnh trước khi resume010.
Đã sửa transport user OAuth và chạy bootstrap trên Tesla T4/CUDA, đang tải gói,
chưa có điểm PhoBERT mới. Phần lexical bên dưới mô tả các phiên bản trước.

**Snapshot21/12: đã tạm dừng theo yêu cầu người dùng để tắt máy.** Supervisor và
cycle010 stopped, không còn process công việc. [Bàn giao và resume](45-training-pause-handoff.md)
ghi raw555 bài đang dở, dataset2634/142/141 và lệnh chạy tiếp; không tự restart.

Theo yêu cầu học nhãn con, campaign lexical có seed mới sẽ thêm
[hierarchical sidecar](43-hierarchical-topic-training.md) sau broad train, giữ
registry model phân cấp riêng. Cycle cũ đang dở không bị đổi identity. Source query
ưu tiên child thiếu mẫu bằng train support; không dùng dev/test làm nhãn nguồn.

**Throughput mới:** [batch annotation](42-batched-annotation.md) dùng tối đa10
bài/request,1800 bài/lượt,12 creator với tối đa150 bài mới/creator mỗi lần chọn,
1800 HTTP/ngày và24 lượt/ngày. [Backfill creator cũ](44-deeper-creator-crawl.md)
thu nối tiếp, không dừng ở tổng150 bài/creator, và giữ bài chưa reserve khi hết quota. Cycle cũ
tiếp tục profile đã chốt; cycle mới nhận profile mới. Các con số200/60/4 bên dưới
là mốc thiết lập trước nâng cấp, không phải policy hiện hành.

**Policy mới nhất:** đã bỏ hẳn khoảng nghỉ giữa lượt theo yêu cầu người dùng.
`interval_seconds=0`; lượt kết thúc sẽ bắt đầu lượt mới ngay nếu còn ngân sách.
Migration600/3600→0 có audit, không tăng200 API/ngày hoặc4 lượt/ngày. Giới hạn
giữa từng request và guard ưu đãi vẫn giữ; hết budget vẫn phải chờ ngày mới.

**Cập nhật hiệu năng:** lượt001 đã hoàn tất, thêm39 mẫu train (1272/142/141),
dev micro0.635220/macro0.426172, tăng nhẹ so với baseline lexical0.633803/0.418436.
Test không đánh giá lại. Thời gian thực tế: tìm nguồn24s,cào386s,gán nhãn944s,
tạo dataset2s,train4s; cả lượt khoảng23 phút.178/200 reservations hôm nay.
Theo yêu cầu xử lý chậm, interval giảm60→10 phút, audit vào policy_history,
giữ mọi budget/cycle/model pointer. Supervisor restart hợp tác sau khi hết lượt;
không kill hoặc làm lại API. Dashboard có stage_seconds/ước tính gán nhãn từ log.

Đã mở rộng [nguồn đa nền tảng](41-multiplatform-training-sources.md) cho campaign
lexical mới; campaign cũ đang dở giữ nguồn đã chốt. TikTok/Facebook probe thật
thành công, Instagram đang cooldown sau lỗi metadata. Không tăng API/GPU budget.

Người dùng yêu cầu ngày20/12/2026 tiếp tục cào/train qua nhiều lượt và giao agent
chọn tiêu chí chất lượng. Chọn tăng dev micro-F1, đồng thời macro-F1 không giảm
so với ứng viên tốt nhất đang giữ. Không dùng một ngưỡng tùy ý để tuyên bố “tốt nhất”;
cần benchmark nhãn người/creator holdout độc lập trước khi kết luận chất lượng thực tế.

## Luồng đang triển khai

```text
Supervisor sống độc lập với chat
  → kiểm ngân sách ngày và thời gian chờ
  → campaign mới: chọn creator chưa dùng, cào metadata
  → API teacher có guard miễn phí và journal reservation
  → gộp nhãn đủ điều kiện vào dataset tích lũy; khóa mọi split cũ
  → train6 cấu hình từ/ký tự trên CPU, chỉ xét dev
  → giữ pointer model tốt hơn nếu micro tăng và macro không giảm
  → tự lặp ngay nếu còn ngân sách, kể cả lượt trước không tăng điểm
```

Seed lần đầu: `autolearn/kol-autolearn-20261220/round-02` với1233/142/141 mẫu.
Best ban đầu: `improvements/lexical-v1-20261220`, dev micro0.633803/macro0.418436.
Mỗi campaign một vòng. Mẫu/dataset mới hợp lệ tiếp tục được tích lũy dù model chưa
tăng điểm; model best không bị ghi đè. Bỏ creator đã dùng ở mọi campaign local,
tìm tối đa8 video/query, thêm suffix query theo lượt để mở pool nguồn. Query là
gợi ý nguồn, không dùng làm nhãn. Không tải video/ảnh/STT/OCR, không bật comments.

Các lượt tự động có `--dev-only`, **không đánh giá test**. Model cũ và file nhãn
không bị sửa; nhãn AI vẫn proposal/weak supervision. Chỉ một nhóm phương pháp
từ/ký tự đang được tự train; chưa có tìm kiếm kiến trúc không giới hạn hoặc tự sửa
code. GPU tắt trong policy hiện tại vì nhánh CPU đã tốt hơn PhoBERT trên benchmark
cũ và không cần lặp lại full fine-tuning thất bại.

## Hạn mức và điều kiện chờ

- Tối đa200 reservation teacher/ngày theo giờ Việt Nam, tính cả journal các
  campaign cũ trên máy; mỗi lượt tối đa60 bài/request, tối đa4 lượt/ngày.
- Chỉ một supervisor/campaign tại một thời điểm, có OS lock. Không chạy thêm các
  campaign thủ công song song để dùng chung quota ngoài bộ điều phối.
- Không có khoảng nghỉ cố định giữa lượt. Hết ngân sách chờ00:00 ngày tiếp theo,
  không tạo campaign mới để reset hạn mức. Một campaign vẫn có timeout12 giờ.
- Kiểm ưu đãi trước từng HTTP teacher, usage sau call; không có paid fallback.
  Mốc ưu đãi hiện có là hết25/12/2026 giờ Việt Nam. Hết ưu đãi chuyển
  blocked_free_offer_expired; không tự tiêu số dư để chạy tiếp.
- Lỗi auth/quota/usage/phí/schema/disk cần kiểm tra: giữ artifact và state
  needs_attention, không tạo lượt mới để vượt lỗi. Supervisor vẫn còn sống để
  dashboard hiển thị trạng thái. Đây là chặn có chủ đích, không phải train đang chạy.

Không bảo đảm mỗi vòng đều tăng điểm hoặc đạt tối ưu toàn cục. Nhiều lượt xét cùng
dev có thể overfit dev. Không dùng test cũ để thay đổi cấu hình theo từng lượt.

## Chạy và theo dõi

```powershell
.\scripts\continual-training.ps1 -Action run -Detached
.\scripts\continual-training.ps1 -Action status
.\scripts\continual-training.ps1 -Action stop
.\scripts\training-dashboard.ps1 -Open
```

Source `kol.continual_training`, entry/launcher `scripts/continual-training.*`.
State/log tại `%LOCALAPPDATA%/kol-phobert/continual/main/`. Campaign mới nằm dưới
`autolearn/kol-continuous-YYYYMMDD-NNN/`; mỗi vòng có `lexical/`, metrics và log.
`seed_round`, `best_metrics`, `best_checkpoint` nằm trong supervisor state để
resume/rollback. Không tự triển khai model vào hệ thống sản phẩm.

Máy phải bật/có mạng. Đóng chat không dừng process. Tắt/reboot máy thì process
dừng; chưa cài Windows startup task. Chạy lại launcher dùng state/journal cũ,
không xóa reservation. Nếu campaign cũ còn process, rejoin thay vì spawn trùng.
Lệnh stop gửi yêu cầu hợp tác cho campaign; HTTP đang chạy phải trả về/timeout.
Không kill PID lịch sử vì Windows có thể tái sử dụng.

Dashboard8767 tự theo campaign active, thêm panel “Điều phối học liên tục” với
trạng thái, API hôm nay, lượt kế tiếp, nhịp chạy và best dev. Campaign kết thúc
trong khi supervisor chờ không có nghĩa bộ điều phối đã tắt. API dashboard không
trả path model/credential. Service vẫn chỉ bind127.0.0.1.

## Kiểm chứng ban đầu20/12

Đã plan kiểm seed/method/quota, đọc118 reservations hôm nay và cấp cap60 cho lượt
`kol-continuous-20261220-001`. Supervisor khởi chạy PID15016 (chỉ là lịch sử,
luôn kiểm process thật), stage campaign_running/crawling,6 creator mới, đã có
raw thật; chưa có kết quả model lượt này tại mốc bàn giao.
Tests gồm daily budget/giờ VN, giữ best khi không tăng nhưng vẫn tích lũy dataset,
chờ ngân sách/ưu đãi, campaign lexical+Colab E2E, dev-only và dashboard active.
374 main tests passed/56 skipped,27 targeted passed,2 numeric E2E passed;
Ruff/JS syntax/PS parse và HTTP/API/dashboard render thật đạt.
