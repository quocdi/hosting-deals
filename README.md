# VPSPromos — bot thu thập ưu đãi Hosting/VPS

Bot Python chạy theo lịch GitHub Actions, đọc RSS/Atom, nguồn WordPress JSON và các trang sản phẩm Tino được cấu hình trong `config/providers.json`, nhận diện nhà cung cấp, cập nhật bài trong `data/articles.json` và dựng website tĩnh vào `docs/`. Không cần PHP, MySQL hoặc khóa AI cho quy trình tự động hiện tại.

## Bot đang làm gì?

- Lọc bài có thông tin ưu đãi, bỏ bài hướng dẫn chỉ nhắc đến Black Friday, coupon hoặc website bị chậm.
- Bài mới lấy từ RSS/Atom hoặc WordPress JSON được giữ ở trạng thái `needs_review` để kiểm tra giá, điều kiện và hạn dùng trước khi xuất bản. Đọc được feed không đồng nghĩa ưu đãi trong đó còn hiệu lực.
- Với nguồn tổng hợp LowEndBox/LowEndTalk, chỉ nhận bài xác định được đúng một nhà cung cấp đã cấu hình. Không dùng link RackNerd cho bài của nhà cung cấp khác.
- Giữ dấu vết nguồn, ngày nguồn đăng và nội dung nguồn đã quan sát. Bài nguồn thay đổi sẽ cập nhật bản đã lưu, giữ URL bài trên VPSPromos.
- Chống trùng theo mã nguồn và URL nguồn đã chuẩn hóa. Nội dung lấy từ nhiều URL khác nhau vẫn có thể cần biên tập để gộp.
- Tạo bài ngắn dựa trên thông tin nguồn; giữ tiêu đề gốc, dịch phần hướng dẫn giao diện sang Anh, Việt, Tây Ban Nha, Đức và Nhật. Không tự suy ra giá gia hạn, độ tin cậy, hiệu năng hoặc mã giảm giá.
- Hiển thị trạng thái cần kiểm tra/hết hạn và ngừng nút mua cho bài không còn ở trạng thái xuất bản. Giữ bài cũ để không làm mất lịch sử và liên kết.
- Với hai trang sản phẩm Tino đã cấu hình, bộ thu thập đọc các trường giá, cấu hình và kỳ thanh toán theo quy tắc xác định, rồi làm mới hai bài sản phẩm trong mỗi lượt săn. Nếu không lấy được trang hoặc không xác định được các trường bắt buộc, bài tương ứng chuyển sang chờ kiểm tra và dừng nút mua affiliate.

Bài sản phẩm Tino hiển thị đủ số tiền trả trước và kỳ thanh toán. Giá quy đổi theo tháng của gói trả trước nhiều năm không được ghi thành giá thanh toán hàng tháng. Những gói không công bố ngày kết thúc không được tự gán ngày hết hạn, mã giảm giá hoặc nhãn sale có thời hạn.

Một thông báo nguồn không bảo đảm giá, hàng còn lại hoặc coupon còn dùng được lúc thanh toán. Bot hiện chưa kiểm thử giỏ hàng, đo lượt bấm hay nhận dữ liệu chuyển đổi. Hoa hồng và đơn hợp lệ phải xem trong dashboard affiliate của từng nhà cung cấp.

## Thông tin công khai trên website

Mỗi bản ngôn ngữ có bốn trang thật: `/{lang}/about.html` (giới thiệu), `/{lang}/editorial-policy.html` (biên tập và tiếp thị liên kết), `/{lang}/privacy.html` (quyền riêng tư), `/{lang}/contact.html` (liên hệ và đính chính). Các trang có liên kết ở chân trang, canonical, hreflang và URL trong sitemap. Nội dung nằm trong `src/info_pages.py`; hãy cập nhật nội dung và `INFO_UPDATED_AT` khi thay đổi cách vận hành hoặc xử lý dữ liệu.

Kênh góp ý là [GitHub Issues công khai của repository](https://github.com/quocdi/hosting-deals/issues). Không công khai email, số điện thoại, thông tin thanh toán hoặc tên cá nhân trong các trang này. Người góp ý được nhắc không gửi mật khẩu, mã xác minh hay thông tin đơn hàng riêng tư. Vấn đề mua hàng và tài khoản dịch vụ cần liên hệ trực tiếp nhà cung cấp.

Trang chủ dùng tiêu đề mô tả ưu đãi và điều kiện giá; thông báo affiliate xuất hiện cạnh link affiliate của bài đang xuất bản. Bài không có coupon không hiện ô coupon trống và không được tự nhận là “không cần mã”. Tìm kiếm không có kết quả sẽ hiển thị thông báo cùng nút xóa tìm kiếm và đặt lại danh mục. Những trang thông tin này giải thích cách website hoạt động, không bảo đảm một chương trình affiliate sẽ xét duyệt website.

## Kiểm tra trước khi đưa lên web

Chạy trong thư mục repository với **Python 3.11+ trên Linux/macOS**. Bot dùng thư viện chuẩn Python; không cần cài thêm gói. Windows có thể dùng WSL hoặc chạy trên GitHub Actions vì chức năng khóa tiến trình dùng `fcntl`.

```bash
python3 -m unittest discover -s tests -v
python3 main.py --check
python3 main.py --dry-run --count 4
```

`--check` chỉ đọc cấu hình và dữ liệu, không kết nối mạng. `--dry-run` vẫn đọc các nguồn đã bật nhưng không lưu bài, dựng lại web hay chia sẻ mạng xã hội. Các bài kiểm thử dùng dữ liệu mô phỏng; kết quả kiểm thử không đồng nghĩa mọi nguồn đang truy cập được hoặc ưu đãi đã được xác minh tại trang thanh toán.

Muốn thử cấu hình riêng trên máy, sao chép `.env.example` thành `.env`. Không commit `.env`, khóa API hoặc token tài khoản.

### Tình trạng affiliate trong cấu hình bàn giao

Tại thời điểm cập nhật 07/12/2026, cấu hình có **15 nhà cung cấp và một nguồn tổng hợp**. Đã điền hai mã thật: RackNerd (`22828`) và Tino (`16082`); **13 nhà cung cấp còn lại vẫn có `THAY_MA_CUA_BAN`**. Trong hai cấu hình này, **chỉ Tino được bật để tạo nội dung mới có link affiliate**. Chạy `--check` để xem tình trạng thực tế sau mỗi lần chỉnh sửa.

Tino đã hiển thị trạng thái affiliate **Đang hoạt động** và cấp link `https://tino.vn/?affid=16082` trong dashboard. `affiliate_enabled` của Tino là `true`. Hai link đích do dashboard cấp cũng đã được điền trong `affiliate_landing_urls`: `https://tino.vn/hosting-gia-re?affid=16082` và `https://tino.vn/vps-gia-re?affid=16082`. Bot chỉ dùng link do Tino cấp cho nội dung đúng nhà cung cấp và đủ điều kiện xuất bản. Nguồn khuyến mãi Tino dùng API WordPress công khai; ngày đăng gốc quyết định độ mới, ngày sửa bài không làm ưu đãi hết hạn thành ưu đãi mới. Black Friday kết thúc lúc 23:59 ngày 05/12/2026 nên vẫn bị loại.

Hai trang trong `offer_pages` là `https://tino.vn/hosting-gia-re` và `https://tino.vn/vps-gia-re`. Chúng cung cấp dữ liệu cho hai bài sản phẩm có giá, cấu hình và kỳ trả trước rõ ràng, được kiểm tra lại trong mỗi lượt săn. Đây là nguồn riêng với các bài khuyến mãi WordPress đang chờ duyệt; thêm nguồn sản phẩm không tự duyệt lại bài cũ.

Link RackNerd `https://my.racknerd.com/aff.php?aff=22828` được giữ nguyên, nhưng `affiliate_enabled` là `false`. [Mục 5 điều khoản RackNerd](https://www.racknerd.com/affiliates-terms-of-service) hạn chế cách dùng từ “promo”, “coupon” và ưu đãi tài chính trong URL, tiêu đề, metadata và nội dung thu hút truy cập. Cần RackNerd xác nhận bằng văn bản rằng cách quảng bá trên **vpspromos.com** được chấp thuận trước khi bật lại. Trạng thái này là giới hạn sử dụng link trong bot, **không phải kết luận tài khoản đã bị RackNerd từ chối**.

Thông tin nhận tiền và xác minh danh tính được quản lý trong tài khoản nhà cung cấp, không lưu trong repository.

1. Đăng ký chương trình affiliate của nhà cung cấp và xác nhận tài khoản/website được chấp thuận.
2. Sao chép **nguyên link theo dõi được cấp trong dashboard đã duyệt** vào `affiliate_url` của đúng nhà cung cấp. Không đoán tên tham số hoặc chỉ thay một mã vào URL mẫu khi chưa kiểm tra định dạng.
3. Chỉ bật `affiliate_enabled` sau khi kiểm tra điều kiện sử dụng cho website. Kiểm tra lại `python3 main.py --check` và dựng thử website. Link còn là placeholder hoặc bị tắt không được dùng làm nút kiếm hoa hồng.

Một URL hợp lệ về cấu trúc và không còn placeholder **không xác nhận chương trình đã duyệt website hoặc giao dịch đủ điều kiện nhận hoa hồng**. Cần phân biệt mã đã cấu hình với quyền sử dụng link đang được bật. LowEndBox/LowEndTalk là nguồn tìm bài, nên `affiliate_url` của nguồn này để trống.

Các `commission_note` cũ trong cấu hình chỉ là ghi chú cần kiểm tra lại, không phải mức hoa hồng đã được bot xác minh. Riêng coupon Namecheap phải lấy từ chương trình affiliate đã được duyệt trên Impact; nguồn blog công khai không thay thế các offer được chương trình cấp.

### Nguồn được sửa và nguồn tạm ngừng ngày 07/12/2026

Đã kiểm tra HTTP và định dạng dữ liệu của ba nguồn thay thế sau:

| Nhà cung cấp | Nguồn đang cấu hình | Kết quả kiểm tra nguồn |
| --- | --- | --- |
| HawkHost | `https://www.hawkhost.com/blog/index.xml` | RSS được nút RSS trên blog chính thức công bố; HTTP 200 và XML hợp lệ. |
| Hetzner | `https://www.hetzner.com/blog/rss.xml` | RSS được thẻ `rel="alternate"` trên blog công bố; HTTP 200 và XML hợp lệ. |
| ScalaHosting | `https://www.scalahosting.com/blog/wp-json/wp/v2/posts?per_page=5&_fields=id,date_gmt,modified_gmt,link,title,excerpt,content` | REST API được blog công bố; HTTP 200 và mảng bài WordPress JSON hợp lệ. |
| AZDIGI | `https://azdigi.com/blog/category/khuyen-mai` | Adapter HTML Astro đọc trực tiếp các thẻ `PromotionPostCard` SSR (ngày đăng, URL, hạn `promoteEndDate` và tự lọc thẻ `Đã hết hạn`). |

Đây là nguồn phát hiện bài, không phải cam kết mọi mục đều là deal. Các bài kỹ thuật, thông báo thông thường và chương trình cũ vẫn phải qua bộ lọc và bước duyệt.

**Sáu URL cũ không dùng được đã chuyển từ `feeds` sang `disabled_feeds`**, mỗi URL kèm `reason`. Nhà cung cấp và cấu hình affiliate vẫn được giữ lại. Các URL tạm ngừng không được tính là nguồn thu thập thành công:

| Nhà cung cấp | Số URL tạm ngừng | Lý do và việc còn cần làm |
| --- | ---: | --- |
| Contabo | 1 | HTTP 403; chưa có nguồn công khai thay thế được kiểm chứng. |
| Namecheap | 1 | RSS và REST công khai trả HTTP 403; cần nguồn offer/coupon được chương trình Impact đã duyệt cấp. |
| AZDIGI | 2 | Hai URL RSS cũ trả 404; đã thay bằng adapter HTML Astro cho `https://azdigi.com/blog/category/khuyen-mai`. |
| Vietnix | 2 | Vòng lặp chuyển hướng; trang công khai trả HTTP 307 về chính URL đang gọi, chưa có nguồn thay thế hoạt động. |

Tạm ngừng nguồn là ghi nhận giới hạn hiện tại, không có nghĩa lỗi phía nhà cung cấp đã được sửa. Chỉ chuyển URL về `feeds` sau khi kiểm tra định dạng, nội dung và khả năng truy cập thực tế. Bản ghi này mô tả thay đổi cấu hình và kiểm tra nguồn; kết quả CI và triển khai được kiểm tra riêng trong Actions.

## Chạy trên GitHub Actions

Workflow nằm tại `.github/workflows/auto_update_site.yml`, tên **Update VPSPromos website**.

1. Kiểm tra thay đổi trong pull request và chạy kiểm thử trước khi merge. Workflow của pull request chỉ kiểm thử/dựng bản xem trước, không ghi dữ liệu vào nhánh chính hoặc xuất bản web.
2. Trong repository, vào **Settings → Pages → Build and deployment → Source**, chọn **GitHub Actions**. Kiểm tra tên miền `vpspromos.com`, DNS/HTTPS và quy tắc environment `github-pages` cho phép nhánh chính triển khai.
3. Kiểm tra quyền Actions của repository cho phép workflow thực hiện những quyền khai báo. Job đọc nguồn chỉ có quyền đọc; job lưu kết quả có `contents: write`; job triển khai có `pages: write` và `id-token: write`. Không cần thêm personal access token.
4. Khi cần chạy thủ công, vào **Actions → Update VPSPromos website → Run workflow**. Giữ **`dry_run = true`** để xem log; chọn `dry_run = false` để lưu và xuất bản. Thay đổi được merge vào `main` và các lượt chạy theo lịch tự thực hiện lượt săn, không cần bấm chạy thủ công.

| Tùy chọn chạy thủ công | Tác dụng |
| --- | --- |
| `count` | Số bài **mới** tối đa, từ 0 đến 50; mặc định workflow là 4. Bài đã có vẫn có thể được cập nhật. |
| `build_only` | Dựng web từ dữ liệu đã lưu, không đọc nguồn mới và không gọi AI. |
| `dry_run` | Chỉ chạy thử, không commit hoặc triển khai web; mặc định chạy thủ công là `true`. |

Lịch tự động là `17 */6 * * *` theo UTC, tương ứng **01:17, 07:17, 13:17, 19:17 giờ Việt Nam**. Đây là lịch dự kiến; GitHub có thể chạy trễ hoặc bỏ lượt khi hệ thống quá tải. Lịch chạy từ nhánh mặc định; pull request chưa merge chưa thay thế bot đang chạy.

Khi thay code, cấu hình hoặc dữ liệu bài trên `main`, workflow kiểm thử rồi đọc lại các nguồn đã bật, cập nhật dữ liệu và triển khai website. Pull request chỉ dựng bản xem trước; workflow **Check live deal sources** kiểm tra nguồn thật với quyền chỉ đọc và không xuất bản. Lịch sáu giờ và lần chạy thủ công ở chế độ săn cũng dùng cùng bộ thu thập. Hai bài Tino chỉ được cập nhật/xuất bản khi kiểm tra trang sản phẩm thành công; bài có lỗi tải hoặc phân tích được giữ để kiểm tra. Nếu toàn bộ RSS lỗi nhưng có trang sản phẩm được cấu hình, bot vẫn lưu và triển khai kết quả kiểm tra cùng trạng thái tạm giữ để ngừng quảng bá dữ liệu cũ; lỗi được ghi trong báo cáo. Nếu không có cả nguồn sản phẩm lẫn bài sản phẩm từng được xác minh, và toàn bộ RSS lỗi, bot dừng trước khi ghi. Bài sản phẩm cũ vẫn được hạ trạng thái khi quá 48 giờ, kể cả sau khi nguồn đã bị gỡ khỏi cấu hình. Workflow từ chối ghi đè khi nhánh đã có commit mới trong lúc nó đang chạy; hãy chạy lại từ commit mới.

Sau khi chạy thật, kiểm tra đủ các job **build → save-state → deploy**. Job `build` thành công riêng lẻ chưa có nghĩa website đã cập nhật. Không dựa vào commit do `GITHUB_TOKEN` tạo để kích hoạt một workflow Pages khác; workflow này triển khai artifact trực tiếp.

Workflow **Check live deal sources** kiểm tra nguồn thực tế trên GitHub runner trong pull request và trên `main` khi thay cấu hình hoặc mã thu thập; cũng có thể chạy thủ công. Kiểm tra này chỉ đạt khi tất cả trang sản phẩm được cấu hình đều đọc và xác minh thành công, cùng ít nhất một nguồn tin hoạt động. Lượt kiểm tra này dùng `--dry-run --count 4 --no-share`, chỉ có quyền đọc repository và không nhận secret. Log cho biết nguồn nào truy cập được và số bài dự kiến tạo/cập nhật; kết quả không thay thế một lượt xuất bản theo lịch.

### Biến cấu hình

Có thể đặt các biến trong **Settings → Secrets and variables → Actions → Variables**: `SITE_NAME`, `SITE_TAGLINE`, `SITE_BASE_URL`, `SITE_LANGUAGES`, `DEFAULT_LANG`, `MAX_SOURCE_AGE_DAYS`, `ENABLE_EDITORIAL_GUIDES`. Với máy cá nhân, đặt tương ứng trong `.env`. Biến môi trường đang có được ưu tiên hơn `.env`.

`MAX_SOURCE_AGE_DAYS` mặc định 30. `ENABLE_EDITORIAL_GUIDES=false` mặc định ẩn các khối TOP/so sánh và bài hướng dẫn viết sẵn đang chờ biên tập; chỉ bật sau khi kiểm tra các nhận định và điều kiện affiliate. `ARTICLES_PER_RUN` điều chỉnh lượt chạy bằng CLI; trên Actions sử dụng trường `count`, còn lịch tự động mặc định 4 bài mới.

Không cần `GEMINI_API_KEY` cho lịch săn deal. Hàm `SeoArticleWriter.generate_ai_draft()` dành cho lập trình viên tạo **bản nháp cần biên tập**, không được gọi từ lịch đăng bài. Nếu chủ động dùng hàm đó, chọn model hiện có trong tài khoản và tự quản lý chi phí API; có API key không làm bot tự chuyển sang viết bài AI.

### Nơi lưu code và nơi phục vụ website

GitHub repository lưu code; GitHub Pages là dịch vụ phục vụ web riêng với điều kiện sử dụng riêng. Trước khi dùng Pages cho mô hình tiếp thị liên kết, đối chiếu [giới hạn và mục đích sử dụng GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) với mô hình thực tế, hoặc hỏi GitHub nếu cần làm rõ. Không coi việc deploy thành công là xác nhận phù hợp mọi điều khoản. Có thể giữ code/bot trên GitHub và triển khai thư mục `docs/` lên dịch vụ lưu trữ phù hợp khác; khi đó cần thay job deploy tương ứng.

Tài liệu thao tác: [workflow Pages tùy chỉnh](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages), [lịch GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

## Duyệt bài và quản lý hết hạn

Dữ liệu cũ được giữ nguyên để xem lại nhưng có thể được đánh dấu **`needs_review`** vì chưa có bằng chứng nguồn hoặc lần duyệt. Bài mới từ RSS/Atom và WordPress JSON cũng vào hàng chờ này. Bài quá 30 ngày theo ngày nguồn/lần duyệt chuyển sang `needs_review`, **không tự kết luận hết hạn**. Chỉ `expires_at` đã biết hoặc thao tác của người quản trị mới đánh dấu `expired`.

Hai bài sản phẩm Tino được bộ thu thập cấu trúc kiểm tra trong mỗi lượt săn: chỉ xuất bản khi đọc và xác minh được các trường bắt buộc. Nút mua affiliate chỉ bật khi link đã cấu hình và chương trình được bật. Lỗi tải trang hoặc lỗi phân tích khiến bài bị giữ để kiểm tra; bot không tiếp tục quảng bá giá cũ như vừa được xác minh. Kỳ trả trước và tổng tiền phải được hiển thị cùng giá quy đổi theo tháng. Không đặt hạn giả cho gói sản phẩm không công bố thời điểm kết thúc. Mỗi lần dựng web cũng kiểm tra lần xác minh gần nhất: bài sản phẩm chưa được kiểm tra lại trong 48 giờ sẽ bị giữ với lý do `verification_stale`; đây không phải hạn kết thúc của ưu đãi.

Lấy `slug` từ `data/articles.json`, URL bài viết hoặc lệnh liệt kê nhanh không cần mạng:

```bash
python3 main.py --review-list
python3 main.py --review-list --status needs_review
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

- Xem log Actions và báo cáo `data/run_status.json` khi chạy thật bằng CLI: số nguồn thành công, bài mới, bài cập nhật, bài cần duyệt và bài hết hạn. Đối chiếu thêm `disabled_feeds` để biết nguồn nào đã tạm ngừng và lý do; chúng không phải nguồn đã đọc thành công. File báo cáo lượt chạy không chứa doanh thu affiliate.
- `feeds.results` ghi từng URL thực sự được thử: `provider`, `feed_index` (vị trí bắt đầu từ 1 trong cấu hình), `url`, `status`, `http_status` và số ứng viên `candidates` nếu đọc thành công. Lỗi có `error_stage` (`fetch`, `http` hoặc `parse`) và `error_type`; mã HTTP là `null` khi chưa nhận được phản hồi. URL báo cáo bỏ query/fragment/thông tin đăng nhập và giới hạn 500 ký tự; đối chiếu `provider` + `feed_index` với cấu hình để phân biệt các nguồn cùng đường dẫn. Log lỗi không chép nội dung phản hồi từ xa hoặc thông báo ngoại lệ thô. Một nguồn lỗi vẫn được đếm là thất bại và được thử lại ở lượt săn tiếp theo.
- Nếu không có bài mới, xem nguồn có bài ưu đãi đủ điều kiện trong 30 ngày gần nhất hay không. Không bổ sung bài giả để đủ chỉ tiêu `count`.
- Nếu không thấy link affiliate, chạy `--check`, kiểm tra placeholder, `affiliate_enabled` và trạng thái bài. Nếu deploy lỗi, xem lỗi Pages/environment hoặc thay đổi nhánh; không bỏ kiểm thử để ép xuất bản.
- Mặc định **không gửi Facebook/Telegram**. Chỉ khi chủ tài khoản chủ động cho phép và cấu hình tài khoản mới dùng cờ `--share`; workflow hiện luôn dùng `--no-share`.

### Rà soát nguồn và nội dung ngày 20/12/2026

RSS ChemiCloud trả HTTP 415 trong lượt chạy lúc 12:11 UTC, trong khi lượt trước lúc 04:57 UTC vẫn đọc đủ 13 nguồn. Chưa có bằng chứng về địa chỉ RSS thay thế. Nguồn được giữ trong cấu hình để kiểm tra lại; việc bổ sung chẩn đoán không có nghĩa lỗi phía nguồn đã được sửa. Xem kết quả mới nhất trong `data/run_status.json`, không dùng kết quả kiểm thử giả lập làm bằng chứng nguồn đang hoạt động.

`data/editorial_reviews.json` lưu quyết định, lý do và nguồn đối chiếu cho 22 bài chờ duyệt tại thời điểm rà soát. Chiến dịch HawkHost Cyber Monday được chuyển sang `expired` vì [thông báo chính thức](https://www.hawkhost.com/blog/2026-11-30-hawk-host-cyber-monday-sale/) ghi kết thúc ngày 07/12/2026; không suy đoán giờ hoặc múi giờ để tạo `expires_at`. 21 bài còn lại tiếp tục `needs_review`, gồm thông báo cũ, giveaway, nguồn giáo dục không chứng minh ưu đãi và nội dung thiếu điều kiện. Không bài nào được xuất bản thêm trong lượt rà soát này.

Các lý do riêng trong bản rà soát là quyết định biên tập thủ công: lượt nhập nguồn sau giữ trạng thái cần kiểm tra/hết hạn, kể cả khi nội dung nguồn thay đổi. Chỉ duyệt lại sau khi xác minh và sửa nội dung. Nhật ký rà soát là bản ghi tại thời điểm kiểm tra, không thay thế trạng thái hiện tại trong `data/articles.json` và không chứng minh hoa hồng hay chương trình affiliate đã được duyệt.

### Kiểm tra triển khai ngày 06/12/2026

Lượt kiểm tra nguồn thực tế phát hiện nhiều đường RSS cũ trả HTML, 404, chuyển hướng lỗi hoặc bị nhà cung cấp từ chối. Đã đổi RSS Vultr sang `https://blogs.vultr.com/rss.xml`; các nguồn còn lỗi được bỏ qua và báo trong log, không chặn những nguồn đang hoạt động.

Ba thông báo RackNerd mới từ LowEndBox/LowEndTalk đã được lưu ở `needs_review` với quyết định duyệt thủ công. Khi đối chiếu, [trang Black Friday](https://www.racknerd.com/BlackFriday/) đã chuyển sang [VPS Specials](https://www.racknerd.com/specials/) và [store Black Friday 2026](https://my.racknerd.com/index.php?language=english&rp=/store/black-friday-2026) ghi `0 Available`; giá trong thông báo cũ không còn khớp. Các lần quét tiếp theo giữ trạng thái này. Chỉ duyệt lại sau khi xác nhận nội dung bài, giá và tình trạng gói với nhà cung cấp.

Các file chính: `src/scraper.py` thu thập; `src/seo_writer.py` tạo nội dung dựa trên nguồn; `src/storage.py` lưu/cập nhật; `src/site_builder.py` dựng web; `main.py` điều phối và duyệt bài. Kiểm thử hồi quy chạy bằng `python3 -m unittest discover -s tests -v` trước khi thay đổi quy tắc lọc, affiliate hoặc xuất bản.
