# Máy đồng đội: Ollama qua Tailscale trên Windows

Gói này chỉ cần Windows, Tailscale và Ollama. Không cần clone repo, Python, Docker,
Kafka, Spark, Drive credential hoặc dữ liệu video của máy chính.

## 1. Cài và kết nối Tailscale

Trong PowerShell, cài từ nguồn chính thức bằng winget:

```powershell
winget install --id Tailscale.Tailscale --exact
winget install --id Ollama.Ollama --exact
```

Mở Tailscale, đăng nhập bằng tài khoản riêng. Trên trang quản trị
https://login.tailscale.com/admin/machines, chọn máy chạy Ollama → Share để tạo
lời mời cho người vận hành máy chính. Người đó đăng nhập tài khoản của họ để nhận
lời mời. Không chia sẻ mật khẩu/auth key. Hoặc quản trị viên có thể mời cả hai vào
cùng một tailnet với quyền truy cập phù hợp.

Mở PowerShell mới sau cài đặt. Lấy IP của máy AI:

```powershell
& 'C:\Program Files\Tailscale\tailscale.exe' ip -4
```

Gửi IP `100.x.x.x` cho người vận hành máy chính; nhận lại IP Tailscale của máy chính.
Chia sẻ máy không tự mở firewall hoặc tự chạy Ollama.

## 2. Chạy server, chỉ nhận máy chính

Quit Ollama ở system tray để nhường cổng 11434. Mở PowerShell **Run as Administrator**
trong thư mục có `serve-ollama.ps1`; thay IP ví dụ bằng IP Tailscale thật của máy chính:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\serve-ollama.ps1 -ClientIP 100.64.0.20 -ConfigureFirewall
```

`ExecutionPolicy Bypass` chỉ áp dụng cho process này, không đổi chính sách hệ thống.
Script tạo rule `KOL-Ollama-Tailscale`, chỉ cho IP máy chính truy cập địa chỉ VPN/cổng
11434 của máy AI. Server chỉ bind vào IP Tailscale, không bind `0.0.0.0` hoặc mở cổng
router. Các biến Ollama chỉ áp dụng trong process hiện tại.

Nếu đã từng cho Ollama quyền Public network/broad inbound, kiểm tra các rule đó và
thu hẹp nếu không còn cần; rule hẹp mới không vô hiệu hóa rule rộng có sẵn. Script
không tự xóa rule của ứng dụng khác. Khi chạy lần sau không cần Administrator hoặc
`-ConfigureFirewall` nếu IP và rule không đổi.

Giữ cửa sổ server mở. Ctrl+C dừng server. Không cho laptop sleep trong lúc xử lý.

## 3. Tải hai model và kiểm tra

Trong **PowerShell khác**, thay bằng IP Tailscale thật của **máy AI** vừa in ra:

```powershell
$env:OLLAMA_HOST = 'http://100.64.0.10:11434'
ollama pull llama3.2:3b
ollama pull qwen3-vl:2b-instruct
ollama list
Invoke-RestMethod "$env:OLLAMA_HOST/api/version"
```

Hai lệnh pull tải model, có thể tốn vài GB dung lượng/băng thông. Không dùng tag
`qwen3-vl:2b` thay `qwen3-vl:2b-instruct`. Repo yêu cầu Ollama 0.40.21 trở lên.
Nếu máy chính đã cấu hình model khác, thống nhất đúng tên/tag trước khi tải.

Trong lúc máy chính gọi inference, kiểm tra:

```powershell
ollama ps
```

Cột PROCESSOR cho biết model đang ở CPU/GPU hay hỗn hợp; chưa có model loaded khi
chỉ kiểm tra `/api/tags` là bình thường. Laptop gaming không tự chứng minh GPU đã
được dùng. Gửi tên GPU/VRAM/RAM và IP máy AI cho người vận hành máy chính.

## 4. Thu hồi quyền khi không dùng

Ctrl+C để dừng server. Có thể thu hồi Share trong Tailscale. Nếu muốn xóa rule do
script tạo, chạy PowerShell Administrator:

```powershell
Remove-NetFirewallRule -Name KOL-Ollama-Tailscale
```

Nguồn: [Tailscale Windows](https://tailscale.com/docs/install/windows),
[chia sẻ máy](https://tailscale.com/docs/features/sharing),
[Ollama Windows](https://docs.ollama.com/windows),
[cấu hình Ollama](https://docs.ollama.com/faq).
