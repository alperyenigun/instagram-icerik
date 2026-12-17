#!/usr/bin/env python3
"""
Günlük otonom Instagram paylaşımı — Uyku apnesi · Horlama · Rinoplasti
Prof. Dr. Alper Yenigün (@dr.alperyenigun)

Kullanım:
  python paylas.py            -> bugünün gönderisini üretir ve paylaşır
  python paylas.py --deneme   -> üretir, cikti/ klasörüne kaydeder, PAYLAŞMAZ
  python paylas.py --konu horlama --deneme
"""
import argparse, datetime as dt, json, os, random, re, subprocess, sys, textwrap, time, unicodedata
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont
import cizimler
import video

KOK = Path(__file__).resolve().parent
AYAR = json.loads((KOK / "ayarlar.json").read_text(encoding="utf-8"))
GECMIS = KOK / "gecmis.json"
CIKTI = KOK / "cikti"
LOG = KOK / "kayit.log"
GUNLER = ["pazartesi", "sali", "carsamba", "persembe", "cuma", "cumartesi", "pazar"]
IG_ID = "17841401517817152"
KONU_ADI = {"rinoplasti": "Rinoplasti", "uyku_apnesi": "Uyku Apnesi", "horlama": "Horlama",
            "kulak": "Kulak Cerrahisi", "bademcik_genizeti": "Bademcik ve Geniz Eti",
            "robotik_dil_koku": "Robotik Dil Kökü Cerrahisi",
            "tiroid": "Tiroid Cerrahisi",
            "sinuzit": "Sinüzit ve Sinüs Cerrahisi", "ses": "Ses ve Ses Telleri", "vertigo": "Baş Dönmesi ve Vertigo", "revizyon_rinoplasti": "Revizyon Rinoplasti", "alerjik_rinit": "Alerjik Rinit", "boyun_kitle": "Boyun Kitleleri ve Tükürük Bezleri", "burun_kanamasi": "Burun Kanaması", "cocuk_kbb": "Çocuklarda KBB"}


# ---------------------------------------------------------------- yardımcılar
def log(msg):
    satir = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    print(satir)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(satir + "\n")


def bildirim(baslik, mesaj):
    """macOS bildirim merkezi (Mac dışında sessizce geçer)."""
    if sys.platform == "darwin":
        m = mesaj.replace('"', "'")[:200]
        subprocess.run(["osascript", "-e", f'display notification "{m}" with title "{baslik}"'], check=False)


def env_yukle():
    p = KOK / "gizli.env"
    if p.exists():
        for s in p.read_text(encoding="utf-8").splitlines():
            s = s.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


GORUNMEZ = re.compile("[​-‏‪-‮⁠-⁤⁦-⁯﻿­\U000e0000-\U000e007f]")


def temizle(metin):
    """Görünmez Unicode işaretlerini temizler, biçimi normalize eder."""
    metin = unicodedata.normalize("NFC", metin)
    metin = GORUNMEZ.sub("", metin)
    return metin.replace(" ", " ").strip()


def gecmis_oku():
    return json.loads(GECMIS.read_text(encoding="utf-8")) if GECMIS.exists() else []


def gecmis_yaz(kayit):
    g = gecmis_oku()
    g.append(kayit)
    GECMIS.write_text(json.dumps(g, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- içerik
def alt_konu_sec(kategori):
    kullanilan = [k["alt_konu"] for k in gecmis_oku() if k.get("kategori") == kategori and k.get("durum") != "atlandi"]
    havuz = AYAR["konular"][kategori]
    tur = len(kullanilan) // len(havuz)                       # her tur tüm konular bir kez
    bu_tur = set(kullanilan[tur * len(havuz):])
    kalan = [k for k in havuz if k not in bu_tur] or havuz
    return random.choice(kalan), kullanilan[-6:]


KURALLAR = """
Türkiye'de hekimlerin sosyal medya paylaşımları sıkı tanıtım/reklam kurallarına tabidir. Mutlaka uy:
- Yalnızca genel, kanıta dayalı halk sağlığı bilgisi ver. Reklam, kendini övme, rakip kıyası YOK.
- Sonuç vaadi, garanti, "en iyi", "ağrısız", "iz kalmaz", "risksiz" gibi ifadeler YOK.
- Fiyat, indirim, kampanya, "hemen randevu al" gibi satış çağrısı YOK.
- Hasta hikâyesi, öncesi/sonrası, hastaya ait bilgi YOK.
- Kişiye özel tanı/tedavi önerme; "hekiminize danışın" çerçevesinde kal.
- İlaç veya cihaz markası adı YOK.
- Korkutucu, abartılı dil YOK; sakin, güven veren, anlaşılır bir hekim dili kullan.
- Tıbbi açıdan tartışmalı ya da emin olmadığın bilgiyi YAZMA.
"""


def claude(istem, sistem, max_tokens=20000):
    import anthropic
    c = anthropic.Anthropic()
    arac = {"name": "cevap", "description": "Istenen JSON yanitini bu aracla ver.",
            "input_schema": {"type": "object", "additionalProperties": True}}
    r = c.messages.create(model=AYAR["claude_model"], max_tokens=max_tokens, system=sistem + "\n\nYanitini MUTLAKA cevap aracini cagirarak ver.",
                          tools=[arac], tool_choice={"type": "auto"},
                          messages=[{"role": "user", "content": istem}])
    for blok in r.content:
        if getattr(blok, "type", "") == "tool_use" and blok.input:
            return blok.input
    metin = "".join(getattr(blok, "text", "") for blok in r.content)
    t = metin.replace("```json", "").replace("```", "")
    i, j = t.find("{"), t.rfind("}")
    if i != -1 and j > i:
        try:
            return json.loads(t[i:j + 1])
        except json.JSONDecodeError:
            pass
    (KOK / "son_hatali_yanit.txt").write_text("stop_reason=%s\n\n%s" % (r.stop_reason, metin), encoding="utf-8")
    raise ValueError("Claude yaniti okunamadi (stop_reason=%s)" % r.stop_reason)


def stil_ornekleri(adet=8):
    """Hesabınızdaki son gönderilerin açıklamalarını çeker (haftada bir önbelleğe alır).
    Ayrıca ornek_paylasimlar.txt dosyasına elle örnek ekleyebilirsiniz (aralarına --- koyun)."""
    onbellek = KOK / "stil_onbellek.json"
    ornekler = []
    if onbellek.exists() and time.time() - onbellek.stat().st_mtime < 7 * 86400:
        ornekler = json.loads(onbellek.read_text(encoding="utf-8"))
    elif token_al(sessiz=True):
        try:
            j = graph(f"{IG_ID}/media", access_token=token_al(), fields="id,caption,timestamp", limit=40)
            # otomatik paylaşılanları hariç tut, yalnızca sizin yazdıklarınız örnek olsun
            oto = {k.get("media_id") for k in gecmis_oku()}
            ornekler = [m["caption"] for m in j.get("data", [])
                        if m.get("caption") and len(m["caption"]) > 200 and m["id"] not in oto]
            onbellek.write_text(json.dumps(ornekler, ensure_ascii=False), encoding="utf-8")
        except Exception as e:
            log(f"Stil örnekleri alınamadı: {e}")
    elle = KOK / "ornek_paylasimlar.txt"
    if elle.exists():
        ornekler = [x.strip() for x in elle.read_text(encoding="utf-8").split("---") if x.strip()] + ornekler
    return ornekler[:adet]


def icerik_uret(kategori, alt_konu, son_konular):
    sistem = (f"Sen {AYAR['imza']} adına Instagram için Türkçe sağlık bilgilendirme içeriği "
              "hazırlayan deneyimli bir tıbbi editörsün. Hedef kitle genel halk; teknik terimleri "
              "sade açıkla.\n" + KURALLAR)
    ornekler = stil_ornekleri()
    stil = ("\n\nAşağıda hekimin KENDİ önceki Instagram paylaşımları var. Hitap şekli, cümle uzunluğu, "
            "emoji ve hashtag kullanımı, paragraf düzeni ve kapanış tarzı bakımından bunlara BENZE; "
            "ama metinleri kopyalama, yeni konuyu kendi bilginle anlat. Örneklerdeki tanıtım/reklam "
            "unsurlarını (varsa) alma, kurallara uy:\n\n"
            + "\n\n=====\n\n".join(o[:1800] for o in ornekler)) if ornekler else ""
    istem = f"""Kategori: {KONU_ADI[kategori]}
Bugünün konusu: {alt_konu}
Son paylaşılan konular (tekrar etme): {', '.join(son_konular) or '-'}

Detaylı ve gerçekten bilgilendirici bir kaydırmalı (carousel) gönderi hazırla. Okuyan kişi konuyu
öğrenmiş olmalı: tanım, neden olur, belirtiler/kimleri ilgilendirir, tanı ve tedavi seçenekleri
(genel hatlarıyla), dikkat edilmesi gerekenler ve ne zaman hekime başvurulmalı.{stil}

Sadece şu JSON'u döndür:
{{
  "kapak_baslik": "okuyucuya doğrudan soru soran, siz diliyle kapak başlığı; örnek üslup: Burnunuzda eğrilik mi var?, Geceleri horluyor musunuz?, en fazla 40 karakter",
  "kapak_alt": "kapak alt başlığı, en fazla 70 karakter",
  "kapak_gorsel": "aşağıdaki çizim listesinden konuya en uygun anahtar",
  "kapak_anlatim": "videonun açılış seslendirmesi: dikkat çeken, soru soran 1 cümle, en fazla 90 karakter",
  "sayfalar": [
    {{"baslik": "en fazla 40 karakter", "maddeler": ["2-4 madde, her biri en fazla 85 karakter"], "gorsel": "çizim anahtarı veya null", "anlatim": "bu sayfanın seslendirmesi: maddeleri akıcı, sohbet eder gibi bir konuşma diliyle özetleyen, önceki sayfadan doğal geçişle başlayan 1-2 kısa cümle, en fazla 140 karakter"}}
  ],
  "aciklama": "Instagram açıklaması: dikkat çekici ilk cümle, konuyu detaylı anlatan 4-6 kısa paragraf, toplam 1300-2000 karakter",
  "etiketler": ["10-15 konuyla doğrudan ilgili genel hashtag, # işaretiyle; hekim adı veya unvanı içeren etiket KULLANMA"]
}}
Çizim anahtarları (yalnızca bunlar): {', '.join(f'{k} = {v}' for k, v in cizimler.mevcut_aciklamalar().items())}.
Sayfaların 2 veya 3 tanesine konuyla gerçekten ilgili bir çizim koy (çizimli sayfada en fazla 3 madde), diğerlerinde "gorsel": null. Konuyla ilgisiz çizim koyma.
"sayfalar" 5 veya 6 öğe olsun; her sayfa farklı bir alt başlığı işlesin, son sayfa "Ne zaman hekime başvurmalı?" olsun.
"""
    return claude(istem, sistem)


def _yasakli(icerik):
    parca = [icerik["kapak_baslik"], icerik["kapak_alt"], icerik["aciklama"], *icerik.get("etiketler", [])]
    for sy in icerik["sayfalar"]:
        parca += [sy["baslik"], *sy["maddeler"]]
    tum = " ".join(parca).lower()
    return [y for y in AYAR["yasakli_ifadeler"] if y in tum]


def denetle(icerik):
    """Denetçi küçük sorunları kendisi düzeltir; yalnızca ciddi sorunda reddeder.
    Dönüş: (onay, gerekce, son_icerik)"""
    bulunan = _yasakli(icerik)
    if bulunan:
        return False, "yasakli ifade: " + ", ".join(bulunan), icerik
    sistem = ("Sen KBB uzmani ve saglik mevzuatina hakim, dengeli bir yayin editorusun. "
              "Bir KBB profesorunun kendi uzmanlik alanindaki (rinoplasti, horlama, uyku apnesi) "
              "konulari GENEL BILGI duzeyinde anlatmasi ve #rinoplasti, #horlama gibi konu etiketleri "
              "kullanmasi meşrudur; bunlari sorun sayma.\n" + KURALLAR)
    istem = ("Asagidaki gonderiyi incele.\n"
             "- Kucuk sorunlari (hekim adi/unvani iceren etiket, yonlendirici bir cumle, fazla iddiali bir ifade, "
             "gereksiz teknik ayrinti, tutarsizlik) KENDIN DUZELT ve onay ver; duzeltilmis gonderinin tamamini ayni "
             "JSON yapisinda 'duzeltilmis' alaninda dondur.\n"
             "- Yalnizca ciddi tibbi hata veya duzeltilemeyecek acik reklam varsa onay verme.\n\n"
             + json.dumps(icerik, ensure_ascii=False, indent=2)
             + '\n\nYanit: {"onay": true/false, "gerekce": "kisa aciklama", "duzeltilmis": {...ayni yapi... veya null}}')
    sonuc = claude(istem, sistem)
    son = sonuc.get("duzeltilmis") or icerik
    if not all(k in son for k in ("kapak_baslik", "kapak_alt", "sayfalar", "aciklama", "etiketler")):
        son = icerik
    son = temizle_derin(son)
    if sonuc.get("duzeltilmis"):
        log("  Denetçi düzeltti: " + str(sonuc.get("gerekce", ""))[:300])
    if sonuc.get("onay") and _yasakli(son):
        return False, "duzeltilmis metinde yasakli ifade", son
    return bool(sonuc.get("onay")), sonuc.get("gerekce") or json.dumps(sonuc, ensure_ascii=False)[:300], son


def aciklama_olustur(icerik):
    uyari = "ℹ️ Bu paylaşım genel bilgilendirme amaçlıdır; tanı ve tedavi için bir hekime başvurunuz."
    etiket = " ".join(e if e.startswith("#") else "#" + e for e in icerik["etiketler"][:15])
    govde = icerik["aciklama"][:1750]
    return temizle(f"{govde}\n\n{uyari}\n\n{AYAR['imza']}\n{AYAR.get('kurum', '')}\n\n{etiket}")[:2200]


# ---------------------------------------------------------------- görsel
FONT_ADAYLARI = {
    "kalin": ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    "normal": ["/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
}


def font(tur, boy):
    for yol in FONT_ADAYLARI[tur]:
        if Path(yol).exists():
            return ImageFont.truetype(yol, boy)
    return ImageFont.load_default()


def satirla(cizim, metin, fnt, genislik):
    kelimeler, satirlar, s = metin.split(), [], ""
    for k in kelimeler:
        dene = f"{s} {k}".strip()
        if cizim.textlength(dene, font=fnt) <= genislik:
            s = dene
        else:
            satirlar.append(s); s = k
    if s:
        satirlar.append(s)
    return satirlar


def _zemin(kategori, no, toplam):
    W, H, P = 1080, 1350, 90
    r = AYAR["renkler"][kategori]
    img = Image.new("RGB", (W, H), r["arka"])
    d = ImageDraw.Draw(img)
    f_etiket = font("kalin", 28)
    etiket = KONU_ADI[kategori].replace("i", "İ").replace("ı", "I").upper()
    tw = d.textlength(etiket, font=f_etiket)
    d.rounded_rectangle([P, P, P + tw + 50, P + 58], radius=29, fill=r["vurgu"])
    d.text((P + 25, P + 13), etiket, font=f_etiket, fill=r["arka"])
    sayac = f"{no}/{toplam}"
    f_s = font("kalin", 30)
    d.text((W - P - d.textlength(sayac, font=f_s), P + 12), sayac, font=f_s, fill=r["vurgu"])
    d.line([P, H - 190, W - P, H - 190], fill=r["vurgu"], width=2)
    d.text((P, H - 162), AYAR["hesap_adi"], font=font("kalin", 32), fill=r["yazi"])
    d.text((P, H - 118), AYAR["imza"], font=font("normal", 26), fill=r["yazi"])
    if AYAR.get("kurum"):
        d.text((P, H - 80), AYAR["kurum"], font=font("normal", 24), fill=r["vurgu"])
    if no < toplam:
        ok = "kaydırın →"; f_ok = font("normal", 26)
        d.text((W - P - d.textlength(ok, font=f_ok), H - 162), ok, font=f_ok, fill=r["vurgu"])
    return img, d, r, W, H, P


def _cizim_renk(kategori):
    r = AYAR["renkler"][kategori]
    a = tuple(int(r["arka"][i:i + 2], 16) for i in (1, 3, 5)); y = tuple(int(r["yazi"][i:i + 2], 16) for i in (1, 3, 5))
    dolgu = "#" + "".join(f"{(2 * x + z) // 3:02x}" for x, z in zip(y, a))
    return dict(cizgi=r["yazi"], vurgu=r["vurgu"], dolgu=dolgu, zemin=r["arka"])


def kapak_ciz(kategori, icerik, toplam, yol):
    if cizimler.gecerli(icerik.get("kapak_gorsel")):
        img, d, r, W, H, P = _zemin(kategori, 1, toplam)
        y = P + 110
        f_bas = font("kalin", 84)
        for s in satirla(d, icerik["kapak_baslik"], f_bas, W - 2 * P):
            d.text((P, y), s, font=f_bas, fill=r["yazi"]); y += 98
        y += 14
        for s in satirla(d, icerik["kapak_alt"], font("normal", 40), W - 2 * P):
            d.text((P, y), s, font=font("normal", 40), fill=r["vurgu"]); y += 52
        cizimler.ciz(icerik["kapak_gorsel"], img, (P - 20, y + 30, W - P + 20, H - 175), _cizim_renk(kategori))
        img.save(yol, "JPEG", quality=92, optimize=True)
        return
    img, d, r, W, H, P = _zemin(kategori, 1, toplam)
    f_bas = font("kalin", 96)
    satirlar = satirla(d, icerik["kapak_baslik"], f_bas, W - 2 * P)
    y = (H - len(satirlar) * 112) // 2 - 80
    for s in satirlar:
        d.text((P, y), s, font=f_bas, fill=r["yazi"]); y += 112
    y += 30
    d.rectangle([P, y, P + 140, y + 10], fill=r["vurgu"]); y += 60
    for s in satirla(d, icerik["kapak_alt"], font("normal", 46), W - 2 * P):
        d.text((P, y), s, font=font("normal", 46), fill=r["yazi"]); y += 60
    img.save(yol, "JPEG", quality=92, optimize=True)


def sayfa_ciz(kategori, sayfa, no, toplam, yol):
    img, d, r, W, H, P = _zemin(kategori, no, toplam)
    y = P + 130
    f_bas = font("kalin", 66)
    for s in satirla(d, sayfa["baslik"], f_bas, W - 2 * P):
        d.text((P, y), s, font=f_bas, fill=r["yazi"]); y += 80
    y += 15
    d.rectangle([P, y, P + 110, y + 8], fill=r["vurgu"]); y += 45
    gorsel = cizimler.gecerli(sayfa.get("gorsel"))
    f_md = font("normal", 38 if gorsel else 42)
    maddeler = sayfa["maddeler"][:3 if gorsel else 4]
    if gorsel:
        gerek = sum(len(satirla(d, m, f_md, W - 2 * P - 55)) * 52 + 28 for m in maddeler)
        yer = (H - 210) - y - gerek - 30
        if yer >= 220:
            h = min(420, yer)
            cizimler.ciz(sayfa["gorsel"], img, (P + 40, y, W - P - 40, y + h), _cizim_renk(kategori)); y += h + 30
    else:
        y += 20
    lh, ara = (52, 28) if gorsel else (56, 34)
    for madde in maddeler:
        d.ellipse([P, y + 15, P + 22, y + 37], fill=r["vurgu"])
        for s in satirla(d, madde, f_md, W - 2 * P - 55):
            d.text((P + 50, y), s, font=f_md, fill=r["yazi"]); y += lh
        y += ara
    img.save(yol, "JPEG", quality=92, optimize=True)


def kapanis_ciz(kategori, toplam, yol):
    img, d, r, W, H, P = _zemin(kategori, toplam, toplam)
    y = 420
    for s in satirla(d, "Bu içerik genel bilgilendirme amaçlıdır.", font("kalin", 58), W - 2 * P):
        d.text((P, y), s, font=font("kalin", 58), fill=r["yazi"]); y += 74
    y += 40
    for s in satirla(d, "Tanı ve tedavi kişiye özeldir; şikâyetleriniz için bir Kulak Burun Boğaz "
                        "hekimine başvurunuz.", font("normal", 42), W - 2 * P):
        d.text((P, y), s, font=font("normal", 42), fill=r["yazi"]); y += 56
    y += 50
    d.text((P, y), "Kaydedin, ihtiyacı olanla paylaşın.", font=font("kalin", 40), fill=r["vurgu"])
    img.save(yol, "JPEG", quality=92, optimize=True)


def carousel_ciz(kategori, icerik, klasor, ad):
    sayfalar = icerik["sayfalar"][:7]
    toplam = len(sayfalar) + 2
    yollar = [klasor / f"{ad}_01.jpg"]
    kapak_ciz(kategori, icerik, toplam, yollar[0])
    for i, sy in enumerate(sayfalar, start=2):
        yollar.append(klasor / f"{ad}_{i:02d}.jpg")
        sayfa_ciz(kategori, sy, i, toplam, yollar[-1])
    yollar.append(klasor / f"{ad}_{toplam:02d}.jpg")
    kapanis_ciz(kategori, toplam, yollar[-1])
    return yollar


# ---------------------------------------------------------------- Instagram
def graph(yol, method="get", **params):
    """Instagram API çağrısı. Zaman aşımı veya bağlantı hatasında 3 kez dener."""
    url = f"https://graph.facebook.com/{AYAR['graph_api_surumu']}/{yol}"
    files = params.pop("_files", None)
    for deneme in range(3):
        try:
            r = getattr(requests, method)(url, params=params if method == "get" else None,
                                          data=None if method == "get" else params, files=files, timeout=90)
            break
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            if deneme == 2:
                raise
            log(f"  Instagram yanıt vermedi, tekrar deneniyor ({deneme + 2}/3): {str(e)[:80]}")
            time.sleep(20 * (deneme + 1))
    j = r.json()
    if "error" in j:
        raise RuntimeError(f"Instagram API hatası: {j['error'].get('message')}")
    return j


def token_al(sessiz=False):
    """Instagram belirteci 60 gün geçerlidir; program 20 günde bir kendiliğinden yeniler."""
    dosya = KOK / "token.json"
    if dosya.exists():
        t = json.loads(dosya.read_text(encoding="utf-8"))
    elif os.environ.get("IG_TOKEN"):
        t = {"token": os.environ["IG_TOKEN"], "zaman": 0}
    else:
        if sessiz:
            return None
        raise RuntimeError("IG_TOKEN tanımlı değil (gizli.env)")
    if not t["token"].startswith("EAA") and time.time() - t["zaman"] > 20 * 86400:
        try:
            r = requests.get("https://graph.instagram.com/refresh_access_token",
                             params={"grant_type": "ig_refresh_token", "access_token": t["token"]},
                             timeout=60).json()
            if "access_token" in r:
                t = {"token": r["access_token"], "zaman": time.time()}
                dosya.write_text(json.dumps(t), encoding="utf-8")
                os.chmod(dosya, 0o600)
                log("Instagram belirteci yenilendi.")
            elif not sessiz:
                log(f"Belirteç yenilenemedi: {r.get('error', r)}")
        except Exception as e:
            if not sessiz:
                log(f"Belirteç yenilenemedi: {e}")
    return t["token"]


def _imgbb(f):
    anahtar = os.environ.get("IMGBB_API_KEY", "").strip()
    if not anahtar:
        raise RuntimeError("IMGBB_API_KEY tanımlı değil")
    r = requests.post("https://api.imgbb.com/1/upload", params={"key": anahtar, "expiration": 86400},
                      files={"image": f}, timeout=60).json()
    if not r.get("success"):
        raise RuntimeError(f"imgbb: {r.get('error', r)}")
    return r["data"]["url"]


def _uguu(f):
    r = requests.post("https://uguu.se/upload", files={"files[]": f}, timeout=60)
    return r.json()["files"][0]["url"]


def _catbox(f):
    r = requests.post("https://catbox.moe/user/api.php", data={"reqtype": "fileupload"},
                      files={"fileToUpload": f}, timeout=60)
    return r.text.strip()


def _litterbox(f):
    r = requests.post("https://litterbox.catbox.moe/resources/internals/api.php",
                      data={"reqtype": "fileupload", "time": "24h"}, files={"fileToUpload": f}, timeout=60)
    return r.text.strip()


def _0x0(f):
    r = requests.post("https://0x0.st", files={"file": f}, data={"expires": "24"},
                      headers={"User-Agent": "kbb-paylasim/1.0"}, timeout=60)
    return r.text.strip()


SUNUCULAR = [("imgbb", _imgbb), ("uguu", _uguu), ("catbox", _catbox), ("litterbox", _litterbox), ("0x0", _0x0)]


def _bekle(kap, tok):
    for _ in range(36):
        durum = graph(kap, access_token=tok, fields="status_code").get("status_code")
        if durum == "FINISHED":
            return
        if durum == "ERROR":
            raise RuntimeError("Instagram görseli işleyemedi")
        time.sleep(5)
    raise RuntimeError("Instagram konteyneri zamanında hazır olmadı")


def _cocuk_olustur(dosya, ig, tok):
    """Görseli sırayla sunuculara yükler; Instagram görseli alabildiği ilk adresle konteyner oluşturur."""
    for ad, fonk in SUNUCULAR:
        try:
            with open(dosya, "rb") as f:
                url = fonk(f)
            if not url.startswith("https://"):
                raise RuntimeError(f"beklenmeyen yanit: {url[:60]}")
            c = graph(f"{ig}/media", "post", access_token=tok, image_url=url, is_carousel_item="true")["id"]
            _bekle(c, tok)
            return c
        except Exception as e:
            log(f"  {ad} ile olmadi: {str(e)[:120]}")
    raise RuntimeError("Görsel hiçbir sunucu üzerinden Instagram'a aktarılamadı")


def instagram_paylas(gorseller, aciklama):
    tok = token_al()
    cocuklar = [_cocuk_olustur(g, IG_ID, tok) for g in gorseller]
    p = dict(access_token=tok, media_type="CAROUSEL", children=",".join(cocuklar), caption=aciklama)
    try:
        kap = graph(f"{IG_ID}/media", "post", **p, **({"is_ai_generated": "true"} if AYAR.get("ai_etiketi") else {}))["id"]
    except RuntimeError as e:
        if not AYAR.get("ai_etiketi"):
            raise
        log(f"  AI etiketi kabul edilmedi, etiketsiz deneniyor: {e}")
        kap = graph(f"{IG_ID}/media", "post", **p)["id"]
    _bekle(kap, tok)
    yay = graph(f"{IG_ID}/media_publish", "post", access_token=tok, creation_id=kap)["id"]
    link = graph(yay, access_token=tok, fields="permalink").get("permalink", "")
    return yay, link


# ---------------------------------------------------------------- video (Reels)
def seslendir(metin, wav):
    """macOS 'say' ile Türkçe seslendirme. Süreyi saniye olarak döndürür."""
    import wave
    aiff = wav[:-4] + ".aiff"
    subprocess.run(["say", "-v", _ses_adi(), "-r", str(AYAR.get("ses_hizi", 210)), "-o", aiff, metin],
                   check=True, capture_output=True)
    subprocess.run([video._ffmpeg(), "-y", "-loglevel", "error", "-i", aiff, "-ac", "1", "-ar", "44100", wav], check=True)
    with wave.open(wav, "rb") as w:
        return w.getnframes() / w.getframerate()


_SES = None


def _ses_adi():
    """Tercih sırası: Yelda'nın premium/geliştirilmiş sürümü, sonra standart Yelda."""
    global _SES
    if _SES is None:
        r = subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout
        taban = AYAR.get("ses", "Yelda")
        adlar = [satir.split("  ")[0].strip() for satir in r.splitlines() if satir.startswith(taban)]
        for anahtar in ("Premium", "Enhanced", "Geliştirilmiş", "Gelişmiş", "İyileştirilmiş"):
            secim = [a for a in adlar if anahtar.lower() in a.lower()]
            if secim:
                _SES = secim[0]; break
        else:
            _SES = adlar[0] if adlar else taban
        log(f"  Seslendirme sesi: {_SES}")
    return _SES


def _ses_hazir_mi():
    if sys.platform != "darwin":
        return False
    r = subprocess.run(["say", "-v", "?"], capture_output=True, text=True)
    return AYAR.get("ses", "Yelda") in r.stdout


def _ffmpeg_kur():
    try:
        import imageio_ffmpeg  # noqa: F401
    except ImportError:
        log("  imageio-ffmpeg kuruluyor...")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "imageio-ffmpeg"], check=True)


def video_uret(kategori, icerik, klasor):
    _ffmpeg_kur()
    gecici = klasor / "ses"; gecici.mkdir(exist_ok=True)
    if not AYAR.get("seslendirme", True):
        ses = None
    else:
        ses = seslendir if _ses_hazir_mi() else None
        if ses is None:
            log("  Türkçe ses bulunamadı, video sessiz üretilecek.")
    yol = klasor / "reels.mp4"
    sure = video.uret(icerik, kategori, yol, AYAR, font, satirla, cizimler, KONU_ADI[kategori],
                      seslendir=ses, gecici=str(gecici))
    log(f"  Video hazır: {sure:.0f} sn{' (seslendirmeli)' if ses else ''}")
    return yol


def reels_paylas(video_yolu, aciklama):
    """Videoyu Instagram'a doğrudan yükler (geçici sunucu gerekmez) ve Reels olarak yayınlar."""
    tok = token_al()
    p = dict(access_token=tok, media_type="REELS", upload_type="resumable", caption=aciklama,
             share_to_feed="true", thumb_offset=str(AYAR.get("kapak_ms", 2500)))
    try:
        kap = graph(f"{IG_ID}/media", "post", **p, **({"is_ai_generated": "true"} if AYAR.get("ai_etiketi") else {}))["id"]
    except RuntimeError as e:
        if not AYAR.get("ai_etiketi"):
            raise
        log(f"  AI etiketi kabul edilmedi, etiketsiz deneniyor: {e}")
        kap = graph(f"{IG_ID}/media", "post", **p)["id"]
    boyut = os.path.getsize(video_yolu)
    with open(video_yolu, "rb") as f:
        r = requests.post(f"https://rupload.facebook.com/ig-api-upload/{AYAR['graph_api_surumu']}/{kap}",
                          headers={"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(boyut)},
                          data=f, timeout=600).json()
    if not r.get("success"):
        raise RuntimeError(f"Video yüklenemedi: {r}")
    for _ in range(120):                                       # işleme en fazla 10 dk
        durum = graph(kap, access_token=tok, fields="status_code").get("status_code")
        if durum == "FINISHED":
            break
        if durum == "ERROR":
            raise RuntimeError("Instagram videoyu işleyemedi")
        time.sleep(5)
    else:
        raise RuntimeError("Video işleme zaman aşımına uğradı")
    yay = graph(f"{IG_ID}/media_publish", "post", access_token=tok, creation_id=kap)["id"]
    link = graph(yay, access_token=tok, fields="permalink").get("permalink", "")
    return yay, link


# ---------------------------------------------------------------- Telegram onayı
TG_DOSYA = KOK / "telegram.json"


def tg(metod, **kw):
    dosyalar = kw.pop("_files", None)
    r = requests.post(f"https://api.telegram.org/bot{os.environ['TELEGRAM_BOT_TOKEN']}/{metod}",
                      data=kw, files=dosyalar, timeout=90).json()
    if not r.get("ok"):
        raise RuntimeError(f"Telegram: {r.get('description')}")
    return r["result"]


def tg_ayar():
    return json.loads(TG_DOSYA.read_text(encoding="utf-8")) if TG_DOSYA.exists() else {}


def tg_ayar_yaz(a):
    TG_DOSYA.write_text(json.dumps(a), encoding="utf-8")


def tg_hazir():
    return bool(os.environ.get("TELEGRAM_BOT_TOKEN")) and "chat_id" in tg_ayar()


def telegram_kur():
    """Bota /start yazan sohbeti kaydeder. Yalnızca bu sohbetten gelen onaylar kabul edilir."""
    env_yukle()
    if not os.environ.get("TELEGRAM_BOT_TOKEN"):
        print("gizli.env içinde TELEGRAM_BOT_TOKEN boş."); return
    bot = tg("getMe")["username"]
    print(f"Telegram'da @{bot} botunu açıp /start yazın (2 dakika bekleniyor)...")
    bitis, offset = time.time() + 120, None
    while time.time() < bitis:
        for u in tg("getUpdates", timeout=20, **({"offset": offset} if offset else {})):
            offset = u["update_id"] + 1
            m = u.get("message") or {}
            if m.get("text", "").startswith("/start"):
                tg_ayar_yaz({"chat_id": m["chat"]["id"], "offset": offset})
                tg("sendMessage", chat_id=m["chat"]["id"],
                   text="✅ Bağlantı kuruldu. Günlük Instagram gönderileri onayınız için buraya gelecek.")
                print("TELEGRAM KURULDU"); return
    print("2 dakika içinde /start mesajı gelmedi, tekrar deneyin.")


def tg_gonder(klasor, kayit):
    a = tg_ayar(); chat = a["chat_id"]; k = Path(klasor)
    gorseller = sorted(k.glob("*.jpg"))[:10]
    acik = {f"f{i}": open(g, "rb") for i, g in enumerate(gorseller)}
    try:
        medya = [{"type": "photo", "media": f"attach://f{i}"} for i in range(len(gorseller))]
        tg("sendMediaGroup", chat_id=chat, media=json.dumps(medya), _files=acik)
    finally:
        for f in acik.values():
            f.close()
    tg("sendMessage", chat_id=chat, text=(k / "aciklama.txt").read_text(encoding="utf-8")[:4000])
    dugme = {"inline_keyboard": [[{"text": "✅ Paylaş", "callback_data": f"ok|{k.name}"},
                                  {"text": "❌ Reddet", "callback_data": f"no|{k.name}"}]]}
    tg("sendMessage", chat_id=chat, text=f"📌 {kayit['baslik']}\nBu gönderi Instagram'da paylaşılsın mı?",
       reply_markup=json.dumps(dugme))


def _paylasildi_mi(klasor):
    return any(g.get("klasor") == str(klasor) and g.get("durum") == "paylasildi" for g in gecmis_oku())


def tg_bekle(klasor, saat=None):
    """Telegram'dan karar gelene kadar bekler (varsayılan 10 saat). Mac'ten ONAYLA kullanılırsa durur."""
    saat = saat or AYAR.get("telegram_bekleme_saat", 10)
    a = tg_ayar(); chat = a["chat_id"]; bitis = time.time() + saat * 3600
    while time.time() < bitis:
        if _paylasildi_mi(klasor):
            return
        try:
            guncel = tg("getUpdates", timeout=50, allowed_updates=json.dumps(["callback_query"]),
                        **({"offset": a["offset"]} if a.get("offset") else {}))
        except Exception as e:
            log(f"  Telegram bağlantı hatası: {e}"); time.sleep(30); continue
        for u in guncel:
            a["offset"] = u["update_id"] + 1; tg_ayar_yaz(a)
            cq = u.get("callback_query")
            if not cq or cq["message"]["chat"]["id"] != chat:
                continue
            karar, ad = cq["data"].split("|", 1)
            hedef = CIKTI / ad
            mid = cq["message"]["message_id"]
            tg("answerCallbackQuery", callback_query_id=cq["id"])
            if karar == "no":
                gecmis_yaz({**json.loads((hedef / "kayit.json").read_text(encoding="utf-8")), "durum": "reddedildi"})
                tg("editMessageText", chat_id=chat, message_id=mid, text="❌ Reddedildi, paylaşılmadı.")
                log(f"Telegram'dan reddedildi: {ad}")
            elif _paylasildi_mi(hedef):
                tg("editMessageText", chat_id=chat, message_id=mid, text="Bu gönderi zaten paylaşılmış.")
            else:
                tg("editMessageText", chat_id=chat, message_id=mid, text="⏳ Paylaşılıyor...")
                try:
                    link = onayla_ve_paylas(hedef)
                    tg("editMessageText", chat_id=chat, message_id=mid, text=f"✅ Paylaşıldı:\n{link}")
                except Exception as e:
                    tg("editMessageText", chat_id=chat, message_id=mid, text=f"⚠️ Paylaşılamadı: {e}")
            if hedef == Path(klasor):
                return
    tg("sendMessage", chat_id=chat, text="⏰ Bugünkü gönderi için süre doldu, paylaşılmadı. "
                                         "İsterseniz Mac'teki klasörden ONAYLA ile paylaşabilirsiniz.")


# ---------------------------------------------------------------- akış
def temizle_derin(x):
    if isinstance(x, str):
        return temizle(x)
    if isinstance(x, list):
        return [temizle_derin(i) for i in x]
    if isinstance(x, dict):
        return {k: temizle_derin(v) for k, v in x.items()}
    return x


def onay_iste(klasor, kayit):
    """Gönderiyi paylaşmaz; klasöre ONAYLA.command koyar, klasörü açar ve bildirim gönderir."""
    k = Path(klasor)
    (k / "kayit.json").write_text(json.dumps(kayit, ensure_ascii=False), encoding="utf-8")
    betik = k / "ONAYLA.command"
    betik.write_text(f'#!/bin/bash\ncd "{KOK}" && "{KOK}/.venv/bin/python" paylas.py --onayla "{k}"\n'
                     'echo; read -n 1 -p "Kapatmak icin bir tusa basin..."\n', encoding="utf-8")
    os.chmod(betik, 0o755)
    gecmis_yaz({**kayit, "durum": "onay_bekliyor"})
    if sys.platform == "darwin":
        subprocess.run(["open", str(k)], check=False)
    bildirim("Yeni gönderi onay bekliyor", f"{kayit['baslik']} — paylaşmak için klasördeki ONAYLA'ya çift tıklayın")
    log(f"Onay bekliyor: {k}")
    env_yukle()
    if tg_hazir():
        try:
            tg_gonder(k, kayit)
            log("  Telegram'a gönderildi, karar bekleniyor.")
            tg_bekle(k)
        except Exception as e:
            log(f"  Telegram hatası: {e}")


def onayla_ve_paylas(klasor):
    k = Path(klasor)
    kayit = json.loads((k / "kayit.json").read_text(encoding="utf-8"))
    if any(g.get("klasor") == str(k) and g.get("durum") == "paylasildi" for g in gecmis_oku()):
        print("Bu gönderi zaten paylaşılmış."); return None
    env_yukle()
    gorseller = sorted(k.glob("*.jpg"))
    aciklama = (k / "aciklama.txt").read_text(encoding="utf-8")
    print(f"{len(gorseller)} sayfa paylaşılıyor: {kayit['baslik']}")
    try:
        mid, link = instagram_paylas(gorseller, aciklama)
        gecmis_yaz({**kayit, "durum": "paylasildi", "media_id": mid, "link": link})
        log(f"PAYLAŞILDI: {link}")
        bildirim("Instagram paylaşıldı ✅", kayit["baslik"])
        (k / "ONAYLA.command").unlink(missing_ok=True)
        return link
    except Exception as e:
        log(f"HATA: {e}")
        bildirim("Instagram paylaşımı başarısız", str(e))
        raise


def bugun_paylasildi_mi():
    bugun = dt.date.today().isoformat()
    return any(k.get("tarih") == bugun and k.get("durum") in ("paylasildi", "onay_bekliyor") for k in gecmis_oku())


KUYRUK = KOK / "kuyruk.json"


def kuyruktan_paylas():
    """kuyruk.json'da bugünün tarihine ayrılmış hazır bir gönderi varsa onu paylaşır. Paylaştıysa True döner."""
    if not KUYRUK.exists():
        return False
    kuyruk = json.loads(KUYRUK.read_text(encoding="utf-8"))
    bugun = dt.date.today().isoformat()
    sira = [g for g in kuyruk if g["tarih"] == bugun]
    if not sira:
        return False
    g = sira[0]; k = KOK / g["klasor"]
    log(f"Hazır gönderi paylaşılıyor: {k.name}")
    kayit = json.loads((k / "kayit.json").read_text(encoding="utf-8"))
    kayit.update(tarih=bugun, klasor=str(k))
    aciklama = (k / "aciklama.txt").read_text(encoding="utf-8")
    try:
        v = k / "reels.mp4"
        if not v.exists():
            v = video_uret(g["kategori"], json.loads((k / "icerik.json").read_text(encoding="utf-8")), k)
        mid, link = reels_paylas(v, aciklama)
        gecmis_yaz({**kayit, "durum": "paylasildi", "media_id": mid, "link": link})
        log(f"PAYLAŞILDI: {link}")
        bildirim("Instagram paylaşıldı ✅", kayit.get("baslik", ""))
    except Exception as e:
        gecmis_yaz({**kayit, "durum": "hata", "hata": str(e)})
        log(f"HATA (hazır gönderi): {e}")
        bildirim("Instagram paylaşımı başarısız", str(e))
        raise
    finally:
        KUYRUK.write_text(json.dumps([x for x in kuyruk if x is not g], ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def tekrar_paylas():
    """Bugün üretilip paylaşılamamış son gönderiyi (video varsa Reels, yoksa carousel) yeniden paylaşır."""
    env_yukle()
    if bugun_paylasildi_mi():
        print("Bugün zaten paylaşım yapılmış."); return
    bugun = dt.date.today().isoformat()
    adaylar = [g for g in gecmis_oku() if g.get("tarih") == bugun and g.get("durum") == "hata" and g.get("klasor")]
    if not adaylar:
        print("Bugün paylaşılamamış bir gönderi bulunamadı."); return
    kayit = adaylar[-1]; k = Path(kayit["klasor"])
    aciklama = (k / "aciklama.txt").read_text(encoding="utf-8")
    log(f"Yeniden paylaşılıyor: {k.name}")
    v = k / "reels.mp4"
    if v.exists():
        mid, link = reels_paylas(v, aciklama)
    else:
        mid, link = instagram_paylas(sorted(k.glob("*.jpg")), aciklama)
    gecmis_yaz({**kayit, "durum": "paylasildi", "media_id": mid, "link": link})
    log(f"PAYLAŞILDI: {link}")
    bildirim("Instagram paylaşıldı ✅", kayit.get("baslik", ""))


def calistir(deneme=False, konu=None, baslik=None):
    env_yukle()
    if not deneme and bugun_paylasildi_mi():
        log("Bugün zaten paylaşım yapılmış, çıkılıyor."); return
    if not deneme and not konu and kuyruktan_paylas():
        return
    kategori = konu or AYAR["haftalik_plan"][GUNLER[dt.date.today().weekday()]]

    for deneme_no in range(1, 4):                              # denetimden geçemezse 3 kez yeniden üret
        alt_konu, son = alt_konu_sec(kategori)
        if baslik:
            alt_konu = baslik
        log(f"[{deneme_no}/3] {KONU_ADI[kategori]} — {alt_konu}")
        try:
            icerik = temizle_derin(icerik_uret(kategori, alt_konu, son))
            onay, gerekce, icerik = denetle(icerik)
        except Exception as e:
            log(f"  Üretim hatası: {e}"); continue
        if onay:
            break
        log(f"  Denetim reddetti: {gerekce}")
    else:
        log("3 denemede de denetimden geçen içerik üretilemedi, bugün paylaşım yok.")
        bildirim("Instagram otomatik", "Bugünkü içerik denetimden geçmedi, paylaşım yapılmadı.")
        return

    ad = f"{dt.date.today().isoformat()}_{kategori}"
    klasor = CIKTI / ad
    klasor.mkdir(parents=True, exist_ok=True)
    for eski in klasor.glob('*.jpg'):
        eski.unlink()
    gorseller = carousel_ciz(kategori, icerik, klasor, ad)
    aciklama = aciklama_olustur(icerik)
    (klasor / "aciklama.txt").write_text(aciklama, encoding="utf-8")
    kayit = dict(tarih=dt.date.today().isoformat(), kategori=kategori, alt_konu=alt_konu,
                 baslik=icerik["kapak_baslik"], klasor=str(klasor))

    (klasor / "icerik.json").write_text(json.dumps(icerik, ensure_ascii=False, indent=2), encoding="utf-8")
    video_yolu = None
    if AYAR.get("format", "video") == "video":
        try:
            video_yolu = video_uret(kategori, icerik, klasor)
        except Exception as e:
            log(f"  Video üretilemedi, carousel paylaşılacak: {e}")

    if deneme:
        log(f"DENEME: {klasor} hazır ({len(gorseller)} sayfa{', video' if video_yolu else ''}, paylaşılmadı)."); return
    if AYAR.get("onay_iste", False):
        onay_iste(klasor, kayit); return

    try:
        mid = None
        if video_yolu:
            for tur in range(3):                               # Instagram geçici yavaşlarsa 20 dk arayla tekrar
                try:
                    mid, link = reels_paylas(video_yolu, aciklama); break
                except Exception as e:
                    log(f"  Reels paylaşılamadı ({tur + 1}/3): {str(e)[:150]}")
                    if tur < 2:
                        time.sleep(AYAR.get("tekrar_bekleme_dk", 20) * 60)
            if mid is None:
                log("  Reels 3 denemede paylaşılamadı, carousel deneniyor.")
        if mid is None:
            mid, link = instagram_paylas(gorseller, aciklama)
        gecmis_yaz({**kayit, "durum": "paylasildi", "media_id": mid, "link": link})
        log(f"PAYLAŞILDI: {link}")
        bildirim("Instagram paylaşıldı ✅", icerik["kapak_baslik"])
    except Exception as e:
        gecmis_yaz({**kayit, "durum": "hata", "hata": str(e)})
        log(f"HATA: {e}")
        bildirim("Instagram paylaşımı başarısız", str(e))
        raise


ORNEK = {
    "kapak_baslik": "Her horlama zararsız mı?",
    "kapak_alt": "Basit bir ses mi, yoksa uyku apnesinin habercisi mi?",
    "sayfalar": [
        {"baslik": "Horlama nasıl oluşur?", "maddeler": [
            "Uykuda boğaz kasları gevşer, hava yolu daralır",
            "Daralan yoldan geçen hava yumuşak dokuları titreştirir",
            "Bu titreşim duyduğumuz horlama sesini oluşturur"]},
        {"baslik": "Kimlerde daha sık?", "maddeler": [
            "Burun tıkanıklığı, septum eğriliği olanlarda",
            "Kilo artışı, alkol ve sigara kullanımında",
            "Geniz eti ve bademciği büyük çocuklarda"]},
        {"baslik": "Uyarı işaretleri", "maddeler": [
            "Uykuda nefes durmaları fark ediliyorsa",
            "Gündüz aşırı uykululuk ve dikkat dağınıklığı",
            "Sabah baş ağrısı, gece sık idrara kalkma"]},
        {"baslik": "Nasıl değerlendirilir?", "maddeler": [
            "KBB muayenesi ile burun ve boğaz incelenir",
            "Gerekirse uyku testi ile apne varlığı araştırılır"]},
        {"baslik": "Ne zaman hekime başvurmalı?", "maddeler": [
            "Horlama düzenli ve yüksek sesliyse",
            "Nefes durması veya gündüz yorgunluk eşlik ediyorsa"]}],
}

if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--deneme", action="store_true", help="Paylaşmadan üret")
    a.add_argument("--konu", choices=list(KONU_ADI), help="Kategoriyi zorla")
    a.add_argument("--baslik", help="Belirli bir alt konu (ör. 'Kulak zarı delinmesi ve işitme kaybı')")
    a.add_argument("--tekrar", action="store_true", help="Bugün paylaşılamamış gönderiyi yeniden paylaş")
    a.add_argument("--telegram-kur", action="store_true", help="Telegram onay botunu bağla")
    a.add_argument("--onayla", metavar="KLASOR", help="Onay bekleyen gönderiyi paylaş")
    a.add_argument("--kart-test", action="store_true", help="API kullanmadan örnek kartlar çiz")
    x = a.parse_args()
    if x.tekrar:
        tekrar_paylas(); sys.exit()
    if x.telegram_kur:
        telegram_kur(); sys.exit()
    if x.onayla:
        onayla_ve_paylas(x.onayla); sys.exit()
    if x.kart_test:
        for k in KONU_ADI:
            kl = CIKTI / f"ornek_{k}"; kl.mkdir(parents=True, exist_ok=True)
            carousel_ciz(k, ORNEK, kl, f"ornek_{k}")
        print("Örnek kartlar cikti/ klasöründe.")
    else:
        calistir(deneme=x.deneme, konu=x.konu, baslik=x.baslik)
