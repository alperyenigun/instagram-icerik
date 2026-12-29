# Proje notları — 9 Aralık 2026

## Neden buluta taşındı
- Mac'teki `insta-otomatik` programı Meta geliştirici hesabı engeli ("API access blocked") nedeniyle 4 Aralık'tan beri paylaşım yapamıyordu; 6 video onay bekliyordu.
- Paylaşım artık Windsor.ai bağlantısı üzerinden, bulutta çalışan zamanlanmış görevle yapılıyor. Mac'in açık olması gerekmiyor.

## Günlük Instagram (zamanlanmış görev: "Günlük Instagram Reels (bulut)")
- İki günde bir (ayın 1-29 arası tek günleri), 18:47 civarı (İstanbul; akşam yoğun saat). O gün yalnızca bir paylaşım.
- Önce `bekleyenler.json` içindeki hazır videolar sırayla paylaşılır (10–15 Aralık: horlama, bademcik sonrası beslenme, dil kökü sonrası beslenme, burun ödemi, uyku apnesi ve trafik riski, kepçe kulak).
- Liste bitince haftalık plana göre yeni içerik yazılır, denetlenir, `bulut.py uret` ile video üretilir ve paylaşılır.
- Haftalık plan: Pzt rinoplasti · Sal uyku apnesi · Çar kulak · Per rinoplasti · Cum horlama · Cmt bademcik/geniz eti · Paz robotik dil kökü.
- İlk bulut paylaşımı onaya gelir; sonrakiler onaysız, her seferinde bildirim gönderilir.
- Instagram "yapay zekâ bilgisi" etiketi açık.

## Google İşletme Profili (zamanlanmış görev: "Google profil gönderisi (3 günde bir)")
- Üç günde bir 08:47. Instagram'daki en yeni uygun videodan kısa metin + kapak karesi + Instagram'a giden düğme, onaysız.
- Profilde yapılanlar: birincil kategori "Kulak Burun Boğaz Uzmanı" (ek: Üniversite hastanesi), 5 hizmet, Instagram bağlantısı, adres ve harita iğnesi düzeltmesi (Google onayında), logo fotoğrafı.

## Altyapı
- GitHub: `alperyenigun/instagram-icerik` (herkese açık). Videolar GitHub Pages ile `https://alperyenigun.github.io/instagram-icerik/videolar/...` adresinden sunuluyor; Instagram videoyu buradan alıyor.
- FTP: `.github/workflows/ftp-yukle.yml` her yeni videoyu SEHASOFT'un deneme FTP hesabına (`videolar/`) otomatik yüklüyor. Bilgiler GitHub Secrets'ta: FTP_SUNUCU, FTP_KULLANICI, FTP_SIFRE. İlk yükleme 9 Aralık'ta başarılı.
- SEHASOFT, alperyenigun.com.tr sitesini bu klasördeki videoları gösterecek şekilde yenileyecek. Gerçek sunucuya geçerken FTP şifresi değiştirilip FTP_SIFRE güncellenecek.

## Açık işler
- Windsor deneme süresi bitmeden: ücretsiz tek kaynak Instagram'a ayrılacak; Google paylaşımları için Google Business Profile API başvurusu yapılıp Mac/bulut tarafına taşınacak (ya da ~19 $/ay plan).
- İlk bulut gönderisi başarıyla çıkınca Mac'teki günlük launchd görevi kapatılacak (çift gönderi olmasın).

## Öncesi-sonrası paylaşımları (10 Aralık 2026'da eklendi)
- Zamanlanmış görev "Instagram öncesi-sonrası (iki günde bir)": ayın çift günleri 18:47 civarı, onaysız. Konu videoları tek günlerde.
- Fotoğraflar Instagram arşivinden (Masaüstü/instagram-dr.alperyenigun-2026-12-09-...) seçildi; ilk grup 20 gönderi (Ocak–Ekim 2026), `oncesi-sonrasi` dalında. Kuyruk: `oncesi_sonrasi.json`.
- Fotoğraflar silinmiyor; liste bitince başa dönülür. Arşivde ~250 aday gönderi daha var, yeni grup eklenebilir.
- Her açıklamada hasta adı yok; "hastamızın izniyle" ve "sonuçlar kişiden kişiye değişir" notları var.

## 11 Aralık 2026
- Mac'teki `insta-otomatik` günlük programı kapatıldı (ayarlar.json: `devre_disi: true`). Konu videoları yalnızca buradaki tek gün / çift gün düzeniyle paylaşılır.
- Mac'te kalan 3 hazır video `bekleyenler.json` sonuna eklendi: kulak zarı delinmesi, septum / tek taraflı tıkanıklık, burun kırığı.
- Drive klasörü "Instagram Havuzu - Öncesi Sonrası" (id 1paEP9CmlR9tzpJkO6JXqz2o0jIvwwyTJ) açıldı. Kullanıcının attığı hasta fotoğrafları öncesi-sonrası günlerinde, eski listeden ÖNCE paylaşılır. Klasöre tek atılan fotoğraf = tek görsel gönderi; bir alt klasördeki fotoğraflar = kaydırmalı gönderi. Paylaşılanlar `havuz.json`'a Drive kimliğiyle yazılır, görseller `havuz/` altında tutulur.

## 16 Aralık 2026 — Konuşma videoları havuzu
- Drive klasörü "Instagram Havuzu - Konuşmalar" (id 1ZHS6riDJB9YygrYgngPI9qYobTK0mFUA) açıldı. Kullanıcı, Instagram arşivindeki kendi bilgilendirme konuşması videolarını buraya atacak.
- Videolar depoya alınıp tek günlerin paylaşım listesine eklenecek; açıklamalar yeniden yazılacak (orijinal hashtag'lerden vaka bilgisi çıkarılmayacak).

## 17 Aralık 2026 — konu sırası
- Konu videoları artık haftanın gününe göre değil, sabit sırayla dönüyor (ayarlar.json `konu_sirasi`): rinoplasti → uyku apnesi → kulak → tiroid → horlama → bademcik/geniz eti → robotik dil kökü → sinüzit → ses → vertigo → revizyon rinoplasti → alerjik rinit → boyun kitleleri → burun kanaması → çocuklarda KBB → başa.
- Bekleyen hazır videolar yalnız kendi konusunun sırası gelince paylaşılır; o konuda hazır video yoksa yeni içerik üretilir. Alt konular her konuda tekrarsız döner.
- Yeni kategoriler: tiroid (12 alt konu, `tiroid` çizimi); ardından sinüzit, ses, vertigo, revizyon rinoplasti, alerjik rinit, boyun kitleleri, burun kanaması, çocuklarda KBB (sırayla, toplam 15 konu).

## 29 Aralık 2026 — sabit tarihli video
- `bekleyenler.json` öğesine "tarih" (YYYY-AA-GG) yazılırsa video o gün, konu sırasını beklemeden paylaşılır; icerik.json'daki "sira_disi": true sayesinde konu sırası ilerlemez.
- "Atel çıktı, burnunuz neden hâlâ şiş?" videosu kullanıcı isteğiyle 1 Ocak 2027'ye sabitlendi.
