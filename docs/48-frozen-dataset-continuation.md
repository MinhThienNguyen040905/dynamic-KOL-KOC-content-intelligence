# Giữ nguyên replay và tập đánh giá khi thêm dữ liệu

Ngày21/12/2026,010 hoàn tất gán nhãn997 input (970 proposal/27 lỗi,149 HTTP),
lọc sơ bộ795 proposal trước khi tạo dataset. Dataset3311/142/141 bị chặn bởi
assert_locked vì thiếu1 mẫu train cũ; dev/test không đổi. Không phải lỗi mạng
hoặc Colab ở bước này.

## Nguyên nhân và sửa đổi

Code cũ dựng lại graph duplicate trên toàn bộ annotation. Khi bài mới nối vào
nhóm có nhãn xung đột, chính sách loại cả nhóm làm mất representative đã khóa.
Lọc trước theo representative không bao phủ toàn bộ các liên kết bắc cầu.

Build continuation mới dùng `continue_rows` và policy
`frozen-replay-new-duplicates-quarantined-v2`:

- Kiểm source/nhãn của từng representative frozen vẫn khớp canonical annotation.
- Giữ nguyên toàn bộ row cũ, gồm text, label, split, provenance và group_members.
- Bài mới nối vào frozen group bị loại khỏi dataset mới; ghi lý do/conflict và
  các key liên quan trong continuation-exclusions.jsonl. Bridge giữa các split
  cũ không được làm gộp/đổi split; bài nối mới bị quarantine.
- Nhóm mới không có frozen anchor tiếp tục dedup và bỏ nhãn xung đột; chỉ thêm
  vào train. Không thêm dữ liệu mới vào dev/test.

Raw và proposal vẫn được giữ để duyệt; nhãn API không tự thành ground truth.
Không khẳng định nhãn frozen luôn đúng: đây là giữ phiên bản thí nghiệm, xung đột
cần được rà trong một dataset version riêng. Build đầu tiên không có previous
giữ chính sách chronological dedup cũ. Hàm split_rows cũ vẫn giữ hợp đồng.

assert_locked nay kiểm tất cả field có trong row cũ, không chỉ split/text_digest/
labels. Thay đổi thực sự ở source hoặc annotation cũ vẫn bị từ chối. Manifest
ghi continuation_policy và previous_dataset_digest; taxonomy không đổi.

## Khôi phục010 và kiểm chứng

Đã dựng riêng dataset-replay-v2 và kiểm toàn bộ2917 row seed009 khớp nguyên vẹn.
Dataset mới **3312 train/142 dev/141 test**, thêm678 train so với seed009.
Projection hierarchy từ cùng combined-labels kiểm tra đạt;15 bài xung đột với
frozen bị loại riêng. Đây là số mẫu sau dedup/lọc, không phải795 proposal đều
được dùng thành mẫu train độc lập.

Dataset lỗi được lưu nguyên ở
`%LOCALAPPDATA%/kol-phobert/autolearn/kol-continuous-20261220-010/round-01/dataset-before-replay-v2-20261221-162935/`.
Repaired dataset được đặt vào dataset sau kiểm tra, có audit
recovery-audits/dataset-replay-v2-*.json. Không xóa/ghi đè version lỗi để giấu
nguồn gốc. Raw, combined-labels, identity, created_at, api_cap1107 và teacher
journal997/970/27 giữ nguyên;27 request lỗi không được tự retry.

Đã resume010 để chuẩn bị bundle và train PhoBERT Colab. Bước labeling có thể
đọc/lọc proposal local khi resume; không đồng nghĩa đang gọi lại API. Đã kiểm
daily HTTP149 và journal không tăng trong bước đọc lại. Bootstrap repair-v2
đã xong/cleanup không bị train lại; SVC chỉ giữ baseline, chưa deploy model.

418 main tests passed/62 skipped,37 targeted passed; bao gồm nhãn mới xung đột
không làm rơi row frozen, bridge giữa split không gây leakage từ bài mới, source
cũ thay thật vẫn chặn, canonical projection và campaign E2E đạt. Ruff đạt.
Đây là kiểm đúng dữ liệu/pipeline, không chứng minh F1 model đã cải thiện.
