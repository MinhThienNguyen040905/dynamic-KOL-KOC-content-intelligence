# Tạm dừng training và tiếp tục sau khi bật máy

**Cập nhật 22/12/2026, 06:25:** theo yêu cầu tiếp tục train, lỗi checksum taxonomy
đã được sửa dựa trên provenance của run và inventory đã commit. Kiểm ranking
local đạt; supervisor đã resume đúng011 với audit, giữ identity/journal/budget,
chọn12 creator và chuyển sang crawling. Dashboard8767 hoạt động. Chưa có epoch
mới của011. Xem mục mới nhất trong [context](PROJECT_CONTEXT.md).

## Bàn giao mới nhất — tối 21/12/2026

Người dùng yêu cầu tạm dừng để ngày mai tiếp tục. Đã chạy launcher `-Action stop`;
supervisor `stopped/stopped`, kiểm danh sách process chỉ còn dashboard local.
API Colab xác nhận cả hai runtime của lượt010 không còn, cleanup_confirmed=true.

- Lượt010 hoàn thành4 epoch, best epoch3; broad dev micro-F1 .628378 (baseline
  .604982), macro .385857. Child dev micro-F1 .354756, precision .503650,
  recall .273810; gate precision .5 đạt, 192/263 nhãn con đã học, 71 chưa đủ dữ
  liệu. Dev đối chiếu nhãn AI; chưa đánh giá test độc lập và chưa deploy.
- Dataset3312 train/142 dev/141 test. Lượt010 raw999, journal997 reservation,
  970 proposal/27 lỗi,149 HTTP. Kiểm đủ20 file inventory, 4314476236 byte,
  hash/size và artifact view đúng. Best model tại
  `%LOCALAPPDATA%/kol-phobert/autolearn/kol-continuous-20261220-010/round-01/training/artifacts/best-epoch-03`.
  Supervisor đã cập nhật seed_round/best_metrics/best_checkpoint đúng010.
- Lượt011 `kol-continuous-20261221-011` đã tạo campaign nhưng lỗi ValueError
  ngay `selecting_creators`, trước khi có coverage.json hoặc file crawl. Lỗi
  đã tái hiện bằng hàm read-only `target_child_queries([], registry, 11)`:
  `Source targeting taxonomy differs from hierarchy model`. Metrics PhoBERT
  mới không có taxonomy_checksum ở root hoặc hierarchy; run.json.dataset có
  checksum đúng draft-0.2. Cần sửa hợp đồng metadata dựa trên provenance đã
  kiểm chứng, giữ guard đối với taxonomy thật sự khác, kiểm unit và ranking
  local trước khi resume. Không tự sửa hash hoặc bỏ guard. Lượt011 còn
  needs_attention, supervisor đã stopped; chỉ chạy launcher sau khi sửa lỗi
  và khôi phục trạng thái cycle/campaign có audit, giữ identity và journal.
- Ngày mai dùng PhoBERT/Colab, policy 1800 HTTP/ngày,12 creator/lượt,
  150 bài mới/creator, batch10, không giới hạn tổng bài/creator. Không tự gọi
  API hoặc khởi động lại khi chỉ đọc bàn giao này. Sau khi sửa011, chạy
  `scripts/continual-training.ps1 -Action run -Detached` và xác nhận dashboard.

## Snapshot lịch sử 00:16 ngày 21/12/2026

Phần dưới ghi trạng thái CPU lexical cũ; dùng mục bàn giao mới nhất ở trên
cho lần resume kế tiếp.

Snapshot21/12/2026, khoảng00:16–00:17 giờ Việt Nam. Người dùng yêu cầu dừng để
tắt máy, tiếp tục phiên sau. Không tự khởi động lại khi chỉ đọc tài liệu này.

Đã chạy `scripts/continual-training.ps1 -Action stop`. Supervisor và cycle
`kol-continuous-20261220-010` đều `stopped`; kiểm tra process thật xác nhận không
còn supervisor/campaign/crawler/lexical/hierarchical training. Dashboard là dịch
vụ đọc local riêng, không tạo công việc; sẽ tắt cùng máy.

## Tiến độ đã lưu

- 001–009 đã kết thúc.010 dừng trong crawling, đã chọn12 creator, profile lấy thêm
150 bài mới/creator/lần và không giới hạn tổng bài của creator.
- 010 lưu555 dòng raw: creator00=149,01=2,02=122,03=149,04=23,05=110. Chưa cào
creator06–11; source-results mới ghi00–04 vì05 bị dừng giữa chừng. Có nguồn
partial_or_blocked, cần xem log nếu lần tiếp theo vẫn thiếu bài.
- 010 chưa gán nhãn: journal0 reservation.009 có249 bài reserve,229 proposal,
20 lỗi. Cả hai journal kiểm tra SQLite quick_check đều ok; không gọi API để kiểm.
- Dataset hoàn chỉnh mới nhất:2634 train/142 dev/141 test, ở
`%LOCALAPPDATA%/kol-phobert/autolearn/kol-continuous-20261220-009/round-01/dataset/`.
Các split cũ giữ nguyên; dữ liệu mới chỉ thêm train.
- Tổng2688 dòng raw trong `autolearn/*/round-*/raw/*/content.jsonl`; đây không
phải số bài unique toàn hệ thống hoặc số mẫu đã được đưa vào train.
- Best broad vẫn007: dev micro0.685714/macro0.438100. Registry hierarchy vẫn007,
154 child đã học/109 chưa đủ; child dev micro0.466368,precision0.536082.
Nhãn AI weak supervision, chưa có benchmark nhãn người; model chưa deploy.

## Trạng thái cần hiểu khi resume

`continual/main/state.json` giữ cycle010 stopped. `campaign.json` của010 ghi
needs_attention/RuntimeError vì cancellation ở crawling đi qua handler lỗi
hiện có. Không xem riêng dòng này là lỗi quota hoặc lý do xóa campaign.
Lần chạy launcher kế tiếp resume đúng010, dùng cùng identity, danh sách creator,
raw, journal và model pointer. Các file raw đã có được tái sử dụng; phần cào
dang dở có thể giữ số bài hiện có trong lượt này, rồi bổ sung ở lượt sau.
Không bảo đảm tiếp tục từ chính vị trí scroll/video đang xử lý khi dừng.

State chính ở `%LOCALAPPDATA%/kol-phobert/continual/main/`; toàn bộ artifact010
ở `%LOCALAPPDATA%/kol-phobert/autolearn/kol-continuous-20261220-010/`.
Best hierarchy registry ở `%LOCALAPPDATA%/kol-phobert/hierarchy/best.json`.
Không xóa stop.request/state/raw/teacher.sqlite3 để bắt đầu lại; launcher tự xử lý
stop flag. Không chỉnh api_cap/profile hoặc gọi lại các reservation đã có.

## Khi người dùng yêu cầu tiếp tục

Mở PowerShell tại repository rồi chạy:

```powershell
.\scripts\continual-training.ps1 -Action run -Detached
.\scripts\training-dashboard.ps1 -Open
.\scripts\continual-training.ps1 -Action status
```

Xem dashboard tại http://127.0.0.1:8767. Kiểm tra process/heartbeat thật sau khi
chạy. Nếu needs_attention kéo dài, đọc log cùng campaign thay vì tạo campaign
mới để né lỗi. Máy phải bật, có mạng; không cần giữ chat mở.

Giữ1800 HTTP/ngày, batch tối đa10, guard miễn phí/cost, không paid fallback.
Profile010 api_cap1107 đã chốt từ ngày20/12; không reset khi qua ngày. GPU đang
tắt trong policy, training hiện tại dùng lexical CPU và hierarchical sidecar;
không tự cấp Colab GPU khi resume. Ưu đãi API có mốc hết25/12 giờ Việt Nam,
guard hiện có phải tiếp tục được giữ.

Lần kiểm code gần nhất406 main passed/57 skipped. Lượt tạm dừng chỉ kiểm tra
process/state/artifact/journal và sửa tài liệu, không chạy lại toàn suite.
