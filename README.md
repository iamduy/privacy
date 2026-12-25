# Privacy policies

Chính sách bảo mật cho mọi game của Joey Studio, phục vụ qua GitHub Pages: https://iamduy.github.io/privacy/

Nguồn nằm trong `src/`, trang công bố nằm trong `docs/`. Mỗi game khai một file nhỏ trong `src/games/`; câu chữ pháp lý dùng chung nằm ở `src/locales/`; `build.py` ghép hai thứ thành trang HTML trong `docs/`. Không cần cài gì ngoài Python 3.

## Địa chỉ đã công bố thì không đổi

| Địa chỉ | Nội dung |
| --- | --- |
| `https://iamduy.github.io/privacy/<slug>/<lang>.html` | chính sách của một game, một ngôn ngữ (`en`, `vi`) |
| `https://iamduy.github.io/privacy/<slug>/` | chuyển tới ngôn ngữ đầu tiên của game |
| `https://iamduy.github.io/privacy/` | danh sách mọi game |

Địa chỉ này nằm trong trang store và trong bản game đã phát hành, nên một khi đã công bố thì phải sống mãi:

- Game đổi tên: đổi tên file trong `src/games/`, ghi slug cũ vào `"old_slugs"`. Địa chỉ cũ tự chuyển sang địa chỉ mới.
- Bỏ hẳn một địa chỉ là quyết định có chủ ý: `build.py` báo lỗi khi `docs/` còn file không nguồn nào sinh ra, và không tự xoá.

Khai trên App Store / Google Play: `https://iamduy.github.io/privacy/<slug>/en.html`. Trong game: mở `<slug>/<lang>.html` theo ngôn ngữ đang dùng.

## Cấu trúc

```
src/                      NGUỒN: mọi thay đổi bắt đầu ở đây
  site.json               địa chỉ trang và mặc định chung: nhà phát triển, email liên hệ, tuổi tối thiểu
  services.json           các dịch vụ bên thứ ba mà game có thể khai, theo thứ tự hiện trên trang
  locales/<lang>.json     câu chữ dùng chung cho mọi game
  games/<slug>.json       một game: sự thật về game đó và câu chữ riêng của nó
  assets/style.css        giao diện; chép nguyên sang docs/assets/
docs/                     TRANG CÔNG BỐ: GitHub Pages phục vụ đúng thư mục này, không sửa tay
  <slug>/<lang>.html      chính sách của một game
  index.html, 404.html    danh sách game, trang "Không tìm thấy"
build.py                  sinh docs/ từ src/ và kiểm tra cấu hình
tests/                    test của build.py
.github/workflows/        CI
```

`docs/` do `build.py` sinh ra và được commit, để ai duyệt PR cũng thấy đúng câu chữ người chơi sẽ đọc và lịch sử git ghi lại chính sách từng thời điểm. Đừng sửa tay trong `docs/`: CI sẽ báo lệch. Tên `docs` là do GitHub Pages chỉ nhận thư mục gốc hoặc `/docs`.

Cài đặt GitHub Pages của repo: nhánh `main`, thư mục `/docs`.

## Thêm game mới

1. Copy `src/games/roomora.json` (game đơn giản nhất) thành `src/games/<slug>.json`. Tên file chính là địa chỉ: chữ thường, số, dấu `-`.
2. Sửa cho đúng với game:

   | Trường | Ý nghĩa |
   | --- | --- |
   | `name` | tên game |
   | `effective_date` | ngày chính sách có hiệu lực, `YYYY-MM-DD` |
   | `languages` | các ngôn ngữ cần sinh; mỗi ngôn ngữ phải có trong `src/locales/` và trong `text` |
   | `services` | các dịch vụ game dùng, lấy từ `src/services.json`; không dùng gì thì `[]` |
   | `reset_progress_in_app` | `true` nếu trong Cài đặt có dòng xoá tiến độ |
   | `privacy_options_in_app` | `true` nếu trong Cài đặt có dòng tùy chọn quyền riêng tư (UMP consent); chỉ dùng khi có quảng cáo |
   | `developer`, `contact_email`, `min_age` | chỉ ghi khi khác mặc định trong `src/site.json` |
   | `text.<lang>.intro` | đoạn giới thiệu game |
   | `text.<lang>.local_data` | dữ liệu lưu trên máy, đứng đầu câu "… chỉ được lưu trên thiết bị của bạn" |
   | `text.<lang>.reset_label` | nhãn thật của dòng xoá tiến độ trong game, nếu khác "Xóa tiến độ" / "Reset progress" |
   | `text.<lang>.services.<id>` | câu chữ riêng mà dịch vụ đó đòi game tự viết (xem dưới) |
   | `text.<lang>.extra_sections` | phần riêng của game: `[{"heading": "…", "html": "<p>…</p>"}]` |

3. `python3 build.py`, mở `docs/<slug>/en.html` và `docs/<slug>/vi.html` đọc lại từng câu: câu nào cũng phải đúng với bản game sắp phát hành.
4. Mở PR. CI xanh thì gộp vào `main`; khoảng một phút sau trang lên mạng. Trước lúc đó link trong game ra trang "Không tìm thấy".

## Sửa chính sách của một game

Game thêm quảng cáo, thống kê, dữ liệu lưu mới hay đổi nhãn trong Cài đặt thì **sửa chính sách trước khi phát hành bản đó**: sửa `src/games/<slug>.json`, đổi `effective_date`, chạy `python3 build.py`, mở PR.

## Dịch vụ bên thứ ba

`src/services.json` liệt kê những dịch vụ đã có câu chữ:

| id | Loại | Game phải tự viết |
| --- | --- | --- |
| `admob` | `ads` | không |
| `firebase_crashlytics` | `crash_reporting` | không |
| `firebase_analytics` | `analytics` | `summary`, `intro`, `items` |
| `firebase_remote_config` | `other` | không |

Thống kê thì mỗi game gửi sự kiện khác nhau, nên `firebase_analytics` bắt game tự viết câu tóm tắt, câu mở đầu và các dòng sự kiện của riêng mình trong `text.<lang>.services.firebase_analytics`; các dòng chung (sự kiện tự động, thông tin máy, mã cài đặt) được nối vào sau. Xem `src/games/tint-tide.json`.

Thêm một dịch vụ mới (mua trong ứng dụng, mạng quảng cáo khác…):

1. Thêm một mục vào `src/services.json`. Vị trí trong file là vị trí trên trang.
   - `kind`: `ads`, `crash_reporting`, `analytics` hoặc `other`. `ads` kéo theo mục "Lựa chọn của bạn" và câu về quảng cáo cho trẻ em; `analytics` thêm câu ngoại lệ vào mục dữ liệu lưu trên máy.
   - `game_text`: những trường game phải tự viết (`summary`, `intro`, `items`).
   - `requires_kind`: nếu câu chữ của dịch vụ nhắc tới mục chỉ có khi game dùng loại dịch vụ khác.
2. Viết câu chữ trong `services.<id>` của **mọi** file `src/locales/`: `summary`, `heading`, `intro`, `items`, `closing` (và `local_exception` nếu là `analytics`).
3. Không phải sửa `build.py`.

## Thêm ngôn ngữ

Copy `src/locales/en.json` thành `src/locales/<lang>.json` rồi dịch. `build.py` từ chối nếu hai ngôn ngữ không cùng bộ khoá, lệch số dòng trong danh sách, hoặc thiếu một `{chỗ điền}`.

## Kiểm tra

```
python3 build.py                        # sinh docs/; lỗi cấu hình thì dừng và nói rõ file nào, trường nào
python3 build.py --check                # không ghi gì; lỗi nếu docs/ đã commit lệch với src/
python3 -m unittest discover -s tests   # test của bộ sinh
```

CI (`.github/workflows/check.yml`) chạy hai lệnh sau trên mọi PR và mỗi lần đẩy vào `main`.

`build.py` từ chối: khoá lạ hoặc gõ sai, khoá ghi hai lần, dịch vụ chưa có câu chữ, ngôn ngữ thiếu `text`, ngày hoặc email sai dạng, hai game trùng địa chỉ, nhãn không bao giờ được hiện.

## Giả định chung

Câu chữ dùng chung đang nói thay cho mọi game rằng: không có tài khoản, không có máy chủ riêng, mọi dữ liệu chơi nằm trên máy. Game nào phá một trong các giả định này (đăng nhập, lưu đám mây, bảng xếp hạng…) thì phải mở rộng `src/locales/` và `build.py` trước, không được chỉ thêm `extra_sections` cho xong.
