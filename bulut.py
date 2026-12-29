#!/usr/bin/env python3
"""
Bulut sürümü: günlük Instagram Reels'ini üretir. İçeriği zamanlanmış Claude görevi yazar,
bu betik çizer, videoyu üretir ve geçmişi tutar. Paylaşım Windsor bağlantısıyla yapılır.

  python3 bulut.py durum                 -> bugünün konusu, kurallar ve çizim listesi (JSON)
  python3 bulut.py uret icerik.json      -> denetler, kartları ve videoyu videolar/<ad>/ içine üretir
  python3 bulut.py kaydet <ad> <media_id> <link>   -> geçmişe "paylasildi" olarak ekler
  python3 bulut.py hata <ad> "<mesaj>"   -> geçmişe "hata" olarak ekler
  python3 bulut.py os_sirada             -> sıradaki öncesi-sonrası gönderisi (görseller herkese açık adreste)
  python3 bulut.py os_kaydet <no> <media_id> -> öncesi-sonrası paylaşımını geçmişe ekler
  python3 bulut.py sirada                -> bekleyenler.json'daki sıradaki hazır video
  python3 bulut.py cikar <ad>            -> paylaşılan videoyu bekleyenler listesinden çıkarır
"""
import datetime as dt, json, subprocess, sys
from pathlib import Path
from zoneinfo import ZoneInfo

import paylas as P
import cizimler

KOK = Path(__file__).resolve().parent
VIDEOLAR = KOK / "videolar"
SITE = "https://alperyenigun.github.io/instagram-icerik"
TZ = ZoneInfo("Europe/Istanbul")


def bugun():
    return dt.datetime.now(TZ).date()


def _ffmpeg_hazir():
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return
    except Exception:
        pass
    try:
        import imageio_ffmpeg  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages",
                        "imageio-ffmpeg"], check=False)


def siradaki_kategori():
    """Konu videoları sabit sırayla döner: son paylaşılan konu videosunun kategorisinden sonraki."""
    sira = P.AYAR.get("konu_sirasi") or list(P.AYAR["konular"])
    g = [x for x in P.gecmis_oku() if x.get("durum") in ("paylasildi", "atlandi") and x.get("kaynak") == "bulut"
         and x.get("kategori") in sira and not x.get("sira_disi")]
    if not g:
        return sira[0]
    return sira[(sira.index(g[-1]["kategori"]) + 1) % len(sira)]


def sabit_video():
    """bekleyenler.json'da "tarih" alanı olan ve günü gelmiş video: konu sırasını beklemeden paylaşılır."""
    f = KOK / "bekleyenler.json"
    q = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    q = sorted((x for x in q if x.get("tarih") and x["tarih"] <= bugun().isoformat()), key=lambda x: x["tarih"])
    return q[0] if q else None


def durum():
    g = P.gecmis_oku()
    tarih = bugun().isoformat()
    paylasildi = any(k.get("tarih") == tarih and k.get("durum") == "paylasildi" for k in g)
    kategori = siradaki_kategori()
    alt_konu, son = P.alt_konu_sec(kategori)
    sabit = sabit_video()
    print(json.dumps({
        **({"sabit_video": sabit["ad"], "sabit_video_notu": "Kullanıcı bugün için bu hazır videoyu seçti: "
            "hekim videosu adımını atla, `bulut.py sirada` çıktısındaki videoyu paylaş."} if sabit else {}),
        "tarih": tarih,
        "bugun_paylasildi": paylasildi,
        "kategori": kategori,
        "kategori_adi": P.KONU_ADI[kategori],
        "alt_konu": alt_konu,
        "son_konular": son,
        "cizim_anahtarlari": cizimler.mevcut_aciklamalar(),
        "yasakli_ifadeler": P.AYAR["yasakli_ifadeler"],
        "kurallar": P.KURALLAR.strip(),
    }, ensure_ascii=False, indent=2))


GEREKLI = ("kapak_baslik", "kapak_alt", "kapak_gorsel", "sayfalar", "aciklama", "etiketler")


def uret(icerik_yolu):
    icerik = P.temizle_derin(json.loads(Path(icerik_yolu).read_text(encoding="utf-8")))
    eksik = [k for k in GEREKLI if k not in icerik]
    if eksik:
        sys.exit(f"HATA: eksik alanlar: {eksik}")
    yasak = P._yasakli(icerik)
    if yasak:
        sys.exit(f"HATA: yasaklı ifade: {yasak}")
    kategori = icerik.get("kategori") or siradaki_kategori()
    ad = f"{bugun().isoformat()}_{kategori}"
    klasor = VIDEOLAR / ad
    klasor.mkdir(parents=True, exist_ok=True)
    for eski in klasor.glob("*"):
        eski.unlink()
    gorseller = P.carousel_ciz(kategori, icerik, klasor, ad)
    gorseller[0].rename(klasor / "kapak.jpg")
    for f in gorseller[1:]:
        f.unlink()
    _ffmpeg_hazir()
    P.AYAR["seslendirme"] = False
    sure = P.video.uret(icerik, kategori, klasor / "reels.mp4", P.AYAR, P.font, P.satirla, cizimler,
                        P.KONU_ADI[kategori])
    aciklama = P.aciklama_olustur(icerik)
    (klasor / "aciklama.txt").write_text(aciklama, encoding="utf-8")
    (klasor / "icerik.json").write_text(json.dumps(icerik, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "ad": ad, "kategori": kategori, "sure_sn": round(sure),
        "video_url": f"{SITE}/videolar/{ad}/reels.mp4",
        "kapak_url": f"{SITE}/videolar/{ad}/kapak.jpg",
        "aciklama_dosyasi": str(klasor / "aciklama.txt"),
        "boyut_mb": round((klasor / "reels.mp4").stat().st_size / 1e6, 1),
    }, ensure_ascii=False, indent=2))


def _kayit(ad, **ek):
    klasor = VIDEOLAR / ad
    icerik = json.loads((klasor / "icerik.json").read_text(encoding="utf-8")) if (klasor / "icerik.json").exists() else {}
    kategori = ad.split("_", 1)[1]
    if icerik.get("sira_disi"):      # tarihi elle seçilen video konu sırasını ilerletmez
        ek["sira_disi"] = True
    P.gecmis_yaz(dict(tarih=ad[:10], kategori=kategori, alt_konu=icerik.get("alt_konu", ""),
                      baslik=icerik.get("kapak_baslik", ""), klasor=ad, kaynak="bulut", **ek))


if __name__ == "__main__":
    k = sys.argv[1:] or ["durum"]
    if k[0] == "durum":
        durum()
    elif k[0] == "uret":
        uret(k[1])
    elif k[0] == "kaydet":
        _kayit(k[1], durum="paylasildi", media_id=k[2], link=k[3] if len(k) > 3 else "")
    elif k[0] == "sirada":
        q = json.loads((KOK / "bekleyenler.json").read_text(encoding="utf-8")) if (KOK / "bekleyenler.json").exists() else []
        kat = siradaki_kategori()   # yalnız sıradaki konudan hazır video varsa onu kullan
        sabit = sabit_video()       # günü gelmiş sabit tarihli video her şeyden önce gelir
        q = [sabit] if sabit else [x for x in q if x["ad"].split("_", 1)[1] == kat and not x.get("tarih")]
        if not q:
            print(json.dumps({"bos": True}))
        else:
            ad = q[0]["ad"]
            print(json.dumps({**q[0], "kalan": len(q),
                              "video_url": f"{SITE}/videolar/{ad}/reels.mp4",
                              "kapak_url": f"{SITE}/videolar/{ad}/kapak.jpg",
                              "aciklama_dosyasi": str(VIDEOLAR / ad / "aciklama.txt")}, ensure_ascii=False, indent=2))
    elif k[0] == "cikar":
        f = KOK / "bekleyenler.json"
        q = [x for x in json.loads(f.read_text(encoding="utf-8")) if x["ad"] != k[1]]
        f.write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf-8")
    elif k[0] == "os_sirada":
        # Öncesi-sonrası kuyruğu: en uzun süredir paylaşılmamış gönderi (hiç paylaşılmamışlar önce, sırayla).
        q = json.loads((KOK / "oncesi_sonrasi.json").read_text(encoding="utf-8"))
        g = [x for x in P.gecmis_oku() if x.get("tur") == "oncesi_sonrasi" and x.get("durum") == "paylasildi"]
        son = {}
        for x in g:
            son[x["no"]] = max(son.get(x["no"], ""), x["tarih"])
        q.sort(key=lambda x: (son.get(x["no"], ""), x["no"]))
        print(json.dumps({**q[0], "daha_once_paylasildi": son.get(q[0]["no"])}, ensure_ascii=False, indent=2))
    elif k[0] == "os_kaydet":
        P.gecmis_yaz(dict(tarih=bugun().isoformat(), tur="oncesi_sonrasi", no=int(k[1]), media_id=k[2],
                          kaynak="bulut", durum="paylasildi", kategori="oncesi_sonrasi"))
    elif k[0] == "hata":
        _kayit(k[1], durum="hata", hata=k[2])
    else:
        sys.exit(__doc__)
