"""Public information pages describing the site's actual publishing practices.

Copy is plain text. The builder escapes it and creates navigation separately.
"""

from dataclasses import dataclass


CONTACT_URL = "https://github.com/quocdi/hosting-deals/issues"
INFO_UPDATED_AT = "2026-12-08"
INFO_PAGE_SLUGS = ("about", "editorial-policy", "privacy", "contact")


@dataclass(frozen=True)
class InfoPage:
    slug: str
    title: str
    description: str
    sections: tuple[tuple[str, tuple[str, ...]], ...]


# Each page contains a title, a short description, and sections of plain text.
_CONTENT = {
    "en": {
        "about": (
            "About {site_name}",
            "What {site_name} publishes and how to use its hosting and VPS listings.",
            (
                ("What this site does", (
                    "{site_name} collects hosting and VPS offers from published sources and prepares short summaries with links to the originals. Listings show the plan, specifications and billing terms that the source provides.",
                    "When an offer has been checked against its source, the page shows the check time. A listed monthly equivalent can require a longer upfront payment; read the billing commitment before comparing prices.",
                )),
                ("Before you order", (
                    "This site is an information publisher. Orders, payment, account access and hosting support are handled by the provider you visit. Confirm availability, the final amount, taxes and renewal terms there.",
                    "Listings are not performance benchmarks or a promise that a plan suits every project. Coverage depends on the sources available to us. Read our editorial and affiliate policy for the publication process and how links can support this site.",
                )),
            ),
        ),
        "editorial-policy": (
            "Editorial & affiliate policy",
            "How offers are sourced, checked and presented, and how affiliate links work on {site_name}.",
            (
                ("Sources and publication", (
                    "We collect announcements and product details from published sources. Short summaries link to the original page. Automated checks help collect and refresh information; material that has not cleared the publication checks is held for review.",
                    "A checked label refers to the listed source details at the displayed time. It does not mean we completed a purchase, tested the service or confirmed live stock. Older pages may remain accessible with a review or expired notice while their affiliate purchase links are removed.",
                )),
                ("Prices and conditions", (
                    "A monthly equivalent and an amount payable each month are different. Where a source specifies an upfront term, the listing includes that commitment and total. Renewal prices, taxes, coupons and end dates are stated only when supported by the source; an absent coupon box does not mean a coupon is unnecessary.",
                    "Prices and availability can change after a check. Confirm the exact plan, final charge, renewal price and applicable conditions on the provider's checkout page before paying.",
                )),
                ("Affiliate links", (
                    "Some links are affiliate links. {site_name} may receive a commission when a referred purchase meets the provider's or network's conditions. Tracking, eligibility and payment are determined by that program; a click alone does not guarantee commission.",
                    "An affiliate link is not a promise of an extra discount or a recommendation based on hands-on testing. We use configured program links for the matching provider and label them near the offer link. Providers set the product prices and terms.",
                )),
                ("Corrections", (
                    "If a price, condition or link appears wrong, use the Contact page to send the article URL and a public source for the correction. We can revise or hold a listing when its details cannot be confirmed.",
                )),
            ),
        ),
        "privacy": (
            "Privacy",
            "How this static website, external offer links and public feedback handle information.",
            (
                ("On this website", (
                    "The current site serves static pages. It has no visitor account system, checkout, comment form or on-site feedback form. Search and category filtering run in your browser; the site's search code does not send your query to a server.",
                    "The current site code does not include analytics scripts, advertising pixels or its own cookie or browser-storage tracking. Copying a coupon asks the browser to write that code to the clipboard only when you press the copy button.",
                )),
                ("Hosting and external links", (
                    "The service delivering these pages may process technical request information, such as an IP address, under its own policies. This is separate from the search and filtering code on this site.",
                    "Offer links take you to independent providers or affiliate networks. They may use cookies or other tracking to attribute referrals and operate their services. Their privacy and purchase policies apply after you leave this site.",
                )),
                ("Public feedback", (
                    "Our Contact page links to GitHub Issues. Feedback there is public and is handled by GitHub under its policies. Do not submit passwords, verification codes, payment details or private order information. Use the provider's private support channel for account and billing matters.",
                    "For a question about this site's information practices, use the Contact page without posting sensitive personal information.",
                )),
            ),
        ),
        "contact": (
            "Contact & corrections",
            "Report an incorrect price, expired offer or broken link through our public GitHub issue tracker.",
            (
                ("Send public feedback", (
                    "Use the GitHub Issues link below to report an incorrect price, expired offer, broken link or editorial question. Include the article URL, what needs changing and a public source if available.",
                    "This is a public issue tracker, not a private message. GitHub may ask you to sign in. Do not post passwords, one-time codes, payment details or private account or order information.",
                )),
                ("Purchase and hosting support", (
                    "For an order, refund, hosting account or service problem, contact the provider directly through its own support channel. {site_name} does not process orders or manage provider accounts.",
                )),
            ),
        ),
    },
    "vi": {
        "about": (
            "Giới thiệu {site_name}",
            "Nội dung {site_name} đăng tải và cách đọc thông tin các gói Hosting, VPS.",
            (
                ("Website này làm gì?", (
                    "{site_name} tổng hợp ưu đãi Hosting và VPS từ các nguồn đã công bố, viết bản tóm tắt ngắn và dẫn về nguồn gốc. Bài đăng nêu gói dịch vụ, cấu hình và điều kiện thanh toán mà nguồn cung cấp.",
                    "Khi thông tin gói đã được đối chiếu với nguồn, bài sẽ hiển thị thời điểm đối chiếu. Giá quy đổi theo tháng có thể yêu cầu trả trước nhiều tháng hoặc nhiều năm; hãy đọc kỹ kỳ thanh toán trước khi so sánh giá.",
                )),
                ("Trước khi đặt mua", (
                    "Đây là website cung cấp thông tin. Đơn hàng, thanh toán, tài khoản và hỗ trợ dịch vụ do nhà cung cấp bạn truy cập xử lý. Hãy kiểm tra tình trạng gói, tổng tiền, thuế và điều kiện gia hạn tại đó.",
                    "Bài đăng không phải kết quả đo hiệu năng hay cam kết một gói phù hợp với mọi nhu cầu. Phạm vi tổng hợp phụ thuộc vào các nguồn hiện có. Xem chính sách biên tập và tiếp thị liên kết để biết cách xuất bản bài và cách các đường dẫn có thể tạo doanh thu cho website.",
                )),
            ),
        ),
        "editorial-policy": (
            "Biên tập & tiếp thị liên kết",
            "Cách thu thập, đối chiếu, trình bày ưu đãi và sử dụng liên kết tiếp thị trên {site_name}.",
            (
                ("Nguồn và xuất bản", (
                    "Chúng tôi thu thập thông báo và thông tin sản phẩm từ các nguồn đã công bố. Bản tóm tắt ngắn dẫn về trang gốc. Quy trình tự động hỗ trợ thu thập và cập nhật; nội dung chưa đạt các bước kiểm tra xuất bản được giữ lại để xem xét.",
                    "Nhãn đã đối chiếu chỉ nói về các thông tin nguồn vào thời điểm hiển thị. Nhãn này không có nghĩa đã mua thử, kiểm thử dịch vụ hoặc xác nhận còn hàng. Bài cũ có thể vẫn truy cập được với thông báo cần kiểm tra hoặc hết hạn, đồng thời gỡ đường dẫn mua affiliate.",
                )),
                ("Giá và điều kiện", (
                    "Giá quy đổi theo tháng khác với số tiền được thanh toán từng tháng. Khi nguồn nêu kỳ trả trước, bài ghi kỳ đó và tổng tiền tương ứng. Giá gia hạn, thuế, coupon và hạn kết thúc chỉ được nêu khi nguồn có căn cứ; không có ô coupon không đồng nghĩa không cần mã.",
                    "Giá và tình trạng gói có thể thay đổi sau lần đối chiếu. Trước khi trả tiền, hãy xác nhận đúng gói, tổng tiền, giá gia hạn và điều kiện áp dụng tại bước thanh toán của nhà cung cấp.",
                )),
                ("Liên kết tiếp thị", (
                    "Một số đường dẫn là liên kết tiếp thị. {site_name} có thể nhận hoa hồng nếu giao dịch được giới thiệu đáp ứng điều kiện của nhà cung cấp hoặc mạng affiliate. Việc ghi nhận, xét giao dịch và thanh toán do chương trình đó quyết định; một lượt bấm chưa bảo đảm phát sinh hoa hồng.",
                    "Link affiliate không cam kết được giảm thêm và không phải lời giới thiệu dựa trên việc dùng thử dịch vụ. Chúng tôi dùng link chương trình đã cấu hình cho đúng nhà cung cấp và ghi chú cạnh đường dẫn ưu đãi. Giá và điều kiện sản phẩm do nhà cung cấp quy định.",
                )),
                ("Đính chính", (
                    "Nếu thấy giá, điều kiện hoặc đường dẫn sai, hãy dùng trang Liên hệ để gửi URL bài và nguồn công khai cho nội dung cần sửa. Bài có thể được chỉnh lại hoặc tạm giữ khi chưa xác nhận được thông tin.",
                )),
            ),
        ),
        "privacy": (
            "Quyền riêng tư",
            "Thông tin về website tĩnh, các đường dẫn ra ngoài và kênh góp ý công khai.",
            (
                ("Trên website này", (
                    "Website hiện phục vụ các trang tĩnh, không có tài khoản khách truy cập, giỏ hàng, biểu mẫu bình luận hay biểu mẫu gửi góp ý trực tiếp. Tìm kiếm và lọc danh mục chạy trong trình duyệt; mã tìm kiếm của website không gửi từ khóa tới máy chủ.",
                    "Mã website hiện không có công cụ phân tích lượt truy cập, pixel quảng cáo hay mã theo dõi riêng bằng cookie hoặc bộ nhớ trình duyệt. Chức năng sao chép coupon chỉ yêu cầu trình duyệt ghi mã vào clipboard khi bạn bấm nút sao chép.",
                )),
                ("Hạ tầng và đường dẫn ra ngoài", (
                    "Dịch vụ phân phối trang có thể xử lý thông tin kỹ thuật của yêu cầu truy cập, chẳng hạn địa chỉ IP, theo chính sách riêng. Việc này tách biệt với chức năng tìm kiếm và lọc trên website.",
                    "Đường dẫn ưu đãi đưa bạn đến nhà cung cấp hoặc mạng tiếp thị liên kết độc lập. Họ có thể dùng cookie hoặc cách theo dõi khác để ghi nhận giới thiệu và vận hành dịch vụ. Chính sách quyền riêng tư và mua hàng của họ áp dụng khi bạn rời website này.",
                )),
                ("Góp ý công khai", (
                    "Trang Liên hệ dẫn đến GitHub Issues. Góp ý tại đó được công khai và do GitHub xử lý theo chính sách của họ. Không gửi mật khẩu, mã xác minh, thông tin thanh toán hoặc thông tin đơn hàng riêng tư. Vấn đề tài khoản và thanh toán nên gửi qua kênh hỗ trợ riêng của nhà cung cấp.",
                    "Nếu có câu hỏi về cách website xử lý thông tin, hãy dùng trang Liên hệ và tránh đăng dữ liệu cá nhân nhạy cảm.",
                )),
            ),
        ),
        "contact": (
            "Liên hệ & đính chính",
            "Báo giá sai, ưu đãi hết hạn hoặc đường dẫn hỏng qua kênh GitHub Issues công khai.",
            (
                ("Gửi góp ý công khai", (
                    "Dùng đường dẫn GitHub Issues bên dưới để báo giá sai, ưu đãi hết hạn, đường dẫn hỏng hoặc gửi câu hỏi về nội dung. Hãy kèm URL bài, điều cần sửa và nguồn công khai nếu có.",
                    "Đây là nơi góp ý công khai, không phải tin nhắn riêng. GitHub có thể yêu cầu đăng nhập. Không đăng mật khẩu, mã dùng một lần, thông tin thanh toán hoặc dữ liệu tài khoản, đơn hàng riêng tư.",
                )),
                ("Hỗ trợ mua hàng và dịch vụ", (
                    "Với đơn hàng, hoàn tiền, tài khoản hosting hoặc sự cố dịch vụ, hãy liên hệ trực tiếp kênh hỗ trợ của nhà cung cấp. {site_name} không xử lý đơn hàng hay quản lý tài khoản tại nhà cung cấp.",
                )),
            ),
        ),
    },
    "es": {
        "about": (
            "Acerca de {site_name}",
            "Qué publica {site_name} y cómo consultar sus ofertas de hosting y VPS.",
            (
                ("Qué hace este sitio", (
                    "{site_name} recopila ofertas de hosting y VPS de fuentes publicadas y prepara resúmenes breves con enlaces al original. Las fichas indican el plan, las características y las condiciones de facturación que facilita la fuente.",
                    "Cuando se comprueban los datos con la fuente, se muestra la fecha de comprobación. Un precio mensual equivalente puede exigir un pago anticipado de varios meses o años; consulta el compromiso de pago antes de comparar.",
                )),
                ("Antes de comprar", (
                    "Este sitio publica información. El proveedor que visites gestiona pedidos, pagos, cuentas y soporte. Confirma allí la disponibilidad, el importe final, los impuestos y las condiciones de renovación.",
                    "Las fichas no son pruebas de rendimiento ni una promesa de que un plan sirva para todos los proyectos. La cobertura depende de las fuentes disponibles. Nuestra política editorial y de afiliación explica la publicación y cómo los enlaces pueden financiar el sitio.",
                )),
            ),
        ),
        "editorial-policy": (
            "Política editorial y de afiliación",
            "Cómo se recopilan, comprueban y presentan las ofertas y los enlaces de afiliado en {site_name}.",
            (
                ("Fuentes y publicación", (
                    "Recopilamos anuncios y datos de productos de fuentes publicadas. Los resúmenes enlazan a la página original. Las comprobaciones automáticas ayudan a recopilar y actualizar información; el contenido que no supera los controles de publicación queda pendiente de revisión.",
                    "La indicación de comprobación se refiere a los datos de la fuente en el momento mostrado. No significa que hayamos comprado, probado el servicio o confirmado existencias. Las páginas antiguas pueden seguir accesibles con un aviso de revisión o caducidad y sin sus enlaces de compra de afiliado.",
                )),
                ("Precios y condiciones", (
                    "Un equivalente mensual no es lo mismo que un pago mensual. Si la fuente indica un plazo de pago anticipado, mostramos ese compromiso y el total. Solo indicamos renovaciones, impuestos, cupones y fechas de fin cuando la fuente los respalda; la ausencia de una casilla de cupón no significa que no haga falta un código.",
                    "Los precios y la disponibilidad pueden cambiar después de la comprobación. Confirma el plan, el importe final, la renovación y los requisitos en la página de pago del proveedor antes de pagar.",
                )),
                ("Enlaces de afiliado", (
                    "Algunos enlaces son de afiliado. {site_name} puede recibir una comisión cuando una compra referida cumple las condiciones del proveedor o de la red. Ese programa determina el seguimiento, la elegibilidad y el pago; un clic no garantiza una comisión.",
                    "Un enlace de afiliado no promete un descuento adicional ni implica una recomendación basada en una prueba del servicio. Usamos enlaces configurados del programa para el proveedor correspondiente y los identificamos junto al enlace de la oferta. El proveedor establece precios y condiciones.",
                )),
                ("Correcciones", (
                    "Si detectas un precio, condición o enlace incorrecto, usa la página de Contacto e incluye la URL del artículo y una fuente pública. Podemos corregir o retirar temporalmente una ficha si no se confirman sus datos.",
                )),
            ),
        ),
        "privacy": (
            "Privacidad",
            "Información sobre este sitio estático, sus enlaces externos y los comentarios públicos.",
            (
                ("En este sitio", (
                    "El sitio actual sirve páginas estáticas. No tiene cuentas de visitantes, pago, formulario de comentarios ni formulario de contacto propio. La búsqueda y los filtros se ejecutan en tu navegador; el código de búsqueda no envía la consulta a un servidor.",
                    "El código actual no incluye scripts de analítica, píxeles publicitarios ni seguimiento propio mediante cookies o almacenamiento del navegador. La función de copiar un cupón solo pide escribir el código en el portapapeles cuando pulsas el botón.",
                )),
                ("Alojamiento y enlaces externos", (
                    "El servicio que entrega estas páginas puede tratar información técnica de las solicitudes, como la dirección IP, según sus propias políticas. Esto es independiente del código de búsqueda y filtros del sitio.",
                    "Los enlaces de ofertas llevan a proveedores o redes de afiliación independientes. Pueden usar cookies u otro seguimiento para atribuir referencias y prestar sus servicios. Sus políticas de privacidad y compra se aplican cuando sales de este sitio.",
                )),
                ("Comentarios públicos", (
                    "La página de Contacto enlaza a GitHub Issues. Los comentarios allí son públicos y GitHub los gestiona según sus políticas. No publiques contraseñas, códigos de verificación, datos de pago ni información privada de pedidos. Para cuentas y facturación, usa el soporte privado del proveedor.",
                    "Para preguntas sobre estas prácticas de información, usa la página de Contacto sin publicar datos personales sensibles.",
                )),
            ),
        ),
        "contact": (
            "Contacto y correcciones",
            "Comunica precios incorrectos, ofertas caducadas o enlaces rotos en nuestro GitHub Issues público.",
            (
                ("Enviar comentarios públicos", (
                    "Usa el enlace a GitHub Issues de abajo para comunicar un precio incorrecto, una oferta caducada, un enlace roto o una consulta editorial. Incluye la URL del artículo, el cambio necesario y una fuente pública si la tienes.",
                    "Este canal es público, no un mensaje privado. GitHub puede pedirte que inicies sesión. No publiques contraseñas, códigos de un solo uso, datos de pago ni información privada de cuentas o pedidos.",
                )),
                ("Soporte de compras y hosting", (
                    "Para pedidos, reembolsos, cuentas de hosting o problemas del servicio, contacta directamente con el soporte del proveedor. {site_name} no procesa pedidos ni administra cuentas de proveedores.",
                )),
            ),
        ),
    },
    "de": {
        "about": (
            "Über {site_name}",
            "Was {site_name} veröffentlicht und wie du Hosting- und VPS-Angebote einordnen kannst.",
            (
                ("Was diese Website macht", (
                    "{site_name} sammelt Hosting- und VPS-Angebote aus veröffentlichten Quellen und erstellt kurze Zusammenfassungen mit Links zum Original. Die Einträge nennen Tarif, Ausstattung und Zahlungsbedingungen, die aus der Quelle hervorgehen.",
                    "Wenn Angaben mit der Quelle abgeglichen wurden, steht der Prüfzeitpunkt auf der Seite. Ein monatlicher Vergleichspreis kann eine längere Vorauszahlung voraussetzen. Prüfe deshalb die Zahlungsbindung, bevor du Preise vergleichst.",
                )),
                ("Vor der Bestellung", (
                    "Diese Website veröffentlicht Informationen. Bestellungen, Zahlungen, Konten und Hosting-Support übernimmt der besuchte Anbieter. Bestätige dort Verfügbarkeit, Gesamtbetrag, Steuern und Verlängerungsbedingungen.",
                    "Die Einträge sind keine Leistungstests und versprechen nicht, dass ein Tarif für jedes Projekt passt. Die Auswahl hängt von den verfügbaren Quellen ab. Unsere Redaktions- und Affiliate-Richtlinie erklärt die Veröffentlichung und wie Links diese Website finanzieren können.",
                )),
            ),
        ),
        "editorial-policy": (
            "Redaktion & Affiliate-Links",
            "Wie {site_name} Angebote sammelt, prüft und darstellt und Affiliate-Links verwendet.",
            (
                ("Quellen und Veröffentlichung", (
                    "Wir sammeln Meldungen und Produktangaben aus veröffentlichten Quellen. Kurze Zusammenfassungen verlinken die Originalseite. Automatische Prüfungen helfen beim Sammeln und Aktualisieren. Inhalte, die die Veröffentlichungsprüfung noch nicht bestanden haben, bleiben zur Prüfung zurückgestellt.",
                    "Ein Prüfhinweis bezieht sich auf die Quellenangaben zum angezeigten Zeitpunkt. Er bedeutet nicht, dass wir gekauft, den Dienst getestet oder aktuelle Bestände bestätigt haben. Ältere Seiten können mit einem Prüf- oder Ablaufhinweis erreichbar bleiben, während ihre Affiliate-Kauflinks entfernt werden.",
                )),
                ("Preise und Bedingungen", (
                    "Ein monatlicher Vergleichspreis ist keine monatliche Zahlung. Nennt die Quelle eine Vorauszahlungsdauer, zeigen wir diese Bindung und den Gesamtbetrag. Verlängerung, Steuern, Gutscheine und Enddaten werden nur mit Grundlage in der Quelle angegeben. Ein fehlendes Gutscheinfeld bedeutet nicht, dass kein Code nötig ist.",
                    "Preise und Verfügbarkeit können sich nach der Prüfung ändern. Bestätige vor der Zahlung den Tarif, Endbetrag, Verlängerungspreis und die Bedingungen an der Kasse des Anbieters.",
                )),
                ("Affiliate-Links", (
                    "Einige Links sind Affiliate-Links. {site_name} kann eine Provision erhalten, wenn ein vermittelter Kauf die Bedingungen des Anbieters oder Netzwerks erfüllt. Dieses Programm bestimmt Zuordnung, Berechtigung und Auszahlung. Ein Klick garantiert keine Provision.",
                    "Ein Affiliate-Link verspricht weder einen zusätzlichen Rabatt noch eine Empfehlung aufgrund eigener Produkttests. Wir verwenden konfigurierte Programmlinks für den passenden Anbieter und kennzeichnen sie beim Angebotslink. Preise und Produktbedingungen legt der Anbieter fest.",
                )),
                ("Korrekturen", (
                    "Melde falsche Preise, Bedingungen oder Links über die Kontaktseite mit Artikel-URL und öffentlicher Quelle. Wir können einen Eintrag korrigieren oder zurückstellen, wenn seine Angaben nicht bestätigt werden können.",
                )),
            ),
        ),
        "privacy": (
            "Datenschutz",
            "Informationen zu dieser statischen Website, externen Angebotslinks und öffentlichem Feedback.",
            (
                ("Auf dieser Website", (
                    "Die aktuelle Website liefert statische Seiten aus. Sie hat keine Besucherkonten, Kasse, Kommentarformulare oder eigenen Kontaktformulare. Suche und Kategorienfilter laufen im Browser. Der Suchcode sendet deine Suchbegriffe nicht an einen Server.",
                    "Der aktuelle Website-Code enthält keine Analyseskripte, Werbepixel oder eigene Nachverfolgung durch Cookies oder Browserspeicher. Die Kopierfunktion fordert den Browser erst beim Klick auf die Kopierschaltfläche auf, den Gutscheincode in die Zwischenablage zu schreiben.",
                )),
                ("Hosting und externe Links", (
                    "Der Dienst, der diese Seiten ausliefert, kann technische Anfragedaten wie IP-Adressen nach seinen eigenen Richtlinien verarbeiten. Das ist unabhängig vom Such- und Filtercode der Website.",
                    "Angebotslinks führen zu unabhängigen Anbietern oder Affiliate-Netzwerken. Diese können Cookies oder andere Verfahren zur Zuordnung von Empfehlungen und zum Betrieb ihrer Dienste nutzen. Nach dem Verlassen dieser Website gelten deren Datenschutz- und Kaufbedingungen.",
                )),
                ("Öffentliches Feedback", (
                    "Unsere Kontaktseite verlinkt GitHub Issues. Dortige Beiträge sind öffentlich und werden von GitHub nach dessen Richtlinien verarbeitet. Veröffentliche keine Passwörter, Bestätigungscodes, Zahlungsdaten oder privaten Bestelldaten. Nutze für Konten und Rechnungen den privaten Support des Anbieters.",
                    "Fragen zu diesen Informationspraktiken kannst du über die Kontaktseite stellen, ohne sensible persönliche Daten zu veröffentlichen.",
                )),
            ),
        ),
        "contact": (
            "Kontakt & Korrekturen",
            "Melde falsche Preise, abgelaufene Angebote oder defekte Links über unsere öffentlichen GitHub Issues.",
            (
                ("Öffentliches Feedback senden", (
                    "Nutze den GitHub-Issues-Link unten für falsche Preise, abgelaufene Angebote, defekte Links oder redaktionelle Fragen. Nenne die Artikel-URL, die gewünschte Korrektur und möglichst eine öffentliche Quelle.",
                    "Dies ist ein öffentliches Meldesystem, keine private Nachricht. GitHub kann eine Anmeldung verlangen. Veröffentliche keine Passwörter, Einmalcodes, Zahlungsdaten oder privaten Konto- und Bestelldaten.",
                )),
                ("Support für Käufe und Hosting", (
                    "Wende dich bei Bestellungen, Erstattungen, Hosting-Konten oder Dienstproblemen direkt an den Support des Anbieters. {site_name} verarbeitet keine Bestellungen und verwaltet keine Anbieterkonten.",
                )),
            ),
        ),
    },
    "ja": {
        "about": (
            "{site_name}について",
            "{site_name}の掲載内容とHosting・VPSプランの情報の見方。",
            (
                ("このサイトの役割", (
                    "{site_name}は公開された情報源からHosting・VPSの特典を集め、元のページへのリンクを添えた短い要約を掲載します。プラン、仕様、支払条件は情報源に記載された内容を基にしています。",
                    "情報源と照合したプランには確認日時を表示します。月額換算の価格でも、数か月または数年分の前払いが必要な場合があります。価格を比べる前に支払期間をご確認ください。",
                )),
                ("購入する前に", (
                    "このサイトは情報を掲載するサイトです。注文、支払い、アカウント管理、サービスのサポートはリンク先の提供元が行います。利用可否、支払総額、税金、更新条件は提供元で確認してください。",
                    "掲載内容は性能測定の結果ではなく、すべての用途に適することを保証するものでもありません。掲載範囲は利用できる情報源によります。掲載方法とリンクによる収益については編集・アフィリエイト方針をご覧ください。",
                )),
            ),
        ),
        "editorial-policy": (
            "編集・アフィリエイト方針",
            "{site_name}が特典を収集・確認・掲載する方法とアフィリエイトリンクについて。",
            (
                ("情報源と掲載", (
                    "公開された情報源から告知や製品情報を収集し、短い要約から元のページへリンクします。自動確認は収集と更新を補助します。掲載の確認条件を満たしていない内容は確認待ちとして保留します。",
                    "確認済みの表示は、表示日時に情報源の記載を照合したことを示します。購入、サービスの実測、現在の在庫確認を意味しません。古いページは確認待ちや期限切れの表示を付けて残すことがあり、その場合は購入用アフィリエイトリンクを外します。",
                )),
                ("価格と条件", (
                    "月額換算の金額と毎月支払う金額は異なります。情報源に前払い期間がある場合は、その期間と総額を記載します。更新料金、税金、クーポン、終了日は情報源に根拠がある場合のみ示します。クーポン欄がないことは、コードが不要という意味ではありません。",
                    "確認後に価格や利用可否が変わる場合があります。支払う前に、対象プラン、総額、更新料金、適用条件を提供元の購入画面で確認してください。",
                )),
                ("アフィリエイトリンク", (
                    "一部のリンクはアフィリエイトリンクです。紹介した購入が提供元やネットワークの条件を満たすと、{site_name}が報酬を受け取る場合があります。紹介の記録、対象となる取引、支払いは各プログラムが決定します。クリックだけで報酬が確定するわけではありません。",
                    "アフィリエイトリンクは追加割引や実際に試用した上での推奨を意味しません。対応する提供元に設定されたプログラムのリンクを使い、特典リンクの近くに説明を表示します。製品の価格と条件は提供元が定めます。",
                )),
                ("訂正について", (
                    "価格、条件、リンクに誤りがある場合は、お問い合わせページから記事のURLと公開された根拠をお知らせください。情報を確認できない場合は内容を修正したり掲載を保留したりします。",
                )),
            ),
        ),
        "privacy": (
            "プライバシー",
            "静的なサイト、外部リンク、公開フィードバックにおける情報の取り扱い。",
            (
                ("このサイト内", (
                    "現在のサイトは静的なページを配信します。閲覧者のアカウント、購入画面、コメントフォーム、サイト内のお問い合わせフォームはありません。検索とカテゴリの絞り込みはブラウザ内で行い、検索コードは検索語をサーバーへ送りません。",
                    "現在のサイトコードにはアクセス解析スクリプト、広告ピクセル、独自のCookieやブラウザ保存領域を使った追跡処理はありません。クーポンのコピー機能は、コピーボタンを押したときだけコードをクリップボードに書き込むようブラウザに要求します。",
                )),
                ("配信サービスと外部リンク", (
                    "ページを配信するサービスは、IPアドレスなどの技術的なアクセス情報を、そのサービスの方針に基づいて処理する場合があります。これはサイト内の検索・絞り込みコードとは別の処理です。",
                    "特典のリンク先は独立した提供元やアフィリエイトネットワークです。紹介の記録やサービス運営のためにCookieなどの追跡手段を使う場合があります。このサイトを離れた後は、リンク先のプライバシー方針や購入条件が適用されます。",
                )),
                ("公開フィードバック", (
                    "お問い合わせページはGitHub Issuesにリンクします。投稿は公開され、GitHubの方針に基づいて処理されます。パスワード、認証コード、支払情報、非公開の注文情報を投稿しないでください。アカウントや請求の問題は提供元の非公開サポート窓口へご連絡ください。",
                    "このサイトの情報の取り扱いについては、機密性の高い個人情報を書かずにお問い合わせページをご利用ください。",
                )),
            ),
        ),
        "contact": (
            "お問い合わせ・訂正",
            "価格の誤り、期限切れの特典、リンク切れを公開GitHub Issuesで報告できます。",
            (
                ("公開フィードバックを送る", (
                    "価格の誤り、期限切れの特典、リンク切れ、掲載内容への質問は、下のGitHub Issuesリンクからお知らせください。記事のURL、修正内容、可能であれば公開された根拠を添えてください。",
                    "この窓口への投稿は公開されます。非公開のメッセージではありません。GitHubへのログインを求められる場合があります。パスワード、ワンタイムコード、支払情報、非公開のアカウントや注文情報を投稿しないでください。",
                )),
                ("購入やHostingのサポート", (
                    "注文、返金、Hostingのアカウント、サービスの問題については、提供元のサポート窓口へ直接ご連絡ください。{site_name}は注文の処理や提供元のアカウント管理を行いません。",
                )),
            ),
        ),
    },
}


def get_info_pages(lang: str, site_name: str) -> tuple[InfoPage, ...]:
    """Return localized copy with the configured public brand name."""
    localized = _CONTENT.get(lang, _CONTENT["en"])
    pages = []
    for slug in INFO_PAGE_SLUGS:
        title, description, sections = localized[slug]
        pages.append(InfoPage(
            slug=slug,
            title=title.format(site_name=site_name),
            description=description.format(site_name=site_name),
            sections=tuple(
                (heading, tuple(paragraph.format(site_name=site_name) for paragraph in paragraphs))
                for heading, paragraphs in sections
            ),
        ))
    return tuple(pages)
