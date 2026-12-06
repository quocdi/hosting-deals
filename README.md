# VPSPromos — bot thu thập ưu đãi Hosting/VPS

Bot Python chạy theo lịch GitHub Actions, đọc RSS/Atom và nguồn WordPress JSON trong `config/providers.json`, nhận diện nhà cung cấp, cập nhật bài trong `data/articles.json` và dựng website tĩnh vào `docs/`. Không cần PHP, MySQL hoặc khóa AI cho quy trình tự động hiện tại.

## Bot đang làm gì?

- Lọc bài có thông tin ưu đãi, bỏ bài hướng dẫn chỉ nhắc đến Black Friday, coupon hoặc website bị chậm.
- Với nguồn tổng hợp LowEndBox/LowEndTalk, chỉ nhận bài xác định được đúng một nhà cung cấp đã cấu hình. Không dùng link RackNerd cho bài của nhà cung cấp khác.
- Giữ dấu vết nguồn, ngày nguồn đăng và nội dung nguồn đã quan sát. Bài nguồn thay đổi sẽ cập nhật bản đã lưu, giữ URL bài trên VPSPromos.
- Chống trùng theo mã nguồn và URL nguồn đã chuẩn hóa. Nội dung lấy từ nhiều URL khác nhau vẫn có thể cần biên tập để gộp.
- Tạo bài ngắn dựa trên thông tin nguồn; giữ tiêu đề gốc, dịch phần hướng dẫn giao diện sang Anh, Việt, Tây Ban Nha, Đức và Nhật. Không tự suy ra giá gia hạn, độ tin cậy, hiệu năng hoặc mã giảm giá.
- Hiển thị trạng thái cần kiểm tra/hết hạn và ngừng nút mua cho bài không còn ở trạng thái xuất bản. Giữ bài cũ để không làm mất lịch sử và liên kết.

Một thông báo nguồn không bảo đảm giá, hàng còn lại hoặc coupon còn dùng được lúc thanh toán. Bot hiện chưa kiểm thử giỏ hàng, đo lượt bấm hay nhận dữ liệu chuyển đổi. Hoa hồng và đơn hợp lệ phải xem trong dashboard affiliate của từng nhà cung cấp.

## Kiểm tra trước khi đưa lên web

Chạy trong thư mục repository với **Python 3.11+ trên Linux/macOS**. Bot dùng thư viện chuẩn Python; không cần cài thêm gói. Windows có thể dùng WSL hoặc chạy trên GitHub Actions vì chức năng khóa tiến trình dùng `fcntl`.

```bash
python3 -m unittest discover -s tests -v
python3 main.py --check
python3 main.py --dry-run --count 4
```

`--check` chỉ đọc cấu hình và dữ liệu, không kết nối mạng. `--dry-run` vẫn đọc nguồn RSS nhưng không lưu bài, dựng lại web hay chia sẻ mạng xã hội. Các bài kiểm thử dùng dữ liệu mô phỏng; kết quả kiểm thử không đồng nghĩa mọi nguồn RSS đang truy cập được hoặc ưu đãi đã được xác minh tại trang thanh toán.

Muốn thử cấu hình riêng trên máy, sao chép `.env.example` thành `.env`. Không commit `.env`, khóa API hoặc token tài khoản.

### Tình trạng affiliate trong cấu hình bàn giao

Tại thời điểm 06/12/2026, cấu hình có **15 nhà cung cấp và một nguồn tổng hợp**. Đã điền link RackNerd (`22828`) và link Tino (`16082`); **13 nhà cung cấp còn lại vẫn có `THAY_MA_CUA_BAN`**. Chạy `--check` để xem tình trạng thực tế sau mỗi lần chỉnh sửa.

Tino đã hiển thị trạng thái affiliate **Đang hoạt động** và cấp chính xác link `https://tino.vn/?affid=16082` trong dashboard. Bot dùng link này cho bài của Tino đủ điều kiện xuất bản; không gán cho nhà cung cấp khác hoặc tự duyệt các bài đang chờ kiểm tra. Tino đã chuyển các URL RSS cũ sang trang HTML, nên nguồn Tino được cập nhật sang API WordPress công khai của danh mục Khuyến Mãi. Ngày đăng gốc quyết định độ mới; ngày sửa bài không làm ưu đãi hết hạn thành ưu đãi mới. Các thời hạn kết thúc rõ ràng được kiểm tra trước khi nhận bài. Không có bài Tino còn hiệu lực trong nguồn tại lần kiểm tra này; Black Friday kết thúc lúc 23:59 ngày 05/12/2026.

Thông tin nhận tiền và xác minh danh tính được quản lý trong tài khoản nhà cung cấp, không lưu trong repository.

1. Đăng ký chương trình affiliate của nhà cung cấp và xác nhận tài khoản/website được chấp thuận.
2. Sao chép **nguyên link theo dõi được cấp trong dashboard đã duyệt** vào `affiliate_url` của đúng nhà cung cấp. Không đoán tên tham số hoặc chỉ thay một mã vào URL mẫu khi chưa kiểm tra định dạng.
3. Kiểm tra lại `python3 main.py --check` và dựng thử website. Link còn là placeholder sẽ không được dùng làm liên kết kiếm hoa hồng.

`affiliate_configured` chỉ có nghĩa URL hợp lệ về cấu trúc và không còn placeholder; **không xác nhận chương trình đã duyệt website hoặc giao dịch đủ điều kiện nhận hoa hồng**. LowEndBox/LowEndTalk là nguồn tìm bài, nên `affiliate_url` của nguồn này để trống.

Đối với RackNerd, hãy kiểm tra riêng [điều khoản affiliate chính thức](https://www.racknerd.com/affiliates-terms-of-service), đặc biệt quy định về tên miền, tiêu đề/metadata và nội dung dùng từ “promo”, “coupon” hoặc ưu đãi tài chính. Mã nguồn này không xác nhận vpspromos.com đã được RackNerd chấp thuận. Các `commission_note` cũ trong cấu hình chỉ là ghi chú cần kiểm tra lại, không phải mức hoa hồng đã được bot xác minh.

## Chạy trên GitHub Actions

Workflow nằm tại `.github/workflows/auto_update_site.yml`, tên **Update VPSPromos website**.

1. Kiểm tra thay đổi trong pull request và chạy kiểm thử trước khi merge. Workflow của pull request chỉ kiểm thử/dựng bản xem trước, không ghi dữ liệu vào nhánh chính hoặc xuất bản web.
2. Trong repository, vào **Settings → Pages → Build and deployment → Source**, chọn **GitHub Actions**. Kiểm tra tên miền `vpspromos.com`, DNS/HTTPS và quy tắc environment `github-pages` cho phép nhánh chính triển khai.
3. Kiểm tra quyền Actions của repository cho phép workflow thực hiện những quyền khai báo. Job đọc nguồn chỉ có quyền đọc; job lưu kết quả có `contents: write`; job triển khai có `pages: write` và `id-token: write`. Không cần thêm personal access token.
4. Vào **Actions → Update VPSPromos website → Run workflow**. Lần đầu giữ **`dry_run = true`** để xem log. Sau khi cấu hình nguồn, affiliate và Pages đã sẵn sàng, chạy lại với `dry_run = false` để lưu và xuất bản.

| Tùy chọn chạy thủ công | Tác dụng |
| --- | --- |
| `count` | Số bài **mới** tối đa, từ 0 đến 50; mặc định workflow là 4. Bài đã có vẫn có thể được cập nhật. |
| `build_only` | Dựng web từ dữ liệu đã lưu, không lấy RSS và không gọi AI. |
| `dry_run` | Chỉ chạy thử, không commit hoặc triển khai web; mặc định chạy thủ công là `true`. |

Lịch tự động là `17 */6 * * *` theo UTC, tương ứng **01:17, 07:17, 13:17, 19:17 giờ Việt Nam**. Đây là lịch dự kiến; GitHub có thể chạy trễ hoặc bỏ lượt khi hệ thống quá tải. Lịch chạy từ nhánh mặc định; pull request chưa merge chưa thay thế bot đang chạy.

Khi thay code/cấu hình trên `main`, workflow kiểm thử rồi dựng lại web từ dữ liệu hiện có. Khi chạy theo lịch hoặc chạy thủ công ở chế độ săn deal, bot mới đọc các nguồn. Nếu tất cả nguồn lỗi, bot dừng trước khi ghi dữ liệu hoặc triển khai; nếu một số nguồn lỗi, các nguồn còn lại vẫn được xử lý và log cho biết tình trạng từng lượt. Workflow từ chối ghi đè khi nhánh đã có commit mới trong lúc nó đang chạy; hãy chạy lại từ commit mới.

Sau khi chạy thật, kiểm tra đủ các job **build → save-state → deploy**. Job `build` thành công riêng lẻ chưa có nghĩa website đã cập nhật. Không dựa vào commit do `GITHUB_TOKEN` tạo để kích hoạt một workflow Pages khác; workflow này triển khai artifact trực tiếp.

Workflow **Check live deal sources** kiểm tra nguồn thực tế trên GitHub runner khi thay cấu hình hoặc mã thu thập; cũng có thể chạy thủ công. Lượt kiểm tra này dùng `--dry-run --count 4 --no-share`, chỉ có quyền đọc repository và không nhận secret. Log cho biết nguồn nào truy cập được và số bài dự kiến tạo/cập nhật; kết quả không thay thế một lượt xuất bản theo lịch.

### Biến cấu hình

Có thể đặt các biến trong **Settings → Secrets and variables → Actions → Variables**: `SITE_NAME`, `SITE_TAGLINE`, `SITE_BASE_URL`, `SITE_LANGUAGES`, `DEFAULT_LANG`, `MAX_SOURCE_AGE_DAYS`, `ENABLE_EDITORIAL_GUIDES`. Với máy cá nhân, đặt tương ứng trong `.env`. Biến môi trường đang có được ưu tiên hơn `.env`.

`MAX_SOURCE_AGE_DAYS` mặc định 30. `ENABLE_EDITORIAL_GUIDES=false` mặc định ẩn các khối TOP/so sánh và bài hướng dẫn viết sẵn đang chờ biên tập; chỉ bật sau khi kiểm tra các nhận định và điều kiện affiliate. `ARTICLES_PER_RUN` điều chỉnh lượt chạy bằng CLI; trên Actions sử dụng trường `count`, còn lịch tự động mặc định 4 bài mới.

Không cần `GEMINI_API_KEY` cho lịch săn deal. Hàm `SeoArticleWriter.generate_ai_draft()` dành cho lập trình viên tạo **bản nháp cần biên tập**, không được gọi từ lịch đăng bài. Nếu chủ động dùng hàm đó, chọn model hiện có trong tài khoản và tự quản lý chi phí API; có API key không làm bot tự chuyển sang viết bài AI.

### Nơi lưu code và nơi phục vụ website

GitHub repository lưu code; GitHub Pages là dịch vụ phục vụ web riêng với điều kiện sử dụng riêng. Trước khi dùng Pages cho mô hình tiếp thị liên kết, đối chiếu [giới hạn và mục đích sử dụng GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) với mô hình thực tế, hoặc hỏi GitHub nếu cần làm rõ. Không coi việc deploy thành công là xác nhận phù hợp mọi điều khoản. Có thể giữ code/bot trên GitHub và triển khai thư mục `docs/` lên dịch vụ lưu trữ phù hợp khác; khi đó cần thay job deploy tương ứng.

Tài liệu thao tác: [workflow Pages tùy chỉnh](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages), [lịch GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

## Duyệt bài và quản lý hết hạn

Dữ liệu cũ được giữ nguyên để xem lại nhưng có thể được đánh dấu **`needs_review`** vì chưa có bằng chứng nguồn hoặc lần duyệt. Bài quá 30 ngày theo ngày nguồn/lần duyệt cũng chuyển sang `needs_review`, **không tự kết luận hết hạn**. Chỉ `expires_at` đã biết hoặc thao tác của người quản trị mới đánh dấu `expired`.

Lấy `slug` từ `data/articles.json` hoặc URL bài viết. Sau khi mở nguồn và xác nhận các điều kiện, dùng:

```bash
python3 main.py --review TEN-SLUG --status published
python3 main.py --review TEN-SLUG --status needs_review
python3 main.py --review TEN-SLUG --status expired
```

Các lệnh trên cập nhật dữ liệu và dựng lại website cục bộ, không tự push lên GitHub. Commit dữ liệu đã duyệt vào repository để workflow dựng/xuất bản từ nhánh chính.

Đặt thời hạn khi nguồn công bố rõ:

```bash
python3 main.py --review TEN-SLUG --status published --expires-at 2026-12-31
python3 main.py --review TEN-SLUG --status published --expires-at "2026-12-31T23:59:59+07:00"
```

Ngày đơn `YYYY-MM-DD` có nghĩa **cuối ngày UTC, 23:59:59Z**. Nếu nguồn quy định giờ Việt Nam, dùng đầy đủ `+07:00` như ví dụ thứ hai. Dùng `--expires-at ""` để xóa hạn nhập sai; không xóa hạn đã qua chỉ để bật lại deal chưa xác minh. Bot không cho duyệt `published` khi hạn vẫn ở quá khứ. Quyết định cần kiểm tra/hết hạn do quản trị viên đặt được giữ khi nguồn cập nhật; bài bị đánh dấu vì dữ liệu cũ hoặc nguồn quá lâu có thể được cập nhật lại khi bot nhận thông tin nguồn mới đủ điều kiện.

Để chỉ dựng bản xem thử ở thư mục riêng:

```bash
python3 main.py --build-only --output-dir /tmp/vpspromos-preview
python3 -m http.server 8000 --directory /tmp/vpspromos-preview
```

Mở `http://localhost:8000` trên máy đang chạy. `--build-only` không viết lại cơ sở dữ liệu bài; các trạng thái tính lại vẫn được áp dụng khi dựng giao diện. Không dùng thư mục xem thử làm nguồn ghi đè repository.

## Theo dõi vận hành

- Xem log Actions và báo cáo `data/run_status.json` khi chạy thật bằng CLI: số nguồn thành công, bài mới, bài cập nhật, bài cần duyệt và bài hết hạn. File báo cáo lượt chạy không chứa doanh thu affiliate.
- Nếu không có bài mới, xem nguồn có bài ưu đãi đủ điều kiện trong 30 ngày gần nhất hay không. Không bổ sung bài giả để đủ chỉ tiêu `count`.
- Nếu không thấy link affiliate, chạy `--check`, kiểm tra placeholder và trạng thái bài. Nếu deploy lỗi, xem lỗi Pages/environment hoặc thay đổi nhánh; không bỏ kiểm thử để ép xuất bản.
- Mặc định **không gửi Facebook/Telegram**. Chỉ khi chủ tài khoản chủ động cho phép và cấu hình tài khoản mới dùng cờ `--share`; workflow hiện luôn dùng `--no-share`.

### Kiểm tra triển khai ngày 06/12/2026

Lượt kiểm tra nguồn thực tế phát hiện nhiều đường RSS cũ trả HTML, 404, chuyển hướng lỗi hoặc bị nhà cung cấp từ chối. Đã đổi RSS Vultr sang `https://blogs.vultr.com/rss.xml`; các nguồn còn lỗi được bỏ qua và báo trong log, không chặn những nguồn đang hoạt động.

Ba thông báo RackNerd mới từ LowEndBox/LowEndTalk đã được lưu ở `needs_review` với quyết định duyệt thủ công. Khi đối chiếu, [trang Black Friday](https://www.racknerd.com/BlackFriday/) đã chuyển sang [VPS Specials](https://www.racknerd.com/specials/) và [store Black Friday 2026](https://my.racknerd.com/index.php?language=english&rp=/store/black-friday-2026) ghi `0 Available`; giá trong thông báo cũ không còn khớp. Các lần quét tiếp theo giữ trạng thái này. Chỉ duyệt lại sau khi xác nhận nội dung bài, giá và tình trạng gói với nhà cung cấp.

Các file chính: `src/scraper.py` thu thập; `src/seo_writer.py` tạo nội dung dựa trên nguồn; `src/storage.py` lưu/cập nhật; `src/site_builder.py` dựng web; `main.py` điều phối và duyệt bài. Kiểm thử hồi quy chạy bằng `python3 -m unittest discover -s tests -v` trước khi thay đổi quy tắc lọc, affiliate hoặc xuất bản.
