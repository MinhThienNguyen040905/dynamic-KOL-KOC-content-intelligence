# Thử kết nối Colab bằng REST API

Đã thêm controller training riêng từ bundle đến checkpoint local:
[training tự động](35-automated-training.md). Trạng thái thực của lượt đầu nằm
trong context/run.json, không suy hoàn tất từ smoke test bên dưới.

Thiết lập 20/12/2026. Phục vụ **phát triển model độc lập** với runtime ứng dụng
và Airflow. Có OAuth, probe REST và thử chạy code nhỏ trên CPU qua Hosted MCP.
Chưa cấp phát GPU, thực thi notebook training hoặc tự động hóa toàn vòng train.

## Trạng thái

**Thử thực thi thật thành công:** tạo runtime CPU/standard riêng qua REST, mở
session và chạy Python qua Hosted MCP. `sum(i*i for i in range(10)) = 285`, Python
3.13.18/Linux. Runtime thử đã xóa; GET lại trả 404 xác nhận không còn tồn tại.
Bằng chứng `.local/colab-control/cpu-smoke-c4bc6177bf3248eb.json`, state passed.
Lượt đầu gặp JSONDecodeError vì execute_code trả SSE; đã sửa parser, thêm regression
và thử lại thành công. Runtime lượt đầu cũng đã xóa/xác nhận 404.
**16 tests liên quan passed**, Ruff/format đạt. Không dùng GPU, mount Drive, tải
dataset, train hoặc bật billing trong hai lượt thử.

Lệnh có tác động thực: tạo CPU runtime mới, chạy phép tính cố định, xóa đúng runtime
của lượt thử; không đụng runtime/notebook khác. Không chạy chỉ để đọc trạng thái:

```powershell
.\scripts\colab-control.ps1 -Command smoke
```

Code `kol/colab_smoke.py` giới hạn CPU/standard, có deadline cấp phát và timeout
request; ID runtime riêng, ghi report không có connection token. Nếu cleanup không
xác nhận runtime đã mất thì lệnh trả lỗi, cần kiểm tra theo runtime ID trong report.

**Hiện hành sau cấu hình project:** người dùng cung cấp `crawl-data-se363`.
Probe với quota project này trả HTTP 200 cho cả subscription/runtimes/runtimespecs,
`state=connected`, danh sách runtime rỗng. API báo T4/standard eligible=true, chưa
cấp phát GPU hoặc chạy code. Project được lưu ở `.local/colab-control/config.json`;
launcher tự đọc khi không truyền `-QuotaProject`. Token OAuth không thay đổi.
Kết quả mới nhất ở `.local/colab-control/probe.json`.

Lịch sử trước cấu hình project: `login-status.json` xác nhận
`authorized`; token DPAPI đã lưu và nạp được. Probe thật cả ba endpoint trả
HTTP 403 `SERVICE_DISABLED`. Metadata an toàn xác định service
`colaboratory.googleapis.com`, consumer project mặc định của OAuth client SDK
`764086051850`. Chưa truyền quota project riêng của người dùng. Cần chọn project
người dùng có quyền, bật Colab API trên project đó và probe với `-QuotaProject`.
Không bật API trên project SDK dùng chung; không đăng nhập lại chỉ để sửa lỗi này.
Chưa tạo runtime, kiểm tra GPU hoặc thực thi notebook.

Các mốc dưới đây là lịch sử thiết lập trước lần đăng nhập thành công:

- Môi trường riêng: `%LOCALAPPDATA%/kol-colab-control/venv`.
- OAuth client công khai lấy từ repo chính thức googlecolab/google-colab-cli,
  revision `8ba63ff1702dc15a7ac47bf68d187ca826f1d9b7`.
  Nguồn/hash lưu `.local/colab-control/client-source.json`.
- Bốn test local đạt: bỏ connection token khỏi báo cáo, chặn URL/phép ghi,
  không lộ body lỗi provider, mã hóa/giải mã token bằng Windows DPAPI.
- Người dùng đã hoàn tất màn hình Google nhưng form local báo lỗi chung; chưa
  có token lưu hoặc probe authenticated thành công. Chưa biết chính xác lỗi đổi
  mã, quyền hay lưu token vì bản đầu không lưu chẩn đoán.
- Tổng **7 tests liên quan passed**, Ruff/format và PowerShell parse đạt.
  Automatic approval đã chặn việc mở helper OAuth nền (`blocked by policy`), nên
  helper chưa chạy. Người dùng cần tự chạy lệnh login bên dưới để mở form.

Cập nhật sau lỗi form: phân biệt `token_exchange`, `scope_validation`,
`token_storage`; chỉ lưu stage/reason an toàn ở `login-status.json`, không lưu mã,
token hoặc body lỗi. Chuẩn hóa scope chuỗi/danh sách trước tạo credentials và kiểm
quyền thực được cấp. **12 tests liên quan passed**, Ruff/format đạt. Cần chạy lại
login và lấy mã mới để xác định lỗi thực; không dùng lại mã đã gửi ở lượt trước.

## Đăng nhập và kiểm tra

```powershell
.\scripts\colab-control.ps1 -Command login
```

Mở `http://127.0.0.1:8766/`, bấm liên kết Google, chọn tài khoản Colab và cấp quyền.
Google hiển thị mã: dán vào **form local**, không gửi vào chat/terminal/tài liệu.
Form chỉ nghe loopback, hết hạn sau 15 phút. Luồng remote OAuth có PKCE theo CLI
chính thức; đổi mã qua HTTPS. Chỉ xin openid, email và colaboratory, không xin
Drive/cloud-platform trong bước này.

Token mã hóa theo user Windows, lưu `.local/colab-control/token.dpapi`; không
chuyển file sang máy/user khác. Không dùng chung token Drive hoặc sửa cấu hình
Docker/IDE/MCP. Sau login tự probe ba API, lưu báo cáo đã loại connectionInfo/token
ở `.local/colab-control/probe.json`. `connected` chỉ xác nhận phép đọc thành công,
không xác nhận GPU được cấp hoặc notebook train đã chạy.

```powershell
.\scripts\colab-control.ps1 -Command probe
# Nếu API yêu cầu quota project: chỉ dùng project người dùng có quyền/đã cấu hình.
.\scripts\colab-control.ps1 -Command probe -QuotaProject PROJECT_ID
```

HTTP 403 có thể do API chưa bật, thiếu scope/quota project hoặc quyền. Chỉ lưu HTTP
status/reason an toàn; không log body lỗi hoặc tự bật dịch vụ/mua compute.
OAuth thất bại thì chạy lại login, không suy tài khoản hết quota.

## Chuẩn bị trên máy mới

```powershell
$colabControlRoot = Join-Path $env:LOCALAPPDATA 'kol-colab-control'
.\.venv\Scripts\python.exe -m venv "$colabControlRoot/venv"
& "$colabControlRoot/venv/Scripts/python.exe" -m pip install -r config/colab-control-requirements.txt
```

Tải `src/colab_cli/oauth_config.json` từ revision repo chính thức nêu trên vào
`.local/colab-control/oauth-client.json`, giữ nguồn/hash. Client config không commit.
Công cụ kiểm endpoint Google trước dùng; không dùng file token làm client config.

## Phần còn lại

CPU smoke đã đạt như bằng chứng trên. Còn lại: thử GPU khi được yêu cầu, truyền
bundle/checksum, khởi chạy training và nhận metrics/checkpoint có resume. Chưa có
tiến trình tự điều phối các vòng train, đánh giá và nhận artifact khi chat đóng.

Nguồn: [REST API](https://developers.google.com/colab/api/reference/rest),
[Hosted MCP](https://developers.google.com/colab/api/reference/mcp),
[CLI chính thức](https://github.com/googlecolab/google-colab-cli).
