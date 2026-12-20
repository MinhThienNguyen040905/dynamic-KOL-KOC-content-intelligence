# Cải thiện PhoBERT sau vòng train không tăng điểm

Ngày 20/12/2026, người dùng yêu cầu tiếp tục cải thiện model. Campaign đầu thu58 bài,
thêm53 mẫu train, nhưng fine-tune toàn encoder không vượt checkpoint V2:
dev micro-F1=0.604982, test=0.513889. Loss train giảm trong khi dev xấu đi.

## Thí nghiệm có giới hạn

`kol.phobert_refit` giữ nguyên encoder V2, trích đặc trưng một lần trên GPU rồi
so sánh sáu head: logistic regression/LinearSVC × C={0.001,0.01,0.1}.
Class weight căn bậc hai, chặn5; chuẩn hóa chỉ từ train. Với từng nhãn, ngưỡng
decision score học từ dự đoán out-of-fold của train (3 fold phân tầng, tự giảm nếu
thiếu positive). Mean/std của mỗi fold chỉ dùng phần train của fold đó.
Không hiệu chỉnh ngưỡng của head mới bằng nhãn dev/test.

Chỉ nhận ứng viên tăng dev micro-F1 và không giảm macro-F1 so với ứng viên tốt nhất
đang giữ. Giữ baseline như một ứng viên. Test chỉ đánh giá sau khi chọn xong sáu
cấu hình; không dùng test để đổi siêu tham số. Tập1190/142/141 giữ nguyên; không
cào thêm, không gọi teacher trong thí nghiệm này. Nhãn vẫn là AI weak supervision.

Offset ngưỡng được gộp vào bias, xuất affine head với sigmoid threshold0.5.
Các score sigmoid này **chưa được hiệu chuẩn thành xác suất**. Checkpoint gồm full
encoder/head/norm/tokenizer/config, chưa tự triển khai. `best_epoch=0` là trường
tương thích controller; đây là refit head, không phải huấn luyện thêm encoder.

## Vị trí và vận hành

- Source: `projects/kol_content_intelligence/src/kol/phobert_refit.py`.
- Bundle builder nhận `experiment={"method":"frozen-v2-regularized-oof-head-v1"}`;
  worker kiểm đúng method trước khi chọn module. Bundle/notebook cũ không ghi đè.
- Bundle riêng: `%LOCALAPPDATA%/kol-phobert/improvements/refit-v1-20261220/bundle/`.
- Lượt thật: `phobert-refit-v1-20261220`, root
  `%LOCALAPPDATA%/kol-phobert/automated-runs/phobert-refit-v1-20261220/`.
- Controller đã hoàn thành, GPU T4 đã giải phóng (`cleanup_confirmed=true`). Xem `run.json`,
  `artifacts/history.json`, `artifacts/metrics.json` để biết kết quả thực tế.
- Controller tải/kiểm hash trước khi xóa đúng runtime do lượt tạo.
- Campaign tự cào hiện vẫn dùng full fine-tuning và dừng khi dev không tăng;
  refit là thí nghiệm riêng, chưa được tự ghép làm fallback mọi campaign.

```powershell
.\scripts\train-colab.ps1 -Action status -RunName phobert-refit-v1-20261220
```

Test số học cần venv training có numpy/scikit-learn; main runtime không cài các
dependency đó. Test kiểm affine decisions, OOF thiếu positive và guard macro-F1;
test builder kiểm cả bundle thường/refit qua controller. Test không chứng minh
chất lượng model thật; cần kết quả lượt Colab.

Kiểm tra local ngày20/12: **356 passed/55 skipped** trong main suite,
**5 numeric/E2E tests passed** riêng trong venv training; Ruff/format liên quan đạt.
Các test PostgreSQL/dịch vụ cần runtime thật vẫn skip, không có thay đổi DB.

## Kết quả thật và thí nghiệm phối hợp

Sáu head riêng không vượt baseline trên dev. Lượt Colab giữ V2, dev micro0.604982,
test0.513889; checkpoint đã nhận đủ và GPU đã xóa. Bản bundle của lượt này có
trường `threshold_fit_split=train-OOF` trong metrics ngay cả khi baseline được giữ;
đó là metadata không chính xác: baseline vẫn chọn ngưỡng trên dev. Source đã sửa
điều kiện này; không sửa ngầm bundle/metrics đã lưu.

Thêm `kol.phobert_blend`: tái sử dụng features/encoder của lượt hoàn thành, kiểm
dataset identity/encoder SHA/provenance, chạy CPU không cần cấp thêm GPU.
Phối hợp logit baseline và mỗi head với tỉ lệ head mới {0.25,0.5,0.75,1.0}, tổng24
ứng viên. Chuyển norm bằng biến đổi affine giữ nguyên logits baseline. Chọn một
ngưỡng toàn cục trên dev theo grid0.2–0.9 của trainer cũ; đây là bước khác với
ngưỡng từng nhãn train-OOF của thí nghiệm trước. Test đánh giá một lần sau vòng24.

| Model | Dev micro | Dev macro | Test micro | Test macro |
| --- | ---: | ---: | ---: | ---: |
| V2 | 0.604982 | 0.348230 | 0.513889 | 0.365985 |
| Logistic C0.001, phối hợp0.5 | 0.608108 | 0.378449 | 0.498403 | 0.352658 |

Ứng viên thắng theo dev đã xuất riêng, **không phải model tốt hơn đã xác nhận**:
test giảm. Không triển khai/ghi đè V2. Artifact ở
`%LOCALAPPDATA%/kol-phobert/improvements/blend-v1-20261220/`, gồm metrics/history,
run-config và best-model. Test được xem sau hai thí nghiệm nối tiếp, không còn là
đánh giá hoàn toàn độc lập cho các quyết định nghiên cứu sau này. Không tiếp tục
tăng số cấu hình nhằm đuổi theo điểm test.

Hướng tiếp theo là kiểm tra chất lượng nhãn và bổ sung dữ liệu có độ phủ/nguồn độc
lập. Train mở rộng chỉ thêm53 mẫu; nhiều lớp rất ít mẫu. Dev/test hiện nhỏ, nhãn AI,
không có creator holdout; test còn thiếu một số lớp. Giữ split cũ để so sánh lịch
sử; nếu tạo benchmark nhãn người/creator holdout phải version riêng.

Chạy lại thí nghiệm CPU cần output mới, không ghi đè output hoàn tất:

```powershell
$trainingRoot = Join-Path $env:LOCALAPPDATA 'kol-phobert'
$env:PYTHONPATH = Join-Path (Get-Location) 'projects/kol_content_intelligence/src'
& "$trainingRoot/venv/Scripts/python.exe" -m kol.phobert_blend `
  --features "$trainingRoot/automated-runs/phobert-refit-v1-20261220/artifacts/features.npz" `
  --dataset "$trainingRoot/autolearn/kol-autolearn-20261220/round-01/dataset" `
  --checkpoint "$trainingRoot/checkpoints/phobert-broad-v2-tail2-20261219" `
  --encoder-checkpoint "$trainingRoot/automated-runs/phobert-refit-v1-20261220/artifacts/best-model" `
  --output "$trainingRoot/improvements/TEN_THI_NGHIEM_MOI"
```
