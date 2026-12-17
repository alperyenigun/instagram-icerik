"""Özgün vektör tarzı çizimler (Pillow ile, ek kütüphane gerektirmez).
Her çizim: ciz(img, kutu=(x0, y0, x1, y1), renk=dict(cizgi, vurgu, dolgu, zemin)).
3 kat büyük çizilip küçültülür; kenarlar yumuşak olur."""
import math
from PIL import Image, ImageDraw, ImageFont

S = 3  # süper örnekleme


def _font(boy, kalin=False):
    adaylar = (["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
               if kalin else ["/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    for a in adaylar:
        try:
            return ImageFont.truetype(a, boy * S)
        except OSError:
            pass
    return ImageFont.load_default()


def _rgba(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


class _Tuval:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def p(self, *xy):  # birim (0-1) koordinatları piksele çevir
        return [(x * self.w * S, y * self.h * S) for x, y in zip(xy[::2], xy[1::2])]

    def cizgi(self, noktalar, renk, kalinlik, a=255):
        pts = self.p(*noktalar); w = int(kalinlik * S); rr = w / 2
        katman = Image.new("RGBA", self.im.size, (0, 0, 0, 0)); kd = ImageDraw.Draw(katman)
        kd.line(pts, fill=_rgba(renk, 255), width=w)
        for x, y in pts:
            kd.ellipse([x - rr, y - rr, x + rr, y + rr], fill=_rgba(renk, 255))
        if a < 255:
            katman.putalpha(katman.getchannel("A").point(lambda v: v * a // 255))
        self.im.alpha_composite(katman)

    def egri(self, fonk, t0, t1, renk, kalinlik, n=200, a=255):
        pts = []
        for i in range(n + 1):
            x, y = fonk(t0 + (t1 - t0) * i / n)
            pts += [x, y]
        self.cizgi(pts, renk, kalinlik, a)

    def elips(self, x0, y0, x1, y1, dolgu=None, cizgi=None, kalinlik=2, a=255):
        (a0, b0), (a1, b1) = self.p(x0, y0, x1, y1)
        self.d.ellipse([a0, b0, a1, b1], fill=_rgba(dolgu, a) if dolgu else None,
                       outline=_rgba(cizgi) if cizgi else None, width=int(kalinlik * S))

    def kutu(self, x0, y0, x1, y1, dolgu=None, cizgi=None, kalinlik=2, r=0.02, a=255):
        (a0, b0), (a1, b1) = self.p(x0, y0, x1, y1)
        self.d.rounded_rectangle([a0, b0, a1, b1], radius=r * self.w * S, fill=_rgba(dolgu, a) if dolgu else None,
                                 outline=_rgba(cizgi) if cizgi else None, width=int(kalinlik * S))

    def poligon(self, noktalar, dolgu, a=255):
        self.d.polygon(self.p(*noktalar), fill=_rgba(dolgu, a))

    def yazi(self, x, y, metin, renk, boy, kalin=False, orta=True):
        f = _font(max(12, int(boy * self.w / 460)), kalin)
        X, Y = x * self.w * S, y * self.h * S
        if orta:
            X -= self.d.textlength(metin, font=f) / 2
        self.d.text((X, Y), metin, font=f, fill=_rgba(renk))

    def yapistir(self, img, kutu):
        kucuk = self.im.resize((self.w, self.h), Image.LANCZOS)
        img.paste(kucuk, (int(kutu[0]), int(kutu[1])), kucuk)


def _spline(pts, n=12):
    P = list(zip(pts[::2], pts[1::2])); out = []
    for i in range(len(P) - 1):
        p0 = P[max(i - 1, 0)]; p1 = P[i]; p2 = P[i + 1]; p3 = P[min(i + 2, len(P) - 1)]
        for k in range(n):
            t = k / n; t2 = t * t; t3 = t2 * t
            for j in (0, 1):
                out.append(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                  + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3))
    out += list(P[-1]); return out


def _hazir(kutu):
    x0, y0, x1, y1 = kutu
    return _Tuval(int(x1 - x0), int(y1 - y0))


# ---------------------------------------------------------------- çizimler
def nefes_grafik(img, kutu, r):
    """Nefes dalgası; ortada düzleşen 'nefes duraklaması' bölümü."""
    t = _hazir(kutu)
    def f(x):
        zarf = min(1.0, max(0.0, (abs(x - 0.5) - 0.12) / 0.05))
        return x, 0.50 - 0.24 * zarf * math.sin(x * 12 * math.pi)
    t.kutu(0.37, 0.18, 0.63, 0.82, dolgu=r["vurgu"], a=28, r=0.03)
    t.cizgi([0.37, 0.18, 0.37, 0.82], r["vurgu"], 2, a=180)
    t.cizgi([0.63, 0.18, 0.63, 0.82], r["vurgu"], 2, a=180)
    t.yazi(0.5, 0.04, "Nefes duraklaması", r["vurgu"], 22, kalin=True)
    t.egri(lambda u: (0.03 + 0.94 * f(u)[0], f(u)[1]), 0, 1, r["cizgi"], 5, 300)
    t.yazi(0.17, 0.88, "normal solunum", r["cizgi"], 18)
    t.yazi(0.83, 0.88, "normal solunum", r["cizgi"], 18)
    t.yapistir(img, kutu)


def hava_yolu(img, kutu, r):
    """Açık ve daralmış üst hava yolu karşılaştırması (yan kesit, şematik)."""
    t = _hazir(kutu)
    for i, (baslik, daral) in enumerate([("Açık hava yolu", 0.0), ("Daralmış hava yolu", 0.75)]):
        ox = 0.06 + i * 0.5
        # baş-boyun silueti (yan profil, sola bakıyor)
        t.egri(lambda u, ox=ox: (ox + 0.05 + 0.32 * (0.5 - 0.5 * math.cos(u * math.pi)) * 0 + 0.06 * math.sin(u * math.pi) + 0.02,
                                  0.10 + 0.70 * u), 0, 1, r["cizgi"], 4, 200, a=140)
        # hava yolu borusu: iki duvar
        def duvar(u, taraf, ox=ox, daral=daral):
            genis = 0.075 * (1 - daral * math.exp(-((u - 0.45) / 0.12) ** 2))
            return ox + 0.22 + taraf * genis, 0.12 + 0.68 * u
        t.egri(lambda u: duvar(u, -1), 0, 1, r["cizgi"], 5)
        t.egri(lambda u: duvar(u, +1), 0, 1, r["cizgi"], 5)
        # hava akışı okları
        for k in range(4):
            y = 0.20 + k * 0.15
            gecis = daral and 0.38 < (y - 0.12) / 0.68 < 0.55
            renk = r["vurgu"] if not gecis else r["cizgi"]
            t.cizgi([ox + 0.22, y, ox + 0.22, y + 0.07], renk, 4, a=255 if not gecis else 90)
            t.poligon([ox + 0.205, y + 0.06, ox + 0.235, y + 0.06, ox + 0.22, y + 0.095], renk, a=255 if not gecis else 90)
        if daral:
            t.elips(ox + 0.15, 0.36, ox + 0.29, 0.56, cizgi=r["vurgu"], kalinlik=3)
        t.yazi(ox + 0.22, 0.86, baslik, r["vurgu"] if daral else r["cizgi"], 16, kalin=True)
    t.yapistir(img, kutu)


def uyuyan(img, kutu, r):
    """Yatakta uyuyan kişi, 'Zzz' ve ses dalgaları (horlama)."""
    t = _hazir(kutu)
    t.kutu(0.08, 0.58, 0.92, 0.70, dolgu=r["cizgi"], a=60, r=0.02)          # yatak
    t.kutu(0.08, 0.70, 0.11, 0.86, dolgu=r["cizgi"], a=80, r=0.005)
    t.kutu(0.89, 0.70, 0.92, 0.86, dolgu=r["cizgi"], a=80, r=0.005)
    t.kutu(0.10, 0.47, 0.30, 0.60, dolgu=r["cizgi"], a=110, r=0.04)          # yastık
    t.elips(0.16, 0.34, 0.32, 0.56, dolgu=r["dolgu"])                         # baş
    t.poligon([0.30, 0.50, 0.88, 0.47, 0.90, 0.60, 0.28, 0.60], r["vurgu"], a=170)  # yorgan
    t.egri(lambda u: (0.30 + 0.58 * u, 0.48 - 0.03 * math.sin(u * math.pi)), 0, 1, r["vurgu"], 3)
    t.cizgi([0.20, 0.44, 0.24, 0.45], r["zemin"], 3)                          # kapalı göz
    for k, (x, y, b) in enumerate([(0.38, 0.30, 26), (0.46, 0.20, 34), (0.56, 0.08, 44)]):
        t.yazi(x, y, "Z", r["cizgi"], b, kalin=True, orta=False)
    for k in range(3):                                                        # ses dalgaları
        rr = 0.07 + k * 0.05
        t.d.arc([(0.33 - rr) * t.w * S, (0.45 - rr * 1.2) * t.h * S, (0.33 + rr) * t.w * S, (0.45 + rr * 1.2) * t.h * S],
                start=-50, end=20, fill=_rgba(r["vurgu"], 220 - k * 60), width=4 * S)
    t.yapistir(img, kutu)


def burun_profil(img, kutu, r):
    """Yan yüz profili; burun sırtı vurgulu."""
    t = _hazir(kutu)
    pr = [0.62, 0.02, 0.58, 0.12, 0.56, 0.22, 0.555, 0.30, 0.50, 0.46, 0.44, 0.58, 0.43, 0.62, 0.47, 0.64,
          0.50, 0.645, 0.505, 0.68, 0.495, 0.71, 0.505, 0.735, 0.50, 0.76, 0.505, 0.80, 0.52, 0.86, 0.55, 0.92, 0.60, 0.98]
    t.cizgi(_spline(pr), r["cizgi"], 5)
    t.cizgi(_spline([0.555, 0.30, 0.50, 0.46, 0.44, 0.58, 0.43, 0.62, 0.47, 0.64, 0.50, 0.645]), r["vurgu"], 7)
    t.elips(0.59, 0.27, 0.65, 0.30, dolgu=r["cizgi"], a=200)                  # göz
    t.cizgi([0.40, 0.30, 0.40, 0.64], r["vurgu"], 2, a=150)                   # ölçü çizgisi
    for yy in (0.30, 0.64):
        t.cizgi([0.38, yy, 0.42, yy], r["vurgu"], 2, a=150)
    t.egri(lambda u: (0.62 + 0.30 * u, 0.02 + 0.12 * math.sin(u * math.pi / 2)), 0, 1, r["cizgi"], 4, a=120)
    t.egri(lambda u: (0.60 + 0.30 * u, 0.98 - 0.02 * u), 0, 1, r["cizgi"], 4, a=120)
    t.yapistir(img, kutu)


def septum(img, kutu, r):
    """Önden burun deliği görünümü; düz ve eğri septum karşılaştırması."""
    t = _hazir(kutu)
    for i, (baslik, egri) in enumerate([("Düz septum", 0), ("Eğri septum", 1)]):
        ox = 0.05 + i * 0.5
        t.elips(ox + 0.04, 0.25, ox + 0.40, 0.72, cizgi=r["cizgi"], kalinlik=4)
        t.elips(ox + 0.08, 0.36, ox + 0.21 - (0.04 if egri else 0), 0.62, dolgu=r["cizgi"], a=50)
        t.elips(ox + 0.23 - (0.04 if egri else 0), 0.36, ox + 0.36, 0.62, dolgu=r["cizgi"], a=50)
        if egri:
            t.egri(lambda u, ox=ox: (ox + 0.22 - 0.07 * math.sin(u * math.pi), 0.28 + 0.42 * u), 0, 1, r["vurgu"], 7)
        else:
            t.cizgi([ox + 0.22, 0.28, ox + 0.22, 0.70], r["cizgi"], 7)
        t.yazi(ox + 0.22, 0.80, baslik, r["vurgu"] if egri else r["cizgi"], 20, kalin=True)
    t.yapistir(img, kutu)


def kalp(img, kutu, r):
    """Kalp ve nabız çizgisi (kalp-damar sağlığı)."""
    t = _hazir(kutu)
    t.egri(lambda u: (0.5 + 0.16 * math.sin(u) ** 3, 0.32 - 0.012 * (13 * math.cos(u) - 5 * math.cos(2 * u)
           - 2 * math.cos(3 * u) - math.cos(4 * u))), 0, 2 * math.pi, r["vurgu"], 6, 400)
    nabiz = [0.05, 0.78, 0.35, 0.78, 0.40, 0.70, 0.45, 0.88, 0.50, 0.60, 0.55, 0.86, 0.60, 0.78, 0.95, 0.78]
    t.cizgi(nabiz, r["cizgi"], 5)
    t.yapistir(img, kutu)


def cpap(img, kutu, r):
    """Burun-ağız maskesi takılı yüz ve hortum (pozitif basınç cihazı)."""
    t = _hazir(kutu)
    t.elips(0.18, 0.10, 0.52, 0.80, cizgi=r["cizgi"], kalinlik=4)            # baş
    t.cizgi([0.26, 0.38, 0.31, 0.38], r["cizgi"], 4); t.cizgi([0.39, 0.38, 0.44, 0.38], r["cizgi"], 4)
    t.kutu(0.25, 0.46, 0.45, 0.68, dolgu=r["vurgu"], a=120, r=0.05)           # maske
    t.cizgi([0.20, 0.50, 0.25, 0.54], r["cizgi"], 3); t.cizgi([0.50, 0.50, 0.45, 0.54], r["cizgi"], 3)
    t.egri(lambda u: (0.45 + 0.35 * u, 0.60 + 0.20 * math.sin(u * math.pi)), 0, 1, r["vurgu"], 8)   # hortum
    t.kutu(0.76, 0.66, 0.96, 0.90, cizgi=r["cizgi"], kalinlik=4, r=0.02)    # cihaz
    t.cizgi([0.80, 0.74, 0.92, 0.74], r["vurgu"], 3)
    t.yapistir(img, kutu)


def uyku_testi(img, kutu, r):
    """Uyku testi: yatak, sensörler ve monitör kayıtları."""
    t = _hazir(kutu)
    t.kutu(0.05, 0.62, 0.55, 0.72, dolgu=r["cizgi"], a=60)
    t.elips(0.08, 0.48, 0.20, 0.63, dolgu=r["dolgu"])
    t.poligon([0.18, 0.56, 0.54, 0.54, 0.55, 0.64, 0.17, 0.64], r["vurgu"], a=150)
    t.cizgi([0.14, 0.50, 0.30, 0.30, 0.62, 0.30], r["cizgi"], 2, a=150)      # sensör kablosu
    t.kutu(0.60, 0.12, 0.96, 0.62, cizgi=r["cizgi"], kalinlik=4)             # monitör
    for k, a in enumerate((0.06, 0.03, 0.05)):
        y = 0.22 + k * 0.13
        t.egri(lambda u, y=y, a=a, k=k: (0.63 + 0.30 * u, y + a * math.sin(u * (14 + 6 * k))), 0, 1,
               r["vurgu"] if k == 1 else r["cizgi"], 3)
    t.yapistir(img, kutu)


def burun_tikanik(img, kutu, r):
    """Burun içi (konka) kesiti: büyümüş konka ve daralan hava geçişi."""
    t = _hazir(kutu)
    t.kutu(0.10, 0.12, 0.90, 0.84, cizgi=r["cizgi"], kalinlik=4, r=0.06)
    for k, (y0, y1, buyuk) in enumerate([(0.20, 0.32, False), (0.40, 0.56, True), (0.64, 0.76, False)]):
        t.elips(0.40 if not buyuk else 0.26, y0, 0.90, y1, dolgu=r["vurgu"] if buyuk else r["cizgi"], a=170 if buyuk else 90)
    for y in (0.36, 0.60):
        t.cizgi([0.14, y, 0.60, y], r["cizgi"], 3, a=200)
        t.poligon([0.14, y - 0.025, 0.14, y + 0.025, 0.10, y], r["cizgi"], a=200)
    t.yapistir(img, kutu)


def kulak(img, kutu, r):
    """Kulak kesiti (şematik): kulak kepçesi, dış kulak yolu, kulak zarı, orta ve iç kulak."""
    t = _hazir(kutu)
    t.cizgi(_spline([0.22, 0.18, 0.12, 0.30, 0.10, 0.50, 0.14, 0.68, 0.22, 0.80, 0.28, 0.72, 0.24, 0.60,
                     0.26, 0.50, 0.30, 0.40, 0.30, 0.28, 0.22, 0.18]), r["cizgi"], 5)          # kepçe
    t.cizgi([0.28, 0.46, 0.52, 0.44], r["cizgi"], 4); t.cizgi([0.28, 0.56, 0.52, 0.56], r["cizgi"], 4)  # kanal
    t.egri(lambda u: (0.53 + 0.02 * math.sin(u * math.pi), 0.40 + 0.20 * u), 0, 1, r["vurgu"], 7)       # zar
    t.elips(0.56, 0.36, 0.70, 0.64, cizgi=r["cizgi"], kalinlik=3, a=200)                                 # orta kulak
    t.cizgi([0.55, 0.50, 0.60, 0.47, 0.64, 0.50, 0.67, 0.47], r["cizgi"], 4)                            # kemikçikler
    t.egri(lambda u: (0.80 + 0.07 * math.cos(u), 0.48 + 0.07 * math.sin(u)), 0, 2 * math.pi * 0.85, r["cizgi"], 4)  # salyangoz
    t.egri(lambda u: (0.80 + 0.035 * math.cos(u), 0.48 + 0.035 * math.sin(u)), 0, 2 * math.pi * 0.8, r["cizgi"], 3)
    t.cizgi([0.87, 0.48, 0.96, 0.40], r["cizgi"], 3, a=170)
    t.yazi(0.53, 0.70, "kulak zarı", r["vurgu"], 18, kalin=True)
    t.yazi(0.40, 0.60, "dış kulak yolu", r["cizgi"], 16)
    t.yazi(0.82, 0.62, "iç kulak", r["cizgi"], 16)
    t.yapistir(img, kutu)


def bademcik(img, kutu, r):
    """Açık ağız görünümü: normal ve büyümüş bademcik karşılaştırması."""
    t = _hazir(kutu)
    for i, (baslik, buyuk) in enumerate([("Normal bademcik", False), ("Büyümüş bademcik", True)]):
        ox = 0.04 + i * 0.50
        t.elips(ox + 0.02, 0.14, ox + 0.42, 0.74, cizgi=r["cizgi"], kalinlik=4)                 # ağız
        t.egri(lambda u, ox=ox: (ox + 0.07 + 0.30 * u, 0.30 - 0.10 * math.sin(u * math.pi)), 0, 1, r["cizgi"], 3, a=170)  # damak
        t.cizgi([ox + 0.22, 0.23, ox + 0.22, 0.31], r["cizgi"], 5)
        t.elips(ox + 0.20, 0.29, ox + 0.24, 0.39, dolgu=r["cizgi"])                                      # küçük dil
        g = 0.07 if buyuk else 0.04
        t.elips(ox + 0.13 - g, 0.42 - g, ox + 0.13 + g * 0.8, 0.52 + g, dolgu=r["vurgu"] if buyuk else r["dolgu"], a=220)
        t.elips(ox + 0.31 - g * 0.8, 0.42 - g, ox + 0.31 + g, 0.52 + g, dolgu=r["vurgu"] if buyuk else r["dolgu"], a=220)
        t.egri(lambda u, ox=ox: (ox + 0.08 + 0.28 * u, 0.66 - 0.05 * math.sin(u * math.pi)), 0, 1, r["cizgi"], 4, a=150)  # dil
        t.yazi(ox + 0.22, 0.82, baslik, r["vurgu"] if buyuk else r["cizgi"], 16, kalin=True)
    t.yapistir(img, kutu)


def cilt_kalinligi(img, kutu, r):
    """İnce ve kalın burun cildi kesiti: kıkırdak kemerinin dışarıdan görünürlüğü."""
    t = _hazir(kutu)
    for i, (baslik, kalin) in enumerate([("İnce cilt", 0.05), ("Kalın cilt", 0.17)]):
        ox = 0.03 + i * 0.50
        kemer = lambda u, ox=ox: (ox + 0.04 + 0.36 * u, 0.62 - 0.22 * math.exp(-((u - 0.5) / 0.16) ** 2))
        # cilt üst yüzeyi: kalın ciltte kıkırdak hattı yumuşar
        def yuzey(u, ox=ox, kalin=kalin):
            yay = 0.16 if kalin < 0.1 else 0.30
            return ox + 0.04 + 0.36 * u, 0.62 - kalin - 0.22 * math.exp(-((u - 0.5) / yay) ** 2) * (1 if kalin < 0.1 else 0.75)
        ust = []; alt = []
        for k in range(61):
            u = k / 60; ust += list(yuzey(u)); alt += list(kemer(u))
        poli = ust + [v for pt in reversed(list(zip(alt[::2], alt[1::2]))) for v in pt]
        t.poligon(poli, r["dolgu"], a=150)                          # cilt + yumuşak doku
        t.egri(yuzey, 0, 1, r["cizgi"], 4)
        t.egri(kemer, 0, 1, r["vurgu"], 8)                          # kıkırdak
        t.yazi(ox + 0.22, 0.74, baslik, r["vurgu"] if kalin > 0.1 else r["cizgi"], 18, kalin=True)
    t.yazi(0.5, 0.90, "kalın renkli çizgi: kıkırdak", r["cizgi"], 14)
    t.yapistir(img, kutu)


def odem_sure(img, kutu, r):
    """Burun ucu ödeminin çözülme süresi: ince ve kalın ciltte yaklaşık karşılaştırma (şematik)."""
    t = _hazir(kutu)
    t.cizgi([0.08, 0.78, 0.94, 0.78], r["cizgi"], 3)
    for x, et in [(0.10, "ameliyat"), (0.40, "6. ay"), (0.80, "1 yıl+")]:
        t.cizgi([x, 0.76, x, 0.80], r["cizgi"], 3); t.yazi(x, 0.83, et, r["cizgi"], 14)
    for j, (et, son, renk) in enumerate([("İnce cilt", 0.42, r["cizgi"]), ("Kalın cilt", 0.86, r["vurgu"])]):
        y = 0.22 + j * 0.28
        adim = 40
        for k in range(adim):
            x0 = 0.10 + (son - 0.10) * k / adim; x1 = 0.10 + (son - 0.10) * (k + 1) / adim
            t.kutu(x0, y, x1 + 0.003, y + 0.14, dolgu=renk, a=int(230 * (1 - k / adim) + 25), r=0.0)
        t.yazi(0.10, y - 0.10, et, renk, 16, kalin=True, orta=False)
    t.yazi(0.5, 0.92, "şematik, kişiden kişiye değişir", r["cizgi"], 12)
    t.yapistir(img, kutu)


def dil_koku(img, kutu, r):
    """Yan kesit (şematik): dil kökünün hava yolunu arkadan daraltması."""
    t = _hazir(kutu)
    # baş-boyun dış hattı
    t.cizgi(_spline([0.30, 0.05, 0.18, 0.12, 0.12, 0.28, 0.14, 0.40, 0.10, 0.48, 0.16, 0.52, 0.14, 0.60,
                     0.20, 0.66, 0.22, 0.78, 0.30, 0.95]), r["cizgi"], 4, a=150)
    t.cizgi(_spline([0.70, 0.05, 0.78, 0.30, 0.76, 0.60, 0.72, 0.95]), r["cizgi"], 4, a=150)
    # damak
    t.egri(lambda u: (0.20 + 0.36 * u, 0.40 - 0.04 * math.sin(u * math.pi)), 0, 1, r["cizgi"], 5)
    # dil ve dil kökü (vurgulu kütle)
    t.cizgi(_spline([0.20, 0.50, 0.32, 0.44, 0.46, 0.45, 0.56, 0.52, 0.60, 0.62, 0.57, 0.72, 0.48, 0.74]), r["cizgi"], 5)
    t.elips(0.50, 0.50, 0.62, 0.72, dolgu=r["vurgu"], a=200)
    # yutak arka duvarı ve daralan hava yolu
    t.cizgi(_spline([0.66, 0.36, 0.66, 0.50, 0.65, 0.62, 0.66, 0.78, 0.66, 0.95]), r["cizgi"], 5)
    for y in (0.42, 0.56, 0.70):
        t.cizgi([0.645, y, 0.645, y + 0.06], r["cizgi"], 3, a=170)
    t.yazi(0.30, 0.80, "dil kökü", r["vurgu"], 18, kalin=True)
    t.cizgi([0.37, 0.80, 0.52, 0.66], r["vurgu"], 2, a=200)
    t.yazi(0.86, 0.50, "daralan", r["cizgi"], 14)
    t.yazi(0.86, 0.56, "hava yolu", r["cizgi"], 14)
    t.yapistir(img, kutu)


def tiroid(img, kutu, r):
    """Önden boyun (şematik): soluk borusu önünde kelebek biçimli tiroid bezi."""
    t = _hazir(kutu)
    # boyun dış hatları ve çene
    t.egri(lambda u: (0.22 + 0.56 * u, 0.10 + 0.10 * math.sin(u * math.pi)), 0, 1, r["cizgi"], 4, a=150)
    t.cizgi(_spline([0.30, 0.22, 0.32, 0.50, 0.30, 0.95]), r["cizgi"], 4, a=150)
    t.cizgi(_spline([0.70, 0.22, 0.68, 0.50, 0.70, 0.95]), r["cizgi"], 4, a=150)
    # gırtlak ve soluk borusu halkaları
    t.kutu(0.45, 0.28, 0.55, 0.42, cizgi=r["cizgi"], kalinlik=4, r=0.03, a=200)
    for y in [0.46 + 0.06 * i for i in range(8)]:
        t.kutu(0.455, y, 0.545, y + 0.035, cizgi=r["cizgi"], kalinlik=3, r=0.015, a=160)
    # tiroid: iki lob + istmus (vurgulu)
    t.elips(0.33, 0.48, 0.47, 0.74, dolgu=r["vurgu"], a=210)
    t.elips(0.53, 0.48, 0.67, 0.74, dolgu=r["vurgu"], a=210)
    t.kutu(0.44, 0.58, 0.56, 0.64, dolgu=r["vurgu"], a=210, r=0.02)
    # nodül örneği
    t.elips(0.585, 0.56, 0.625, 0.60, cizgi=r["cizgi"], kalinlik=3)
    t.yazi(0.20, 0.80, "tiroid bezi", r["vurgu"], 18, kalin=True)
    t.cizgi([0.26, 0.78, 0.36, 0.66], r["vurgu"], 2, a=200)
    t.yazi(0.84, 0.50, "nodül", r["cizgi"], 15)
    t.cizgi([0.80, 0.52, 0.63, 0.58], r["cizgi"], 2, a=180)
    t.yazi(0.50, 0.97, "soluk borusu", r["cizgi"], 14)
    t.yapistir(img, kutu)


KITAPLIK = {
    "nefes_grafik": nefes_grafik, "hava_yolu": hava_yolu, "uyuyan": uyuyan, "burun_profil": burun_profil,
    "septum": septum, "kalp": kalp, "kulak": kulak, "bademcik": bademcik,
    "cilt_kalinligi": cilt_kalinligi, "odem_sure": odem_sure, "dil_koku": dil_koku, "cpap": cpap, "uyku_testi": uyku_testi, "burun_tikanik": burun_tikanik, "tiroid": tiroid,
}
ACIKLAMA = {
    "tiroid": "önden boyun: soluk borusu önünde kelebek biçimli tiroid bezi ve nodül",
    "uyuyan": "yatakta uyuyan/horlayan kişi", "nefes_grafik": "uykuda nefesin durduğunu gösteren grafik",
    "hava_yolu": "açık ve daralmış hava yolu karşılaştırması", "burun_profil": "yan yüz ve burun profili",
    "septum": "düz ve eğri septum karşılaştırması", "kalp": "kalp ve nabız (kalp-damar sağlığı)",
    "cpap": "maske ve pozitif basınç cihazı", "uyku_testi": "uyku testi, sensörler ve kayıt",
    "burun_tikanik": "burun içi kesit, büyümüş konka",
    "kulak": "kulak kesiti: dış kulak yolu, kulak zarı, orta ve iç kulak",
    "bademcik": "açık ağızda normal ve büyümüş bademcik karşılaştırması",
    "cilt_kalinligi": "ince ve kalın burun cildinin kıkırdağı örtmesi (kesit)",
    "odem_sure": "burun ucu ödeminin ince ve kalın ciltte çözülme süresi (şematik)",
    "dil_koku": "yan kesitte dil kökünün hava yolunu arkadan daraltması",
}


# Hekimin kendi önceki gönderilerinden alınmış görseller (gorseller/ klasöründe)
import os
_KOK = os.path.dirname(os.path.abspath(__file__))
FOTO = {
    "robot_kollari": "gorseller/robotik/robot_kollari.jpg",
    "horlayan_hasta": "gorseller/robotik/horlayan_hasta.jpg",
    "uyuyan_hasta": "gorseller/robotik/uyuyan_hasta.jpg",
}
FOTO_ACIKLAMA = {
    "robot_kollari": "uyuyan hasta ve robotik cerrahi kolları (hekimin kendi çizimi)",
    "horlayan_hasta": "yatakta horlayan hasta (hekimin kendi çizimi)",
    "uyuyan_hasta": "yatakta ağzı açık uyuyan hasta (hekimin kendi çizimi)",
}


def _foto(ad, img, kutu):
    yol = os.path.join(_KOK, FOTO[ad])
    if not os.path.exists(yol):
        return False
    x0, y0, x1, y1 = [int(v) for v in kutu]; w, h = x1 - x0, y1 - y0
    f = Image.open(yol).convert("RGB")
    oran = min(w / f.width, h / f.height)
    f = f.resize((max(1, int(f.width * oran)), max(1, int(f.height * oran))), Image.LANCZOS)
    maske = Image.new("L", f.size, 0)
    ImageDraw.Draw(maske).rounded_rectangle([0, 0, f.width - 1, f.height - 1], radius=28, fill=255)
    if img.mode == "RGBA":
        katman = f.convert("RGBA"); katman.putalpha(maske)
        img.alpha_composite(katman, (x0 + (w - f.width) // 2, y0 + (h - f.height) // 2))
    else:
        img.paste(f, (x0 + (w - f.width) // 2, y0 + (h - f.height) // 2), maske)
    return True


def mevcut_aciklamalar():
    a = dict(ACIKLAMA)
    a.update({k: v for k, v in FOTO_ACIKLAMA.items() if os.path.exists(os.path.join(_KOK, FOTO[k]))})
    return a


def gecerli(ad):
    return ad in KITAPLIK or (ad in FOTO and os.path.exists(os.path.join(_KOK, FOTO[ad])))


def ciz(ad, img, kutu, renk):
    if ad in FOTO:
        return _foto(ad, img, kutu)
    fonk = KITAPLIK.get(ad)
    if fonk:
        fonk(img, kutu, renk)
        return True
    return False
