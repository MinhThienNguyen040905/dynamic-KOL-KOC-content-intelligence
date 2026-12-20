# Vòng tự động chọn creator, cào dữ liệu và train

Người dùng đã yêu cầu chạy qua nhiều campaign liên tục: dùng
[supervisor](40-continuous-learning.md). Campaign riêng vẫn là job hữu hạn;
supervisor tạo lượt mới theo quota, tích lũy dataset và train lexical trên CPU.

Thiết lập 20/12/2026 theo yêu cầu người dùng tự động hóa toàn bộ quá trình phát
triển model. Chạy riêng trên máy, không thuộc Airflow hoặc pipeline phục vụ bài.

## Luồng

```text
Đếm support nhãn của tập train hiện tại
  → ưu tiên các nhóm thiếu mẫu
  → tìm creator qua public YouTube search, lưu video/link làm bằng chứng
  → chọn creator khác nhau, ưu tiên phủ các nhóm thiếu
  → crawler lấy bài mới, giữ metadata/timestamp/provenance
  → kiểm schema, quarantine và bỏ content đã có
  → DeepSeek đề xuất nhãn từ đúng chữ dùng cho student
  → loại trùng/gần trùng với dataset cũ
  → tạo dataset version mới, replay dữ liệu cũ, khóa dev/test
  → tách từ và đóng bundle riêng
  → đợi lượt GPU cũ kết thúc rồi gọi controller Colab
  → nhận checkpoint/metrics, so sánh trên dev
  → giữ model ứng viên tốt hơn hoặc dừng; không tự deploy
```

Code: `kol/autotrain.py`, `scripts/autotrain.py`, `scripts/autotrain.ps1`.
`scripts/autotrain-source.py` chạy bằng Python của tool ngoài; không sửa tool.
`config/autotrain-topics.json` ánh xạ 16 nhóm sang query tìm kiếm, không phải nhãn
ground truth cho creator/bài. Có [controller GPU](35-automated-training.md).

## Phạm vi nguồn bản đầu

Nguồn tự tìm và cào đầu tiên là **YouTube public channel**. Chọn bằng creator ID,
URL kênh và video quan sát được, không bịa URL hoặc suy nhãn bài từ tên creator.
Loại một số nguồn tổ chức rõ ràng theo tên, nhưng **chưa xác minh độc lập mọi
tài khoản là KOL/KOC hay nguồn chất lượng cao**. Truy vấn chỉ là gợi ý để chọn pool;
DeepSeek vẫn phải phân loại từng bài và được quyền abstain.

Đây là vòng cải thiện **PhoBERT text-only, 16 nhóm lớn**. Crawler mới lấy metadata
(title/description/caption), không tải video/media, không tạo STT/OCR giả. Nguồn
thiếu creator/time bị quarantine. Bài ít chữ có thể không đủ thông tin. Không suy
đã hiểu toàn bộ video hoặc đã có dataset đa phương thức đầy đủ.

Kết quả teacher lưu `llm_proposal`, `automatic`, `not_requested`; chưa human ground
truth. Request teacher dùng chữ đã bỏ URL/@mention, loại ảnh/extractions; giữ
tham chiếu video nguồn để đúng schema, không gửi video bytes vào API.
Request gốc được giữ riêng trong proposal để audit. API không nhận creator ID/URL
làm đặc trưng vì adapter chỉ gửi text blocks. Không gọi comment hoặc mở rộng cây.

## Giới hạn mặc định

| Giới hạn | Giá trị |
| --- | --- |
| Vòng | Tối đa2; campaign mới dừng sau2 vòng liên tiếp dev không tăng; campaign cũ giữ policy trừ khi resume rõ ràng |
| Creator mỗi vòng | Tối đa 6, khác creator đã chọn trong campaign |
| Bài mỗi creator | Tối đa 10, metadata-only |
| Tổng bài mới | Trần 200; mặc định 2 × 6 × 10 nên tối đa 120 bài cào |
| DeepSeek HTTP attempts | Trần 200 toàn campaign, gồm lỗi/gián đoạn |
| Model teacher | Chỉ `bee-tok/deepseek-v4.1-flash-1214` |
| Chi phí teacher cho phép | Chỉ tiếp tục khi catalog báo giảm 100%, dừng nếu usage báo phí |
| GPU | T4/standard, một job tại một thời điểm |
| Training | Tối đa 8 epoch, 3 giờ/vòng; early stop3 theo dev |
| Thời gian campaign | Kiểm budget 12 giờ; request đang chạy có timeout riêng |
| Crawl | Tuần tự, 20s/request, 0 retry provider, 480s/source, không chờ mạng vô hạn |
| Dung lượng | Còn ít nhất 12 GiB trên ổ C trước mỗi vòng |

Ưu đãi Bee chặn từ 26/12/2026 giờ Việt Nam; trước từng request kiểm lại catalog.
Sau request kiểm usage gần nhất; usage có thể cập nhật trễ, không coi việc chưa có
record mới là bằng chứng giá miễn phí. Không tự chuyển model trả phí hoặc nạp tiền.
Hạn account là shared quota; gặp 402/429 thì dừng thay vì đổi key/xóa reservation.

## Chạy và quản lý

```powershell
# Xem kế hoạch, chưa gọi API/crawl/train:
.\scripts\autotrain.ps1 -Action plan

# Chạy nền toàn vòng:
.\scripts\autotrain.ps1 -Action run -Detached

# Trạng thái local: nguồn đã thu, reservation/proposal/error, round/stage:
.\scripts\autotrain.ps1 -Action status

# Yêu cầu dừng hợp tác:
.\scripts\autotrain.ps1 -Action stop
```

Campaign mặc định `kol-autolearn-20261220`; root:
`%LOCALAPPDATA%/kol-phobert/autolearn/kol-autolearn-20261220/`.
Đổi `-Campaign TEN_MOI` cho một campaign có chủ đích khác; không tạo nhiều campaign
đồng thời để tăng quota. Controller khóa OS trên cùng output và launcher kiểm PID.

```text
campaign.json / events.jsonl / campaign.out.log / campaign.err.log
teacher.sqlite3                 reservation trước HTTP; không tự gọi lại sau crash
best-candidate.json             chỉ ứng viên cải thiện trên dev, deployed=false
round-01/
  coverage.json                 thiếu mẫu theo nhãn train
  search-*.json                 evidence tìm kiếm công khai
  selected-creators.json
  raw/creator-*/content.jsonl    raw gốc, không ghi đè
  requests.jsonl                tập request cố định để resume
  labels.jsonl                  nhãn AI có guard và nguồn gốc
  accepted-ai-proposals.jsonl    phần đủ điều kiện tạo dataset, không human approval
  combined-labels.jsonl
  dataset/                      dataset version mới, dev/test cũ được khóa
  bundle/training.zip
  training/                     run.json, checkpoint, metrics từ Colab
```

Nếu stage mạng/quota/auth lỗi: campaign ghi needs_attention và giữ artifact. Chạy
lại cùng campaign dùng source selection/request set/dataset cũ, không chọn thêm
scope hoặc gọi lại request đã reserve. Child còn chạy được chờ thay vì spawn trùng;
caller xác minh artifact sau khi chờ, không coi PID thoát là đã có dữ liệu.

Dừng khi đang cào: dừng child của stage, giữ raw đã ghi. Khi đang train: gửi stop
cho controller Colab để sync/cleanup, không kill model rồi giả completed. Một API
đang chạy phải trả về/timeout trước khi stop có hiệu lực. Máy cần còn bật và có
mạng để điều phối/nhận checkpoint; đóng chat không dừng process nền.

## Tính đúng và đánh giá

- Replay toàn bộ train cũ, giữ nguyên content/text/label/split của mọi mẫu cũ.
  Mẫu mới chỉ vào train; bỏ mới trùng/gần trùng cũ để không làm thay nhãn/split cũ.
  Nếu validation không giữ được khóa thì dừng, không tự chia lại test.
- Bundle mới không ghi đè notebook/ZIP/checkpoint cũ. GPU warm-start từ V2 cố định
  và học trên train mở rộng; không tự dùng test để chọn cấu hình hoặc creator.
- Chọn checkpoint trong lượt bằng dev; chọn ứng viên campaign bằng dev micro-F1.
  Test cuối chỉ để báo cáo. Nhiều vòng xét dev vẫn có thể overfit dev; cần tập
  nhãn người độc lập và creator holdout để kết luận chất lượng thật.
- Model tốt hơn được ghi pointer local, chưa đưa vào predictor của ứng dụng.
- Không cho AI sinh/chạy shell code tùy ý: các tác vụ được lập trình và giới hạn;
  DeepSeek chỉ trả nhãn qua adapter/validator hiện có.

## Bằng chứng hiện tại

**Kết quả mới nhất:** vòng2 đã finished, tổng hai vòng118 raw/113 proposals/5 lỗi.
Dataset cuối1233/142/141; train3 epoch, best0, dev0.604982/test0.513889. Không tăng
V2, campaign finished/no_dev_improvement; artifact đã nhận đủ và cleanup runtime
đã xác nhận. Dashboard local vẫn chạy để xem [kết quả](38-training-dashboard.md).
Các mốc đang cào bên dưới là lịch sử.

**Cập nhật chạy tiếp ngày20/12:** người dùng yêu cầu sửa và chạy lại. Campaign cũ
được tiếp tục có audit bằng `-ResumeNoGain`, giữ nguyên identity/ledger/budget và
vòng1 đã hoàn tất. Đã chọn6 creator mới không trùng vòng1, đang cào metadata,
có raw content.jsonl mới. Đã sửa lỗi đọc JSON tên tiếng Việt trên Windows bằng
UTF-8 rõ ràng và test cp1252. Đọc status để xem stage mới nhất. Chưa có kết quả
training vòng2 tại mốc cập nhật.

Policy campaign mới là tối đa2 vòng liên tiếp không tăng dev mới dừng (vẫn trần2
vòng/campaign). Campaign cũ mặc định giữ policy1; chỉ đổi sang2 khi người dùng
chạy tiếp rõ ràng. Không tự khởi động lại campaign đã hết vòng/hết12 giờ hoặc dừng
vì lý do khác. Lệnh tiếp tục chỉ dùng một lần cho trạng thái finished/no-gain:

```powershell
.\scripts\autotrain.ps1 -Action run -Detached -ResumeNoGain
```

Nếu sau đó cần resume do lỗi mạng, dùng `run -Detached` thông thường. Không thêm
lại cờ ResumeNoGain khi state không còn finished/no-gain. Launcher kiểm command
line thay vì chỉ sự tồn tại PID, tránh nhầm PID cũ bị Windows tái sử dụng; OS lock
trong Python vẫn ngăn hai controller chạy trùng cùng campaign.

**Campaign đầu đã hoàn tất:** vòng1 thu58 bài, 56 classified/1 needs_review/1 lỗi,
thêm53 mẫu sau dedup; dataset train/dev/test1190/142/141. Training3 epoch không
vượt epoch0, dev micro-F1=0.604982/test=0.513889. Giữ checkpoint đầu vào, dừng
với no_dev_improvement, không chạy vòng2 hoặc đổi model phục vụ. Artifact đã nhận
về máy và cleanup_confirmed=true. Các mốc đang chạy dưới đây là lịch sử.

Đã kiểm nguồn công khai thật, chọn 6 creator có evidence và khởi chạy campaign nền.
Đã thu 58 bài mới và đang có proposal DeepSeek thật (classified/needs_review) trên C.
Preflight nhãn mới thật tạo dataset train/dev/test 1153/142/141, giữ mẫu cũ và
kiểm continuation V2 đạt. Đây là kiểm dữ liệu, không là kết quả model mới.
Đã sửa contract 19 view video bằng chứng minh payload teacher không đổi, giữ audit
trong `teacher.sqlite3.contract_repairs`; không gọi API lặp hoặc sửa raw.
355 tests passed/54 skipped tại mốc campaign; Ruff/format liên quan đạt. Campaign
đã kết thúc theo kết quả đầu mục; xem `campaign.json`, journal và controller từng vòng.
Tests gồm ranking/diversity, scope URL, khóa dataset, budget/reservation, ưu đãi hết
hạn, teacher text-only và một luồng end-to-end giả lập đủ các stage; mock không
chứng minh model tốt hoặc nguồn nào luôn cào được.

Người dùng yêu cầu tiếp tục cải thiện sau kết quả không tăng điểm. Đã mở thí nghiệm
[giữ encoder và refit head](37-phobert-head-refit.md) riêng, chưa đổi thuật toán
training mặc định của campaign này.
