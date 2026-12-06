from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from .models import Provider


@dataclass
class TopPickRow:
    rank: int
    provider_id: str
    provider_name: str
    badge_color: str
    best_for: Dict[str, str]
    price_label: Dict[str, str]
    specs: Dict[str, str]
    promo_badge: Dict[str, str]
    coupon_code: str = ""


TOP_5_PICKS: List[TopPickRow] = [
    TopPickRow(
        rank=1,
        provider_id="racknerd",
        provider_name="RackNerd",
        badge_color="#ea580c",
        best_for={
            "en": "Best Ultra-Cheap KVM VPS",
            "vi": "VPS KVM siêu rẻ (gia hạn giữ giá)",
            "es": "Mejor VPS KVM ultra económico",
            "de": "Bester Ultra-Budget KVM VPS",
            "ja": "最安クラスの格安KVM VPS",
        },
        price_label={
            "en": "From $11/yr (~$0.92/mo)",
            "vi": "Từ $11/năm (~23k/tháng)",
            "es": "Desde $11/año (~$0.92/mes)",
            "de": "Ab $11/Jahr (~$0,92/Mon.)",
            "ja": "年額$11〜（月約$0.92）",
        },
        specs={
            "en": "1–4GB RAM · KVM SSD · US/EU · Full Root",
            "vi": "1–4GB RAM · KVM SSD · Mỹ/Âu · Full Root",
            "es": "1–4GB RAM · KVM SSD · EE.UU./UE · Root",
            "de": "1–4GB RAM · KVM SSD · US/EU · Voller Root",
            "ja": "1–4GB RAM・KVM SSD・米国/欧州・Root権限",
        },
        promo_badge={
            "en": "Yearly Specials · WIN-30OFF",
            "vi": "Siêu sale năm · WIN-30OFF",
            "es": "Ofertas anuales · WIN-30OFF",
            "de": "Jahres-Deals · WIN-30OFF",
            "ja": "年額特価・WIN-30OFF",
        },
        coupon_code="WIN-30OFF",
    ),
    TopPickRow(
        rank=2,
        provider_id="hostinger",
        provider_name="Hostinger",
        badge_color="#7c3aed",
        best_for={
            "en": "Best WordPress & KVM VPS Value",
            "vi": "Tốt nhất cho WordPress & người mới",
            "es": "Mejor relación calidad/precio WP",
            "de": "Bestes Preis-Leistungs-Webhosting",
            "ja": "WordPress＆VPSコスパ最強",
        },
        price_label={
            "en": "From $2.99/mo",
            "vi": "Từ ~75k/tháng ($2.99)",
            "es": "Desde $2.99/mes",
            "de": "Ab 2,99 $/Mon.",
            "ja": "月額$2.99〜",
        },
        specs={
            "en": "NVMe · LiteSpeed · Free Domain · SG/US/EU",
            "vi": "NVMe · LiteSpeed · Tặng tên miền · Server SG",
            "es": "NVMe · LiteSpeed · Dominio gratis · EU/US",
            "de": "NVMe · LiteSpeed · Gratis Domain · DE/EU",
            "ja": "NVMe・LiteSpeed・無料ドメイン・SG拠点",
        },
        promo_badge={
            "en": "Up to 75% OFF",
            "vi": "Giảm tới 75%",
            "es": "Hasta 75% OFF",
            "de": "Bis zu 75% Rabatt",
            "ja": "最大75%OFF",
        },
    ),
    TopPickRow(
        rank=3,
        provider_id="cloudways",
        provider_name="Cloudways",
        badge_color="#2563eb",
        best_for={
            "en": "Best Managed Cloud (Agencies/Shops)",
            "vi": "Managed Cloud mạnh nhất cho Web lớn",
            "es": "Mejor Cloud Gestionado profesional",
            "de": "Bestes Managed Cloud Hosting",
            "ja": "高負荷サイト向けマネージドクラウド",
        },
        price_label={
            "en": "From $11/mo (Pay-as-you-go)",
            "vi": "Từ $11/tháng (trả theo giờ)",
            "es": "Desde $11/mes (por uso)",
            "de": "Ab $11/Mon. (Pay-as-you-go)",
            "ja": "月額$11〜（従量課金）",
        },
        specs={
            "en": "DigitalOcean / Vultr / AWS · Redis · Free Migration",
            "vi": "DigitalOcean / Vultr / AWS · Redis · Chuyển web free",
            "es": "DigitalOcean / Vultr / AWS · Redis · Migración gratis",
            "de": "DigitalOcean / Vultr / AWS · Redis · Gratis Umzug",
            "ja": "DigitalOcean・Vultr東京・AWS・移行無料",
        },
        promo_badge={
            "en": "Free Trial + Promo",
            "vi": "Dùng thử + Ưu đãi",
            "es": "Prueba gratis + Promo",
            "de": "Gratis Test + Deal",
            "ja": "無料体験＋割引",
        },
    ),
    TopPickRow(
        rank=4,
        provider_id="hetzner",
        provider_name="Hetzner",
        badge_color="#b91c1c",
        best_for={
            "en": "Best High-Performance Dev/n8n VPS",
            "vi": "VPS cấu hình khỏe chạy n8n/Docker",
            "es": "Mejor potencia/precio para devs & n8n",
            "de": "Testsieger DACH: NVMe Cloud & DSGVO",
            "ja": "開発者・Docker・n8n向け高性能VPS",
        },
        price_label={
            "en": "From €3.79/mo",
            "vi": "Từ €3.79/tháng (~105k)",
            "es": "Desde €3.79/mes",
            "de": "Ab 3,79 €/Mon.",
            "ja": "月額€3.79〜",
        },
        specs={
            "en": "2 vCPU · 4GB RAM · 40GB NVMe · 20TB Traffic",
            "vi": "2 vCPU · 4GB RAM · 40GB NVMe · 20TB Băng thông",
            "es": "2 vCPU · 4GB RAM · 40GB NVMe · 20TB Tráfico",
            "de": "2 vCPU · 4GB RAM · 40GB NVMe · 20TB Traffic",
            "ja": "2 vCPU・4GB RAM・40GB NVMe・20TB転送",
        },
        promo_badge={
            "en": "€20 Cloud Credit",
            "vi": "Tặng €20 Credit",
            "es": "€20 Crédito Gratis",
            "de": "20 € Startguthaben",
            "ja": "€20 無料クレジット",
        },
    ),
    TopPickRow(
        rank=5,
        provider_id="azdigi",
        provider_name="AZDIGI",
        badge_color="#1e40af",
        best_for={
            "en": "Best Vietnam & SE Asia NVMe Host",
            "vi": "Hosting NVMe tốc độ số 1 tại Việt Nam",
            "es": "Mejor Hosting NVMe en Vietnam/Asia",
            "de": "Bestes NVMe Hosting in Vietnam/Asien",
            "ja": "ベトナム・東南アジア最速NVMe",
        },
        price_label={
            "en": "From ~$1.20/mo",
            "vi": "Từ 29.000đ/tháng",
            "es": "Desde ~$1.20/mes",
            "de": "Ab ~1,20 $/Mon.",
            "ja": "月額約$1.20〜",
        },
        specs={
            "en": "100% NVMe RAID-10 · LiteSpeed · Daily Backup",
            "vi": "100% NVMe RAID-10 · LiteSpeed · Backup mỗi ngày",
            "es": "100% NVMe RAID-10 · LiteSpeed · Backups diarios",
            "de": "100% NVMe RAID-10 · LiteSpeed · Tägliches Backup",
            "ja": "100% NVMe RAID-10・LiteSpeed・毎日バックアップ",
        },
        promo_badge={
            "en": "Up to 40% OFF",
            "vi": "Giảm tới 40%",
            "es": "Hasta 40% OFF",
            "de": "Bis zu 40% Rabatt",
            "ja": "最大40%OFF",
        },
    ),
]


MONTH_NAMES = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "vi": ["Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4", "Tháng 5", "Tháng 6", "Tháng 7", "Tháng 8", "Tháng 9", "Tháng 10", "Tháng 11", "Tháng 12"],
    "es": ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"],
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"],
    "ja": ["1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"],
}

TABLE_UI = {
    "en": {
        "heading": "🏆 Top 5 Best Hosting & VPS Deals — {month_year}",
        "sub": "Hand-picked high-value servers verified active today. Click any deal to lock in promotional pricing.",
        "verified": "✓ Verified Active Today",
        "col_provider": "Provider",
        "col_best_for": "Best For",
        "col_price": "Starting Price",
        "col_specs": "Key Specs",
        "col_promo": "Active Deal",
        "col_action": "Action",
        "btn": "Claim Deal →",
        "guides_label": "📚 High-Intent Buying Guides:",
    },
    "vi": {
        "heading": "🏆 Bảng So Sánh Top 5 Hosting & VPS Đáng Mua Nhất {month_year}",
        "sub": "Chọn lọc 5 nhà cung cấp cấu hình ngon, giá hời và đã kiểm tra còn hiệu lực hôm nay.",
        "verified": "✓ Đã kiểm tra hôm nay",
        "col_provider": "Nhà cung cấp",
        "col_best_for": "Phù hợp nhất cho",
        "col_price": "Giá ưu đãi",
        "col_specs": "Cấu hình nổi bật",
        "col_promo": "Khuyến mãi",
        "col_action": "Đăng ký",
        "btn": "Nhận Ưu Đãi →",
        "guides_label": "📚 Cẩm nang chọn mua & so sánh chi tiết:",
    },
    "es": {
        "heading": "🏆 Top 5 Mejores Ofertas Hosting y VPS — {month_year}",
        "sub": "Comparativa verificada hoy con los mejores precios y rendimiento en servidores.",
        "verified": "✓ Verificado hoy",
        "col_provider": "Proveedor",
        "col_best_for": "Ideal para",
        "col_price": "Precio desde",
        "col_specs": "Especificaciones",
        "col_promo": "Oferta activa",
        "col_action": "Acción",
        "btn": "Ver Oferta →",
        "guides_label": "📚 Guías de compra y comparativas:",
    },
    "de": {
        "heading": "🏆 Top 5 Hosting & VPS Deals im {month_year}",
        "sub": "Handverlesener Vergleich der besten Server-Angebote – heute aktiv geprüft.",
        "verified": "✓ Heute geprüft",
        "col_provider": "Anbieter",
        "col_best_for": "Ideal für",
        "col_price": "Ab Preis",
        "col_specs": "Top-Specs",
        "col_promo": "Aktion",
        "col_action": "Link",
        "btn": "Zum Deal →",
        "guides_label": "📚 Kaufberatungen & Vergleiche:",
    },
    "ja": {
        "heading": "🏆 {month_year} おすすめHosting・VPSトップ5比較",
        "sub": "本日時点で有効な高コスパサーバーと割引セールを厳選比較しました。",
        "verified": "✓ 本日動作確認済み",
        "col_provider": "サービス名",
        "col_best_for": "おすすめ用途",
        "col_price": "最安料金",
        "col_specs": "主なスペック",
        "col_promo": "実施中セール",
        "col_action": "申込",
        "btn": "割引を見る →",
        "guides_label": "📚 徹底比較・選び方ガイド:",
    },
}


def format_month_year(lang: str, year: int, month: int) -> str:
    names = MONTH_NAMES.get(lang, MONTH_NAMES["en"])
    m_name = names[max(0, min(11, month - 1))]
    if lang == "ja":
        return f"{year}年{m_name}"
    if lang == "vi":
        return f"{m_name}/{year}"
    return f"{m_name} {year}"


def _aff(providers_map: Dict[str, Provider], pid: str, fallback: str) -> str:
    p = providers_map.get(pid)
    if p and p.affiliate_url and "THAY_MA_CUA_BAN" not in p.affiliate_url:
        return p.affiliate_url
    return fallback


def build_evergreen_guides(
    lang: str,
    year: int,
    providers_map: Dict[str, Provider],
) -> List[Dict[str, str]]:
    """Return the 3 high-intent evergreen SEO money guides localized for `lang`."""
    u_rn = _aff(providers_map, "racknerd", "https://my.racknerd.com/")
    u_ho = _aff(providers_map, "hostinger", "https://hostinger.com/")
    u_cw = _aff(providers_map, "cloudways", "https://www.cloudways.com/")
    u_hz = _aff(providers_map, "hetzner", "https://hetzner.cloud/")
    u_vu = _aff(providers_map, "vultr", "https://www.vultr.com/")
    u_az = _aff(providers_map, "azdigi", "https://azdigi.com/")
    u_co = _aff(providers_map, "contabo", "https://www.contabo.com/")

    if lang == "vi":
        return [
            {
                "slug": "best-cheap-vps",
                "short_label": f"Top VPS Giá Rẻ {year}",
                "badge": "Cẩm nang SEO · VPS",
                "title": f"Top 5 VPS Giá Rẻ Tốt Nhất {year} (Chỉ Từ $11/Năm — Cấu Hình Khỏe)",
                "meta_description": f"So sánh chi tiết Top 5 VPS giá rẻ đáng mua nhất {year}: RackNerd $11/năm, Hetzner €3.79, Contabo, Hostinger KVM & Vultr kèm link giảm giá.",
                "body_html": f"""
<p>Nếu bạn đang tìm một máy chủ <strong>VPS giá rẻ dưới 100.000đ/tháng</strong> để chạy website WordPress, treo bot Python, VPN cá nhân hay học Linux, danh sách dưới đây chọn lọc 5 nhà cung cấp có tỷ lệ <strong>hiệu năng / giá tiền tốt nhất năm {year}</strong>.</p>
<h2>Bảng so sánh nhanh Top 5 VPS giá rẻ {year}</h2>
<div class="table-scroll"><table class="cmp-table">
<thead><tr><th>Nhà cung cấp</th><th>Giá khởi điểm</th><th>Điểm mạnh nhất</th><th>Link ưu đãi</th></tr></thead>
<tbody>
<tr><td><strong>RackNerd</strong></td><td>Từ $11/năm (~23k/tháng)</td><td>Gia hạn giữ nguyên giá, có mã <code>WIN-30OFF</code></td><td><a class="btn-table" href="{u_rn}" target="_blank" rel="nofollow sponsored noopener">Săn deal →</a></td></tr>
<tr><td><strong>Hetzner Cloud</strong></td><td>Từ €3.79/tháng</td><td>2 vCPU, 4GB RAM, NVMe, 20TB traffic, có server Singapore</td><td><a class="btn-table" href="{u_hz}" target="_blank" rel="nofollow sponsored noopener">Nhận €20 →</a></td></tr>
<tr><td><strong>Hostinger KVM</strong></td><td>Từ $4.99/tháng</td><td>AMD EPYC NVMe, cài n8n/WordPress 1 click, dễ dùng nhất</td><td><a class="btn-table" href="{u_ho}" target="_blank" rel="nofollow sponsored noopener">Giảm 75% →</a></td></tr>
<tr><td><strong>Contabo</strong></td><td>Từ ~$5.50/tháng</td><td>RAM &amp; ổ cứng NVMe siêu lớn trong tầm giá</td><td><a class="btn-table" href="{u_co}" target="_blank" rel="nofollow sponsored noopener">Xem gói →</a></td></tr>
<tr><td><strong>Vultr</strong></td><td>Từ $5/tháng</td><td>Tính tiền theo giờ, cụm máy chủ Singapore &amp; Tokyo cực mượt</td><td><a class="btn-table" href="{u_vu}" target="_blank" rel="nofollow sponsored noopener">Đăng ký →</a></td></tr>
</tbody></table></div>
<h2>1. RackNerd — Vua VPS giá rẻ dưới $15/năm</h2>
<p>RackNerd nổi tiếng toàn cầu trên LowEndBox nhờ các gói KVM VPS chỉ từ <strong>$11–$15/năm</strong> và đặc biệt là <strong>gia hạn năm sau vẫn giữ nguyên giá khuyến mãi</strong>. Rất phù hợp để chạy bot tự động, làm server test, proxy/VPN hoặc blog nhỏ.</p>
<h2>2. Hetzner Cloud — Cấu hình mạnh nhất tầm giá €4/tháng</h2>
<p>Với chưa tới €4/tháng bạn đã có 2 vCPU, 4GB RAM và ổ NVMe chuẩn Đức, lại hỗ trợ cả cụm Singapore tốc độ cao về Việt Nam. Đăng ký mới qua link giới thiệu còn nhận ngay <strong>€20 Cloud Credit</strong>.</p>
<h2>3. Kết luận: Nên chọn VPS nào?</h2>
<ul>
  <li><strong>Ngân sách siêu tiết kiệm (dưới 300k/năm):</strong> Chọn ngay <a href="{u_rn}" target="_blank" rel="nofollow sponsored noopener">RackNerd</a>.</li>
  <li><strong>Cần RAM 4GB+ chạy Docker, web lớn:</strong> Chọn <a href="{u_hz}" target="_blank" rel="nofollow sponsored noopener">Hetzner Cloud</a> hoặc <a href="{u_ho}" target="_blank" rel="nofollow sponsored noopener">Hostinger KVM</a>.</li>
  <li><strong>Cần mạng ổn định về Việt Nam không lo đứt cáp:</strong> Tham khảo thêm <a href="{u_az}" target="_blank" rel="nofollow sponsored noopener">AZDIGI NVMe</a>.</li>
</ul>""",
            },
            {
                "slug": "best-vps-for-n8n-wordpress",
                "short_label": f"VPS cho n8n & WordPress {year}",
                "badge": "Cẩm nang SEO · n8n / WP",
                "title": f"Top VPS Chạy n8n, Docker & WordPress Mượt Nhất {year} (Giá Rẻ, Cài 1 Click)",
                "meta_description": f"Gợi ý 4 nhà cung cấp VPS tốt nhất {year} để tự host n8n automation, Docker, Bot AI và WordPress tốc độ cao với chi phí tối ưu nhất.",
                "body_html": f"""
<p>Tự host <strong>n8n (tự động hóa AI)</strong>, <strong>Docker</strong> hay <strong>WordPress</strong> trên VPS riêng giúp bạn tiết kiệm 80% chi phí so với gói Cloud trả phí hàng tháng và không bị giới hạn số lượng workflow.</p>
<h2>Cấu hình tối thiểu để chạy mượt n8n &amp; WordPress</h2>
<ul>
  <li><strong>n8n + Docker cơ bản:</strong> Tối thiểu 2GB RAM, 1–2 vCPU, ổ cứng SSD/NVMe 20GB+.</li>
  <li><strong>WordPress + WooCommerce nhiều lượt truy cập:</strong> Tối thiểu 2–4GB RAM, hỗ trợ LiteSpeed hoặc Nginx + Redis.</li>
</ul>
<h2>Top 4 lựa chọn tốt nhất năm {year}</h2>
<div class="table-scroll"><table class="cmp-table">
<thead><tr><th>Nhà cung cấp</th><th>Ưu điểm nổi bật cho n8n / WordPress</th><th>Khuyến mãi</th><th>Link</th></tr></thead>
<tbody>
<tr><td><strong>Hostinger KVM</strong></td><td>Có sẵn <strong>Template n8n 1-click</strong> cài xong trong 2 phút không cần gõ lệnh!</td><td>Giảm tới 75%</td><td><a class="btn-table" href="{u_ho}" target="_blank" rel="nofollow sponsored noopener">Nhận ưu đãi →</a></td></tr>
<tr><td><strong>Hetzner Cloud</strong></td><td>4GB RAM + 40GB NVMe giá chỉ từ €3.79/tháng, chạy 20+ container Docker cực mượt.</td><td>Tặng €20 Credit</td><td><a class="btn-table" href="{u_hz}" target="_blank" rel="nofollow sponsored noopener">Nhận €20 →</a></td></tr>
<tr><td><strong>Cloudways</strong></td><td>Tốt nhất cho WordPress chuyên nghiệp: không cần biết Linux, sẵn Redis &amp; Backup.</td><td>Free Trial + Promo</td><td><a class="btn-table" href="{u_cw}" target="_blank" rel="nofollow sponsored noopener">Dùng thử →</a></td></tr>
<tr><td><strong>RackNerd</strong></td><td>Gói 2GB–3GB RAM giá chỉ ~$20–$30/năm, siêu tiết kiệm cho n8n cá nhân &amp; bot Python.</td><td>Siêu sale năm</td><td><a class="btn-table" href="{u_rn}" target="_blank" rel="nofollow sponsored noopener">Xem deal →</a></td></tr>
</tbody></table></div>
<h2>Khuyến nghị nhanh</h2>
<p>Nếu bạn <strong>không rành dòng lệnh Linux</strong> và muốn bấm 1 nút là có sẵn n8n chạy HTTPS luôn, hãy chọn <a href="{u_ho}" target="_blank" rel="nofollow sponsored noopener"><strong>Hostinger KVM VPS</strong></a>. Nếu bạn cần nhiều RAM nhất với giá rẻ nhất, chọn <a href="{u_hz}" target="_blank" rel="nofollow sponsored noopener"><strong>Hetzner Cloud</strong></a>.</p>""",
            },
            {
                "slug": "hostinger-vs-cloudways",
                "short_label": f"Hostinger vs Cloudways {year}",
                "badge": "So sánh đối đầu · VS",
                "title": f"So Sánh Hostinger vs Cloudways {year}: Tốc Độ, Giá Tiền — Nên Chọn Bên Nào?",
                "meta_description": f"Đặt lên bàn cân Hostinger và Cloudways năm {year}: so sánh chi tiết giá bán, hiệu năng WordPress, hỗ trợ kỹ thuật và lời khuyên chọn đúng nhu cầu.",
                "body_html": f"""
<p><strong>Hostinger</strong> và <strong>Cloudways</strong> là hai cái tên được tìm kiếm nhiều nhất khi xây dựng website WordPress kiếm tiền Affiliate hoặc bán hàng. Tuy nhiên, mỗi bên lại sinh ra cho một tệp người dùng hoàn toàn khác nhau.</p>
<h2>Bảng so sánh trực diện Hostinger vs Cloudways ({year})</h2>
<div class="table-scroll"><table class="cmp-table">
<thead><tr><th>Tiêu chí</th><th>Hostinger</th><th>Cloudways</th></tr></thead>
<tbody>
<tr><td><strong>Giá khởi điểm</strong></td><td>Từ $2.99/tháng (giảm tới 75%)</td><td>Từ $11/tháng (tính theo giờ)</td></tr>
<tr><td><strong>Mô hình hạ tầng</strong></td><td>Shared LiteSpeed / KVM VPS riêng</td><td>Managed Cloud (DigitalOcean, Vultr, AWS, GCP)</td></tr>
<tr><td><strong>Tên miền miễn phí</strong></td><td>Có (miễn phí năm đầu)</td><td>Không</td></tr>
<tr><td><strong>Hiệu năng chịu tải lớn</strong></td><td>Tốt (blog, web vừa &amp; nhỏ)</td><td>Xuất sắc (WooCommerce, web traffic lớn)</td></tr>
<tr><td><strong>Bảng điều khiển</strong></td><td>hPanel siêu dễ dùng cho người mới</td><td>Cloudways Panel chuyên nghiệp (Staging, Redis)</td></tr>
<tr><td><strong>Link nhận ưu đãi</strong></td><td><a class="btn-table" href="{u_ho}" target="_blank" rel="nofollow sponsored noopener">Giảm 75% Hostinger →</a></td><td><a class="btn-table" href="{u_cw}" target="_blank" rel="nofollow sponsored noopener">Dùng thử Cloudways →</a></td></tr>
</tbody></table></div>
<h2>Khi nào nên chọn Hostinger?</h2>
<ul>
  <li>Ngân sách khởi đầu dưới $50/năm nhưng muốn chạy nhiều website cùng lúc.</li>
  <li>Muốn được tặng tên miền miễn phí năm đầu và giao diện hPanel cực dễ làm quen.</li>
</ul>
<h2>Khi nào nên chọn Cloudways?</h2>
<ul>
  <li>Website đã có doanh thu hoặc chạy WooCommerce/SaaS cần tốc độ phản hồi cực nhanh và ổn định tuyệt đối.</li>
  <li>Muốn trả tiền theo tháng linh hoạt (không phải đóng cục 2–4 năm) và muốn tự chọn server DigitalOcean/Vultr Singapore hoặc AWS.</li>
</ul>""",
            },
        ]

    # Default / English + localized headers for ES/DE/JA
    titles_map = {
        "en": (
            (f"Best Cheap VPS {year}", f"Top 5 Best Cheap VPS Hosting in {year} (Starting at $11/Year)", f"Compare the 5 best budget VPS providers in {year}: RackNerd ($11/yr), Hetzner (€3.79/mo), Hostinger KVM, Contabo & Vultr with active promo links."),
            (f"Best VPS for n8n & WP {year}", f"Best VPS for n8n, Docker & WordPress in {year} (Fast & 1-Click Setup)", f"Top 4 affordable VPS hosts in {year} for self-hosting n8n AI workflows, Docker containers and high-speed WordPress websites."),
            (f"Hostinger vs Cloudways {year}", f"Hostinger vs Cloudways ({year}): Speed, Pricing & Which One Wins?", f"Unbiased Hostinger vs Cloudways comparison for {year}. Compare real pricing, WordPress speed, scalability, and active promo codes."),
        ),
        "es": (
            (f"Mejores VPS Baratos {year}", f"Top 5 Mejores VPS Baratos en {year} (Desde $11/Año — NVMe y Root)", f"Compara los 5 mejores servidores VPS económicos en {year}: RackNerd, Hetzner, Hostinger KVM, Contabo y Vultr con descuentos activos."),
            (f"Mejor VPS para n8n y WP {year}", f"Mejor VPS para n8n, Docker y WordPress en {year} (Instalación en 1 Clic)", f"Los 4 mejores VPS para alojar n8n automation, Docker y WordPress rápido al menor coste en {year}."),
            (f"Hostinger vs Cloudways {year}", f"Hostinger vs Cloudways ({year}): Velocidad, Precios y Cuál Elegir", f"Comparativa real entre Hostinger y Cloudways en {year}: precios, rendimiento WordPress y enlaces con descuento."),
        ),
        "de": (
            (f"Günstige VPS {year}", f"Top 5 Günstige VPS Server {year} (Ab $11/Jahr — NVMe & Root)", f"Vergleich der 5 besten günstigen VPS-Anbieter {year}: RackNerd, Hetzner Cloud (€3,79), Hostinger KVM, Contabo & Vultr."),
            (f"Bester VPS für n8n & WP {year}", f"Bester VPS für n8n, Docker & WordPress {year} (Schnell & 1-Klick)", f"Die 4 besten VPS für Self-Hosting von n8n Automation, Docker und WordPress im Jahr {year}."),
            (f"Hostinger vs Cloudways {year}", f"Hostinger vs Cloudways ({year}): Speed, Preise & Fazit im Vergleich", f"Ehrlicher Vergleich Hostinger vs Cloudways {year}: Leistung, Preise, Skalierbarkeit und aktuelle Rabattlinks."),
        ),
        "ja": (
            (f"格安VPSおすすめ {year}", f"{year}年 格安海外VPSおすすめ5選（年額$11〜・NVMe対応）", f"{year}年最新のコスパ最強格安VPS5社を比較：RackNerd・Hetzner・Hostinger KVM・Contabo・Vultrの割引リンク付き。"),
            (f"n8n・WP向けVPS {year}", f"n8n・Docker・WordPressに最適な格安VPSおすすめ4選（{year}年）", f"n8nのセルフホストやDocker、高速WordPress運用に最適な高コスパVPS4社を厳選比較。"),
            (f"Hostinger vs Cloudways {year}", f"Hostinger vs Cloudways 徹底比較（{year}年）：速度・料金・どちらを選ぶべき？", f"WordPress運用で人気のHostingerとCloudwaysを料金・速度・拡張性で徹底比較。"),
        ),
    }

    t1, t2, t3 = titles_map.get(lang, titles_map["en"])
    return [
        {
            "slug": "best-cheap-vps",
            "short_label": t1[0],
            "badge": "Evergreen Guide · VPS",
            "title": t1[1],
            "meta_description": t1[2],
            "body_html": f"""
<p>Looking for a reliable <strong>cheap VPS under $5/month</strong> for WordPress, n8n workflows, Docker apps, or a personal VPN? Below are the top 5 highest price-to-performance VPS hosts verified in {year}.</p>
<h2>Quick Comparison: Top 5 Cheap VPS Providers ({year})</h2>
<div class="table-scroll"><table class="cmp-table">
<thead><tr><th>Provider</th><th>Starting Price</th><th>Standout Advantage</th><th>Promo Link</th></tr></thead>
<tbody>
<tr><td><strong>RackNerd</strong></td><td>From $11/year</td><td>Recurring low renewal price + code <code>WIN-30OFF</code></td><td><a class="btn-table" href="{u_rn}" target="_blank" rel="nofollow sponsored noopener">Claim Deal →</a></td></tr>
<tr><td><strong>Hetzner Cloud</strong></td><td>From €3.79/mo</td><td>2 vCPU, 4GB RAM, 40GB NVMe, 20TB traffic (EU/US/SG)</td><td><a class="btn-table" href="{u_hz}" target="_blank" rel="nofollow sponsored noopener">Get €20 Credit →</a></td></tr>
<tr><td><strong>Hostinger KVM</strong></td><td>From $4.99/mo</td><td>AMD EPYC NVMe + 1-click n8n &amp; Docker templates</td><td><a class="btn-table" href="{u_ho}" target="_blank" rel="nofollow sponsored noopener">Up to 75% OFF →</a></td></tr>
<tr><td><strong>Contabo</strong></td><td>From ~$5.50/mo</td><td>Massive RAM &amp; NVMe disk quota per dollar</td><td><a class="btn-table" href="{u_co}" target="_blank" rel="nofollow sponsored noopener">View Plans →</a></td></tr>
<tr><td><strong>Vultr</strong></td><td>From $5/mo</td><td>32+ global data centers (US, EU, Tokyo, Singapore)</td><td><a class="btn-table" href="{u_vu}" target="_blank" rel="nofollow sponsored noopener">Get Started →</a></td></tr>
</tbody></table></div>
<h2>1. RackNerd — Unbeatable Yearly Budget KVM VPS</h2>
<p>RackNerd consistently offers recurring annual KVM VPS specials around <strong>$11–$15/year</strong>, locking in your renewal pricing year after year. Ideal for lightweight apps, Python bots, VPNs, and staging sites.</p>
<h2>2. Hetzner Cloud — Best Raw Performance per Dollar</h2>
<p>With German engineering, 20TB bandwidth, and data centers in Germany, Finland, the US, and Singapore, Hetzner delivers 2–3x more compute than hyperscalers. New users via referral also receive <strong>€20 free Cloud credit</strong>.</p>
<h2>Which Cheap VPS Should You Buy?</h2>
<ul>
  <li><strong>Lowest total yearly cost:</strong> Choose <a href="{u_rn}" target="_blank" rel="nofollow sponsored noopener"><strong>RackNerd</strong></a>.</li>
  <li><strong>Best RAM/CPU power for Docker &amp; production apps:</strong> Choose <a href="{u_hz}" target="_blank" rel="nofollow sponsored noopener"><strong>Hetzner Cloud</strong></a>.</li>
  <li><strong>Easiest beginner VPS panel with 1-click apps:</strong> Choose <a href="{u_ho}" target="_blank" rel="nofollow sponsored noopener"><strong>Hostinger KVM</strong></a>.</li>
</ul>""",
        },
        {
            "slug": "best-vps-for-n8n-wordpress",
            "short_label": t2[0],
            "badge": "Evergreen Guide · n8n & WP",
            "title": t2[1],
            "meta_description": t2[2],
            "body_html": f"""
<p>Self-hosting <strong>n8n AI automation</strong>, <strong>Docker stacks</strong>, or <strong>WordPress</strong> on your own VPS cuts monthly SaaS fees by up to 80% while giving you unlimited executions and full data privacy.</p>
<h2>Recommended Specs</h2>
<ul>
  <li><strong>n8n + Docker:</strong> 2GB–4GB RAM, 2 vCPU, NVMe SSD.</li>
  <li><strong>WordPress / WooCommerce:</strong> 2GB+ RAM with LiteSpeed or Nginx + Redis caching.</li>
</ul>
<h2>Top 4 VPS Hosts for n8n &amp; WordPress ({year})</h2>
<div class="table-scroll"><table class="cmp-table">
<thead><tr><th>Provider</th><th>Why It Excels</th><th>Offer</th><th>Link</th></tr></thead>
<tbody>
<tr><td><strong>Hostinger KVM</strong></td><td>Built-in <strong>1-click n8n &amp; Docker templates</strong> — live in 2 minutes!</td><td>Up to 75% OFF</td><td><a class="btn-table" href="{u_ho}" target="_blank" rel="nofollow sponsored noopener">Claim Deal →</a></td></tr>
<tr><td><strong>Hetzner Cloud</strong></td><td>4GB RAM NVMe from €3.79/mo — runs 20+ Docker services effortlessly.</td><td>€20 Credit</td><td><a class="btn-table" href="{u_hz}" target="_blank" rel="nofollow sponsored noopener">Get €20 →</a></td></tr>
<tr><td><strong>Cloudways</strong></td><td>Zero server admin for WordPress: pre-tuned Redis, Varnish &amp; backups.</td><td>Free Trial</td><td><a class="btn-table" href="{u_cw}" target="_blank" rel="nofollow sponsored noopener">Try Free →</a></td></tr>
<tr><td><strong>RackNerd</strong></td><td>2GB–3GB KVM VPS specials around $20–$30/year for personal bots.</td><td>Yearly Sale</td><td><a class="btn-table" href="{u_rn}" target="_blank" rel="nofollow sponsored noopener">View Deal →</a></td></tr>
</tbody></table></div>
<h2>Bottom Line</h2>
<p>Want the fastest no-code setup for n8n? Go with <a href="{u_ho}" target="_blank" rel="nofollow sponsored noopener"><strong>Hostinger KVM</strong></a>. Want maximum raw power for Docker? Pick <a href="{u_hz}" target="_blank" rel="nofollow sponsored noopener"><strong>Hetzner Cloud</strong></a>. Running revenue-generating WordPress stores? <a href="{u_cw}" target="_blank" rel="nofollow sponsored noopener"><strong>Cloudways</strong></a> saves hours of sysadmin work.</p>""",
        },
        {
            "slug": "hostinger-vs-cloudways",
            "short_label": t3[0],
            "badge": "Comparison · VS",
            "title": t3[1],
            "meta_description": t3[2],
            "body_html": f"""
<p><strong>Hostinger</strong> and <strong>Cloudways</strong> are two of the highest-rated WordPress hosting platforms globally—but they solve completely different stages of website growth.</p>
<h2>Head-to-Head Comparison ({year})</h2>
<div class="table-scroll"><table class="cmp-table">
<thead><tr><th>Feature</th><th>Hostinger</th><th>Cloudways</th></tr></thead>
<tbody>
<tr><td><strong>Starting Price</strong></td><td>From $2.99/mo (up to 75% off)</td><td>From $11/mo (hourly billing)</td></tr>
<tr><td><strong>Infrastructure</strong></td><td>Shared LiteSpeed / KVM VPS</td><td>Managed Cloud (DigitalOcean, Vultr, AWS, GCP)</td></tr>
<tr><td><strong>Free Domain</strong></td><td>Yes (1st year)</td><td>No</td></tr>
<tr><td><strong>High-Traffic Scaling</strong></td><td>Good for blogs &amp; small sites</td><td>Elite (1-click vertical scaling &amp; Redis)</td></tr>
<tr><td><strong>Ease of Use</strong></td><td>Beginner-friendly hPanel</td><td>Pro Cloudways Dashboard (1-click staging)</td></tr>
<tr><td><strong>Active Promo</strong></td><td><a class="btn-table" href="{u_ho}" target="_blank" rel="nofollow sponsored noopener">Hostinger 75% OFF →</a></td><td><a class="btn-table" href="{u_cw}" target="_blank" rel="nofollow sponsored noopener">Cloudways Free Trial →</a></td></tr>
</tbody></table></div>
<h2>Choose Hostinger If…</h2>
<ul>
  <li>You are launching new blogs, affiliate sites, or portfolios on a tight budget.</li>
  <li>You want a free domain, email hosting, and LiteSpeed speed out of the box.</li>
</ul>
<h2>Choose Cloudways If…</h2>
<ul>
  <li>You run WooCommerce stores, agency client sites, or high-traffic content sites.</li>
  <li>You want pay-as-you-go flexibility on DigitalOcean, Vultr, AWS, or Google Cloud without managing Linux.</li>
</ul>""",
        },
    ]
