# Bộ phân loại từ và ký tự cho văn bản ngắn

Ngày20/12/2026, sau hai lượt full fine-tuning PhoBERT không cải thiện, người dùng
yêu cầu tiếp tục tìm hướng tốt hơn. Đã chạy `kol.lexical_training` trên dataset
vòng2:1233 train/142 dev/141 test,16 nhãn chủ đề lớn, giữ split/nhãn có sẵn.

## Cách huấn luyện và kết quả

TF-IDF word1–2 gram hoặc word+char_wb3–5 gram; word tối đa40.000 feature,
char60.000, sublinear TF. Vocabulary/IDF chỉ fit train. Mỗi nhãn dùng LinearSVC,
class-weight căn bậc hai, chặn5, seed363. C={0.25,1,4}, tổng6 ứng viên. Không đưa
creator ID, timestamp hoặc split vào feature. Không gọi API/cào thêm/cấp GPU.

Chọn ngưỡng scalar trên dev theo grid trainer hiện có0.2–0.9. Chỉ nhận ứng viên
tăng dev micro và macro không thấp hơn V2; chọn micro cao nhất trong số đủ điều
kiện. Test đánh giá sau khi chọn xong6 cấu hình, không dùng để chọn C/ngưỡng.

| Model | Dev micro-F1 | Dev macro-F1 | Test micro-F1 | Test macro-F1 |
| --- | ---: | ---: | ---: | ---: |
| PhoBERT V2 | 0.604982 | 0.348230 | 0.513889 | 0.365985 |
| Word+char LinearSVC C0.25 | **0.633803** | **0.418436** | **0.549451** | **0.416625** |

Ứng viên mới tăng test micro khoảng3,56 điểm phần trăm. Đây là tăng agreement
với **nhãn AI hiện có**, chưa phải độ chính xác đã xác nhận bằng nhãn người.
Test đã được xem qua các thí nghiệm trước; không còn là benchmark hoàn toàn độc
lập cho toàn quá trình nghiên cứu. Dataset nhỏ, không có creator holdout, nhiều
lớp ít mẫu; education vẫn F1=0 trên test. Health/nature_pets thiếu support test.
Không tuyên bố mọi lớp đều tốt hơn hoặc PhoBERT đã cải thiện.

## Artifact và vận hành

Root: `%LOCALAPPDATA%/kol-phobert/improvements/lexical-v1-20261220/`.
`history.json` ghi6 ứng viên, `metrics.json` ghi kết quả cuối, `run-config.json`
ghi dataset/baseline SHA. `validation.json` ghi phiên bản dependency và xác nhận
nạp lại model cho đúng kết quả đã báo cáo. `provenance.json` bổ sung nguồn taxonomy
draft-0.2, file SHA và phạm vi ứng viên; không sửa nhãn/dataset cũ.

`best-model/` gồm vectorizer.joblib, head.npz, config.json, tổng khoảng2,48 MB.
Hàm `kol.lexical_training.predict(Path(checkpoint), texts)` kiểm hash rồi nạp
artifact local đáng tin cậy. Joblib cần cùng môi trường dependency; không nạp
artifact không rõ nguồn. Score sigmoid từ decision score chưa hiệu chuẩn xác suất.
72 bài dev sai/khác nhãn AI được lưu `dev-review.jsonl` để rà soát sau, không tự
sửa nhãn thành ground truth. Không xuất test error để dùng tinh chỉnh tiếp.

Đây là ứng viên độc lập, **chưa triển khai vào service** và chưa ghép thuật toán
này vào campaign cào tự động. Hai vòng cào/PhoBERT trước đó vẫn giữ kết quả riêng.
Thí nghiệm CPU này đã hoàn tất; không có job train nền của lượt này.
Dashboard tại http://127.0.0.1:8767 đã có bảng “Thí nghiệm cải thiện bổ sung”,
chỉ hiển thị các thí nghiệm có dataset digest thuộc campaign đang xem.

Chạy lại có chủ đích cần output mới; môi trường training có sklearn1.7.2,
numpy2.2.6,scipy1.15.3,joblib1.6.0. Không cài dependency training vào main runtime.

```powershell
$trainingRoot = Join-Path $env:LOCALAPPDATA 'kol-phobert'
$env:PYTHONPATH = Join-Path (Get-Location) 'projects/kol_content_intelligence/src'
& "$trainingRoot/venv/Scripts/python.exe" -m kol.lexical_training `
  --dataset "$trainingRoot/autolearn/kol-autolearn-20261220/round-02/dataset" `
  --baseline-metrics "$trainingRoot/autolearn/kol-autolearn-20261220/round-02/training/artifacts/metrics.json" `
  --output "$trainingRoot/improvements/lexical-TEN_THI_NGHIEM_MOI"
```

Kiểm chứng:366 main tests passed/56 skipped;1 E2E numeric test trong venv training
đạt (vocabulary train-only, test đánh giá một lần sau search, export/inference,
checksum).4 test dashboard đạt; HTTP/API thật, JS render kết quả và đổi tab kiểm
bằng DOM stub; JS syntax và Ruff đạt. Test functional không thay thế đánh giá AI.
