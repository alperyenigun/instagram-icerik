"""Gönderi içeriğinden animasyonlu dikey video (Reels, 1080x1920) üretir.
Kareler Pillow ile çizilir, ffmpeg ile MP4'e kodlanır (imageio-ffmpeg paketindeki ffmpeg kullanılır)."""
import math
import subprocess

from PIL import Image, ImageDraw

W, H, FPS = 1080, 1920, 30
P = 90                      # kenar boşluğu
UST, ALT = 230, 1650        # Instagram arayüzünün kapatmadığı güvenli alan


def _ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _yumusak(x):            # 0-1 arası yumuşak geçiş
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _hex(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


class _Sahne:
    """Bir sahne: başlık, isteğe bağlı çizim, maddeler. sure saniye cinsinden."""

    def __init__(self, tur, baslik, alt="", maddeler=(), gorsel=None):
        self.tur, self.baslik, self.alt, self.maddeler, self.gorsel = tur, baslik, alt, list(maddeler), gorsel
        okuma = len(baslik + alt + " ".join(self.maddeler)) / 16.0
        self.sure = max(3.5, min(8.5, 1.6 + 0.9 * len(self.maddeler) + okuma * 0.55))


def uret(icerik, kategori, yol, ayar, font, satirla, cizimler, konu_adi, seslendir=None, gecici=None):
    """seslendir(metin, wav_yolu) -> saniye. Verilirse her sahne seslendirilir ve süresi sese göre ayarlanır."""
    r = ayar["renkler"][kategori]
    a = tuple(int(r["arka"][i:i + 2], 16) for i in (1, 3, 5))
    y = tuple(int(r["yazi"][i:i + 2], 16) for i in (1, 3, 5))
    renk = dict(cizgi=r["yazi"], vurgu=r["vurgu"], zemin=r["arka"],
                dolgu="#" + "".join(f"{(2 * p + q) // 3:02x}" for p, q in zip(y, a)))

    sahneler = [_Sahne("kapak", icerik["kapak_baslik"], icerik.get("kapak_alt", ""), gorsel=icerik.get("kapak_gorsel"))]
    sahneler[0].anlatim = icerik.get("kapak_anlatim") or f"{icerik['kapak_baslik']} {icerik.get('kapak_alt', '')}"
    secili = icerik["sayfalar"] if len(icerik["sayfalar"]) <= 5 else icerik["sayfalar"][:4] + icerik["sayfalar"][-1:]
    for s in secili:
        sh = _Sahne("sayfa", s["baslik"], maddeler=s["maddeler"][:3], gorsel=s.get("gorsel"))
        sh.anlatim = s.get("anlatim") or (s["baslik"] + ". " + ". ".join(s["maddeler"][:3]) + ".")
        sahneler.append(sh)
    kapanis = _Sahne("kapanis", "Kaydedin, ihtiyacı olanla paylaşın.",
                     "Bu içerik genel bilgilendirme amaçlıdır. Tanı ve tedavi için bir Kulak Burun Boğaz hekimine başvurunuz.")
    kapanis.sure = 4.0
    kapanis.anlatim = "Bu bilgileri kaydedin, ihtiyacı olanla paylaşın. Tanı ve tedavi için bir kulak burun boğaz hekimine başvurun."
    sahneler.append(kapanis)

    # seslendirme: her sahnenin sesi üretilir, sahne süresi sese göre uzar
    ses_dosyalari = []
    if seslendir:
        import os, wave
        gecici = gecici or os.path.dirname(str(yol))
        for i, sh in enumerate(sahneler):
            wav = os.path.join(gecici, f"ses_{i:02d}.wav")
            sh.ses = seslendir(sh.anlatim, wav)
            sh.sure = max(2.8, sh.ses + 0.45)
            ses_dosyalari.append(wav)

    # çizimleri bir kez hazırla (her karede yeniden çizmemek için)
    hazir = {}
    for s in sahneler:
        if s.gorsel and cizimler.gecerli(s.gorsel) and s.gorsel not in hazir:
            boy = (W - 2 * P, 620 if s.tur == "kapak" else 460)
            katman = Image.new("RGBA", boy, (0, 0, 0, 0))
            cizimler.ciz(s.gorsel, katman, (0, 0, boy[0], boy[1]), renk)
            hazir[s.gorsel] = katman

    f_etiket, f_bas_k, f_bas_s = font("kalin", 32), font("kalin", 92), font("kalin", 72)
    f_alt, f_md, f_hesap, f_imza = font("normal", 44), font("normal", 44), font("kalin", 36), font("normal", 28)
    etiket = konu_adi.replace("i", "İ").replace("ı", "I").upper()
    toplam = sum(s.sure for s in sahneler)
    kare_say = int(toplam * FPS)

    ses_girdi = ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    if ses_dosyalari:
        import os, wave
        iz = os.path.join(gecici, "ses_tum.wav")
        with wave.open(iz, "wb") as out:
            out.setnchannels(1); out.setsampwidth(2); out.setframerate(44100)
            for sh, wav in zip(sahneler, ses_dosyalari):
                with wave.open(wav, "rb") as w:
                    veri = w.readframes(w.getnframes())
                hedef = int(sh.sure * FPS) / FPS
                sessizlik = max(0, int(hedef * 44100) - len(veri) // 2)
                out.writeframes(veri[:int(hedef * 44100) * 2] + b"\x00\x00" * sessizlik)
        ses_girdi = ["-i", iz]
    komut = [_ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", *ses_girdi, "-shortest",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20",
             "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-movflags", "+faststart", str(yol)]
    proc = subprocess.Popen(komut, stdin=subprocess.PIPE)

    zemin = Image.new("RGB", (W, H), r["arka"])
    zd = ImageDraw.Draw(zemin)
    for i in range(H):                                   # hafif dikey degrade
        k = i / H * 0.10
        zd.line([(0, i), (W, i)], fill=tuple(int(c * (1 - k)) for c in a))

    baslangic = 0.0
    for no, s in enumerate(sahneler):
        n = int(s.sure * FPS)
        for k in range(n):
            t = k / FPS
            img = zemin.copy(); d = ImageDraw.Draw(img, "RGBA")
            # ilerleme çubuğu ve rozet
            ilerleme = (baslangic + t) / toplam
            d.rectangle([P, UST - 70, W - P, UST - 64], fill=_hex(r["yazi"], 50))
            d.rectangle([P, UST - 70, P + (W - 2 * P) * ilerleme, UST - 64], fill=_hex(r["vurgu"]))
            tw = d.textlength(etiket, font=f_etiket)
            d.rounded_rectangle([P, UST - 30, P + tw + 50, UST + 30], radius=30, fill=_hex(r["vurgu"]))
            d.text((P + 25, UST - 17), etiket, font=f_etiket, fill=_hex(r["arka"]))

            cik = _yumusak((s.sure - t) / 0.35)             # sahne sonu solma
            y0 = UST + 90
            # başlık: kelime kelime
            fb = f_bas_k if s.tur == "kapak" else f_bas_s
            satir_h = 108 if s.tur == "kapak" else 86
            kelime_no = 0
            for satir in satirla(d, s.baslik, fb, W - 2 * P):
                x = P
                for kel in satir.split():
                    g = _yumusak((t - 0.12 * kelime_no) / 0.3)
                    d.text((x, y0 + 30 * (1 - g)), kel, font=fb, fill=_hex(r["yazi"], int(255 * g * cik)))
                    x += d.textlength(kel + " ", font=fb); kelime_no += 1
                y0 += satir_h
            bas_bitti = 0.12 * kelime_no + 0.3
            if s.alt:
                y0 += 20
                g = _yumusak((t - bas_bitti) / 0.4)
                for satir in satirla(d, s.alt, f_alt, W - 2 * P):
                    d.text((P, y0), satir, font=f_alt, fill=_hex(r["vurgu"], int(255 * g * cik))); y0 += 58
            if s.tur == "sayfa":
                g = _yumusak((t - 0.2) / 0.4)
                d.rectangle([P, y0 + 12, P + int(130 * g), y0 + 22], fill=_hex(r["vurgu"], int(255 * cik)))
                y0 += 50
            # çizim: soldan sağa açılır
            if s.gorsel in hazir:
                katman = hazir[s.gorsel]
                g = _yumusak((t - bas_bitti) / 1.2)
                if g > 0:
                    gen = int(katman.width * g)
                    parca = katman.crop((0, 0, max(1, gen), katman.height))
                    if cik < 1:
                        parca.putalpha(parca.getchannel("A").point(lambda v: int(v * cik)))
                    img.paste(parca, (P, y0 + 30), parca)
                y0 += katman.height + 60
            # maddeler: sırayla kayarak
            for m_no, madde in enumerate(s.maddeler):
                if getattr(s, "ses", None):
                    pay = max(0.6, (s.ses - bas_bitti) / max(1, len(s.maddeler)))
                    g = _yumusak((t - bas_bitti - 0.2 - pay * m_no) / 0.45)
                else:
                    g = _yumusak((t - bas_bitti - 0.5 - 0.8 * m_no) / 0.45)
                if g <= 0:
                    continue
                dx = int(60 * (1 - g)); al = int(255 * g * cik)
                d.ellipse([P + dx, y0 + 17, P + 24 + dx, y0 + 41], fill=_hex(r["vurgu"], al))
                for satir in satirla(d, madde, f_md, W - 2 * P - 60):
                    d.text((P + 55 + dx, y0), satir, font=f_md, fill=_hex(r["yazi"], al)); y0 += 58
                y0 += 34
            # alt bilgi
            d.line([P, ALT, W - P, ALT], fill=_hex(r["vurgu"]), width=2)
            d.text((P, ALT + 22), ayar["hesap_adi"], font=f_hesap, fill=_hex(r["yazi"]))
            d.text((P, ALT + 72), ayar["imza"], font=f_imza, fill=_hex(r["yazi"]))
            if ayar.get("kurum"):
                d.text((P, ALT + 110), ayar["kurum"], font=f_imza, fill=_hex(r["vurgu"]))
            proc.stdin.write(img.tobytes())
        baslangic += s.sure
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("Video kodlanamadı (ffmpeg)")
    return toplam
