# RSVINA

## Chạy trên Windows

Cài [Docker Desktop](https://www.docker.com/products/docker-desktop/) và hoàn tất thiết lập lần đầu. Sau khi clone hoặc giải nén dự án, mở PowerShell trong thư mục chứa `start.ps1` và chạy một lệnh.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Lệnh tự mở Docker Desktop nếu cần, dựng website và khởi động dịch vụ nhận biểu mẫu. Khi cả hai sẵn sàng, mở [localhost:18082](http://localhost:18082/). Biểu mẫu chạy cục bộ lưu vào ổ đĩa Docker riêng và chế độ này chỉ phục vụ trên máy của bạn.

Dừng bản cục bộ khi cần. Dữ liệu biểu mẫu trong ổ đĩa Docker được giữ lại.

```powershell
docker compose --project-name rsvina-local down
```

## Chạy máy chủ rsvina.com

Máy chủ Windows cần tệp chứng thực của Cloudflare Tunnel đã cấp cho RSVINA và DNS đã trỏ đến tunnel. Đặt tệp JSON trên máy chủ tại đường dẫn sau.

```text
%USERPROFILE%\.cloudflared\a5c94735-6b1d-4ed3-8bd1-8bd452dd3351.json
```

Chạy từ thư mục dự án bằng tài khoản Windows sẽ vận hành website.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start.ps1 -Production
```

Lần đầu, script hỏi địa chỉ Gmail dùng để gửi thư và [mật khẩu ứng dụng Google](https://myaccount.google.com/apppasswords) qua dấu nhắc ẩn. Tài khoản Gmail cần bật Xác minh 2 bước. Windows mã hóa thông tin xác thực cho tài khoản hiện tại và lưu trong `%LOCALAPPDATA%\RSVINA`. Các lần chạy sau sử dụng thông tin đã lưu.

Lệnh khởi động website, dịch vụ biểu mẫu, Cloudflare Tunnel và đăng ký hai tác vụ Windows.

- **RSVINA Website** khởi động Docker và website khi tài khoản Windows đăng nhập. Trong phiên đăng nhập, Windows chạy lại tác vụ nếu bị ngắt. Tác vụ kiểm tra địa chỉ trên máy chủ và HTTPS công khai, thử khôi phục dịch vụ khi mất kết nối, ghi nhật ký vào `%LOCALAPPDATA%\RSVINA\health.log` và gửi trạng thái qua Gmail.
- **RSVINA Inquiry Delivery** chuyển yêu cầu đến `contact@rsvina.com` mỗi phút trong phiên đăng nhập. Yêu cầu nằm trong ổ đĩa Docker `rsvina_inquiries` và được thử gửi lại khi máy chủ thư tạm thời gặp lỗi.

Kiểm tra trạng thái website và tunnel trên máy chủ.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_site.ps1 -Check
docker compose --profile production ps
```

Để đổi địa chỉ Gmail hoặc mật khẩu ứng dụng đã lưu, chạy lệnh dưới đây.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_site.ps1 -ConfigureMail
```

## Cấu trúc mã nguồn

- `site/` chứa các trang HTML tiếng Việt, bản dịch tiếng Anh trong thuộc tính `data-en` và tài nguyên tĩnh.
- `src/site_builder/` tạo bản phát hành song ngữ, sitemap, robots.txt và metadata SEO.
- `src/inquiry_service/` xử lý biểu mẫu Liên hệ qua HTTP và quản lý hàng đợi SQLite.
- `scripts/` chứa các lệnh build, tiếp nhận biểu mẫu và vận hành. Mã tạo launcher cho tác vụ Windows nằm trong `scripts/windows/`.
- `docker/` chứa cấu hình Nginx và Cloudflare Tunnel. `Dockerfile`, `compose.yml` và `start.ps1` nằm ở thư mục gốc.
- `tests/` kiểm tra bản build song ngữ, biểu mẫu, hàng đợi và launcher Windows.

Docker dựng sitemap, robots.txt và URL chuẩn cho `https://rsvina.com`. Nếu cần xuất bản tĩnh riêng, dùng Python với thư mục đầu ra mới.

```powershell
python scripts/build_site.py --origin https://rsvina.com --output dist
```

## Kiểm tra trước khi sửa hoặc triển khai

Chạy bộ test bằng Python 3.14 từ thư mục dự án. Các test dùng thư mục và cơ sở dữ liệu tạm. Test launcher chỉ chạy trên Windows.

```powershell
python -B -m unittest discover -s tests -v
```
