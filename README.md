# Privacy policies

Chính sách bảo mật cho mọi game của Joey Studio, phục vụ qua GitHub Pages: https://iamduy.github.io/privacy/

Mỗi game khai một file nhỏ trong `games/`; câu chữ pháp lý dùng chung nằm ở `locales/`; `build.py` ghép hai thứ thành trang HTML. Không cần cài gì ngoài Python 3.

## Địa chỉ đã công bố thì không đổi

| Địa chỉ | Nội dung |
| --- | --- |
| `https://iamduy.github.io/privacy/<slug>/<lang>.html` | chính sách của một game, một ngôn ngữ (`en`, `vi`) |
| `https://iamduy.github.io/privacy/<slug>/` | chuyển tới ngôn ngữ đầu tiên của game |
| `https://iamduy.github.io/privacy/` | danh sách mọi game |

Địa chỉ này nằm trong trang store và trong bản game đã phát hành, nên một khi đã công bố thì phải sống mãi:

- Game đổi tên: đổi tên file trong `games/`, ghi slug cũ vào `"old_slugs"`. Địa chỉ cũ tự chuyển sang địa chỉ mới.
- Không xoá tay thư mục của một game đã phát hành. `build.py` báo lỗi khi thấy trang không còn nguồn nào sinh ra, và không tự xoá.

Khai trên App Store / Google Play: `https://iamduy.github.io/privacy/<slug>/en.html`. Trong game: mở `<slug>/<lang>.html` theo ngôn ngữ đang dùng.

## Cấu trúc

```
site.json             địa chỉ trang và mặc định chung: nhà phát triển, email liên hệ, tuổi tối thiểu
services.json         các dịch vụ bên thứ ba mà game có thể khai, theo thứ tự hiện trên trang
locales/<lang>.json   câu chữ dùng chung cho mọi game
games/<slug>.json     một game: sự thật về game đó và câu chữ riêng của nó
assets/style.css      giao diện
build.py              sinh trang và kiểm tra cấu hình
tests/                test của build.py
```

Các file `*.html` là do `build.py` sinh ra và được commit để ai duyệt PR cũng thấy đúng câu chữ người chơi sẽ đọc. Đừng sửa tay: CI sẽ báo lệch.

## Thêm game mới

1. Copy `games/roomora.json` (game đơn giản nhất) thành `games/<slug>.json`. Tên file chính là địa chỉ: chữ thường, số, dấu `-`.
2. Sửa cho đúng với game:

   | Trường | Ý nghĩa |
   | --- | --- |
   | `name` | tên game |
   | `effective_date` | ngày chính sách có hiệu lực, `YYYY-MM-DD` |
   | `languages` | các ngôn ngữ cần sinh; mỗi ngôn ngữ phải có trong `locales/` và trong `text` |
   | `services` | các dịch vụ game dùng, lấy từ `services.json`; không dùng gì thì `[]` |
   | `reset_progress_in_app` | `true` nếu trong Cài đặt có dòng xoá tiến độ |
   | `privacy_options_in_app` | `true` nếu trong Cài đặt có dòng tùy chọn quyền riêng tư (UMP consent); chỉ dùng khi có quảng cáo |
   | `developer`, `contact_email`, `min_age` | chỉ ghi khi khác mặc định trong `site.json` |
   | `text.<lang>.intro` | đoạn giới thiệu game |
   | `text.<lang>.local_data` | dữ liệu lưu trên máy, đứng đầu câu "… chỉ được lưu trên thiết bị của bạn" |
   | `text.<lang>.reset_label` | nhãn thật của dòng xoá tiến độ trong game, nếu khác "Xóa tiến độ" / "Reset progress" |
   | `text.<lang>.services.<id>` | câu chữ riêng mà dịch vụ đó đòi game tự viết (xem dưới) |
   | `text.<lang>.extra_sections` | phần riêng của game: `[{"heading": "…", "html": "<p>…</p>"}]` |

3. `python3 build.py`, mở `<slug>/en.html` và `<slug>/vi.html` đọc lại từng câu: câu nào cũng phải đúng với bản game sắp phát hành.
4. Mở PR. CI xanh thì gộp vào `main`; khoảng một phút sau trang lên mạng. Trước lúc đó link trong game ra trang "Không tìm thấy".

## Sửa chính sách của một game

Game thêm quảng cáo, thống kê, dữ liệu lưu mới hay đổi nhãn trong Cài đặt thì **sửa chính sách trước khi phát hành bản đó**: sửa `games/<slug>.json`, đổi `effective_date`, chạy `python3 build.py`, mở PR.

## Dịch vụ bên thứ ba

`services.json` liệt kê những dịch vụ đã có câu chữ:

| id | Loại | Game phải tự viết |
| --- | --- | --- |
| `admob` | `ads` | không |
| `firebase_crashlytics` | `crash_reporting` | không |
| `firebase_analytics` | `analytics` | `summary`, `intro`, `items` |

Thống kê thì mỗi game gửi sự kiện khác nhau, nên `firebase_analytics` bắt game tự viết câu tóm tắt, câu mở đầu và các dòng sự kiện của riêng mình trong `text.<lang>.services.firebase_analytics`; các dòng chung (sự kiện tự động, thông tin máy, mã cài đặt) được nối vào sau. Xem `games/tint-tide.json`.

Thêm một dịch vụ mới (mua trong ứng dụng, mạng quảng cáo khác…):

1. Thêm một mục vào `services.json`. Vị trí trong file là vị trí trên trang.
   - `kind`: `ads`, `crash_reporting`, `analytics` hoặc `other`. `ads` kéo theo mục "Lựa chọn của bạn" và câu về quảng cáo cho trẻ em; `analytics` thêm câu ngoại lệ vào mục dữ liệu lưu trên máy.
   - `game_text`: những trường game phải tự viết (`summary`, `intro`, `items`).
   - `requires_kind`: nếu câu chữ của dịch vụ nhắc tới mục chỉ có khi game dùng loại dịch vụ khác.
2. Viết câu chữ trong `services.<id>` của **mọi** file `locales/`: `summary`, `heading`, `intro`, `items`, `closing` (và `local_exception` nếu là `analytics`).
3. Không phải sửa `build.py`.

## Thêm ngôn ngữ

Copy `locales/en.json` thành `locales/<lang>.json` rồi dịch. `build.py` từ chối nếu hai ngôn ngữ không cùng bộ khoá, lệch số dòng trong danh sách, hoặc thiếu một `{chỗ điền}`.

## Kiểm tra

```
python3 build.py                        # sinh trang; lỗi cấu hình thì dừng và nói rõ file nào, trường nào
python3 build.py --check                # không ghi gì; lỗi nếu trang đã commit lệch với nguồn
python3 -m unittest discover -s tests   # test của bộ sinh
```

CI (`.github/workflows/check.yml`) chạy hai lệnh sau trên mọi PR và mỗi lần đẩy vào `main`.

`build.py` từ chối: khoá lạ hoặc gõ sai, khoá ghi hai lần, dịch vụ chưa có câu chữ, ngôn ngữ thiếu `text`, ngày hoặc email sai dạng, hai game trùng địa chỉ, nhãn không bao giờ được hiện.

## Giả định chung

Câu chữ dùng chung đang nói thay cho mọi game rằng: không có tài khoản, không có máy chủ riêng, mọi dữ liệu chơi nằm trên máy. Game nào phá một trong các giả định này (đăng nhập, lưu đám mây, bảng xếp hạng…) thì phải mở rộng `locales/` và `build.py` trước, không được chỉ thêm `extra_sections` cho xong.
