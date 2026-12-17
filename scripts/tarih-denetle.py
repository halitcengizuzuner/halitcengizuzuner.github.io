#!/usr/bin/env python3
"""Yapılandırılmış tarih = görünür künye denetimi (salt-okuma, deploy kapısı).

Kural (Google yayım-tarihi rehberi: yapılandırılmış tarih görünür tarihle eşleşmeli):
  - JSON-LD datePublished ve meta article:published_time = sayfanın kendi künyesindeki
    ilk-yayım etiketi (TR İlk yayım · EN First published · ES Primera publicación ·
    FR Première publication · ZH 首次发表/首次發表 · JA 初版).
    EN/ES/FR/DE/ZH künyesi eser düzeyidir (TR ilk yayımı); JA künyesi sayfa düzeyidir.
  - JSON-LD dateModified = künyedeki en geç tarih (JA'da "トルコ語原文" sonrası aslın
    tarihleri sayılmaz).
  - Alt bilgi satırı (footer-inner'ın ilk <p>'si) ilk yayım / son revizyon etiketi taşıyorsa
    görünür künyenin İKİNCİ yeridir (Araştırma Anayasası: sürüm künyesi yok, tarih alt satırda;
    JA'da alt satırdaki 初版 eserin tarihidir, sayfa künyesindeki 初版 yanında geçerli sayılır).
  - Başlık ekseni: hero-eyebrow sürüm numarası taşıyorsa alt satırdaki sürümle aynı olmalı;
    ay-yıl taşıyorsa dateModified'ın ayıyla aynı olmalı.
  - Başlık tarihi (O581): yazar/tür satırı (p.meta, p|div.date, p.kunye) tarih taşıyorsa
    datePublished o tarihle (gün ya da ay düzeyinde) başlamalı; yıl taşıyıp okunamayan başlık
    hatadır (okunamayan biçim sessizce atlanmasın). Hiçbir görünür tarihle kıyaslanamayan
    datePublished ayrıca listelenir (bilgi, kapıyı düşürmez: ES/FR/DE/ZH/JA donuk diller).
Görünür künyesi (sürüm künyesi ya da etiketli alt satır) olmayan sayfa kıyaslanmaz (sayılır, raporlanır).
Çıkış: 0 = temiz, 1 = uyuşmazlık var.
"""
import html
import json
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
DILLER = ["turkce", "english", "espanol", "francais", "deutsch", "zhongwen", "nihongo"]
AYLAR = {
    "turkce": "ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık",
    "english": "january february march april may june july august september october november december",
    "espanol": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
    "francais": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
    "deutsch": "januar februar märz april mai juni juli august september oktober november dezember",
}
ETIKET = {
    "turkce": r"İlk yayım\s*:",
    "english": r"First published\s*:",
    "espanol": r"Primera publicación\s*:",
    "francais": r"Première publication\s*:",
    "deutsch": r"Erst(?:veröffentlichung|veröffentlicht|publikation)\s*:?",
    "zhongwen": r"首次(?:[发發]表|[发發]布)\s*[：:]",
    "nihongo": r"初版\s*[：:]",
}
REVIZYON = r"(Son revizyon|Last revised|Última revisión|Dernière révision|Zuletzt überarbeitet|Letzte Überarbeitung|最[后後]修[订訂]|最終改訂)"


def kucult(dil, s):
    # O581: Python lower() Türkçe büyük harfi yanlış küçültür ("ARALIK" → "aralik", "EKİM" → "eki̇m"
    # birleşik noktayla); büyük harfli başlık tarihi (p.meta "DÜŞÜNCE · 31 AĞUSTOS 2026") ay
    # listesinde bulunamaz. Türkçe sayfada I/İ önce Türkçe karşılığına çevrilir.
    # İ her dilde önce i'ye çevrilir: lower() yalnız onu iki karaktere açar, tarihler() konumları
    # küçültülmüş metinde bulup özgün metinden kestiği için uzunluk korunmalı.
    if dil == "turkce":
        s = s.replace("I", "ı")
    return s.replace("İ", "i").lower()


GUN_AY_YIL = r"(\d{1,2})(?:er|st|nd|rd|th)?\.?\s+(?:de\s+)?([A-Za-zÀ-ÿçğıöşüÇĞİÖŞÜäÄ]+)\s+(?:de\s+)?(\d{4})"


def kucultmeler(dil, s):
    # (küçültülmüş metin, ay listesi) çiftleri: önce sayfanın dili, sonra İngilizce yedek.
    # İngilizce yedek düz lower() ile denenir: Türkçe küçültme "APRIL"ı "aprıl" yapar (O581 kırıcı D).
    return [(kucult(dil, s), AYLAR.get(dil, "").split()), (s.lower(), AYLAR["english"].split())]


def tarih_cevir(dil, s):
    s = s.strip()
    m = re.match(r"(\d{4})年(\d{1,2})月(\d{1,2})日", s)
    if m:
        return f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}"
    for metin, aylar in kucultmeler(dil, s):
        m = re.match(GUN_AY_YIL, metin)
        if m and m[2] in aylar:
            return f"{m[3]}-{aylar.index(m[2]) + 1:02d}-{int(m[1]):02d}"
    return None


def tarihler(dil, k):
    out = [tarih_cevir(dil, m[0]) for m in re.finditer(r"\d{4}年\d{1,2}月\d{1,2}日", k)]
    # O581 kırıcı E: bulucu da küçültülmüş metinde çalışır ("31 DE AGOSTO DE 2026", "1ER AOÛT").
    # Küçültme uzunluğu korur (I→ı, İ→i tek karakter; Python'un İ→i̇ açılımı önce engellenir).
    kk = kucult(dil, k)
    out += [tarih_cevir(dil, k[m.start():m.end()]) for m in re.finditer(
        r"\d{1,2}(?:er|st|nd|rd|th)?\.?\s+(?:de\s+)?[A-Za-zÀ-ÿçğıöşüÇĞİÖŞÜäÄ]+\s+(?:de\s+)?\d{4}", kk)]
    return [d for d in out if d]


def ay_yil(dil, s):
    m = re.search(r"(\d{4})年(\d{1,2})月(?!\s*\d)", s)
    if m:
        return f"{m[1]}-{int(m[2]):02d}"
    # O581 kırıcı C: metinde İLK geçen ay-yıl alınır (ay listesinin sırası değil).
    adaylar = []
    for metin, aylar in kucultmeler(dil, s):
        for i, ay in enumerate(aylar):
            for m in re.finditer(r"(?<![\wÀ-ÿ])" + ay + r"\s+(?:de\s+)?(\d{4})", metin):
                adaylar.append((m.start(), f"{m[1]}-{i + 1:02d}"))
    return min(adaylar)[1] if adaylar else None


def main():
    sayfa = kunyesiz = ilk_kiyas = mod_kiyas = alt_satir = baslik_kiyas = muhur = meta_kiyas = 0
    hatalar = []
    kunyesiz_yol = []
    dp_kiyassiz = []
    dosyalar = [f for dil in DILLER for f in sorted((SITE / dil / "raporlar").glob("*.html"))]
    # O569: raporlar/ dışındaki makale sayfaları (Dinleme Üstüne dil köklerinde); kaynak yayın
    # haritası, çünkü Atom akışı updated'ı bu sayfaların dateModified'ından alır.
    harita = Path.home() / "portal-worker" / "yayin_varlik_haritasi.jsonl"
    if harita.exists():
        for satir in harita.read_text(encoding="utf-8").splitlines():
            d = json.loads(satir)
            for v in ([] if d.get("_tur") else d["diller"].values()):
                f = SITE / v["url"].split("halitcengizuzuner.com/", 1)[1]
                if "/raporlar/" not in v["url"]:
                    assert f.is_file(), f
                    dosyalar.append(f)
    else:
        print("⚠ yayın haritası yok: raporlar/ dışındaki makale sayfaları denetlenmedi")
    for f in dosyalar:
            if "-dinle" in f.name or f.name == "index.html":  # dinleme-ustune makaledir
                continue
            sayfa += 1
            t = f.read_text(encoding="utf-8")
            dp = re.findall(r'"datePublished"\s*:\s*"([^"]+)"', t)
            dm = re.findall(r'"dateModified"\s*:\s*"([^"]+)"', t)
            apt = re.findall(r'property="article:published_time"\s+content="([^"]+)"', t)
            yol = str(f.relative_to(SITE))
            dil = f.relative_to(SITE).parts[0]
            for x in apt:
                if dp and x != dp[0]:
                    hatalar.append(f"{yol}: article:published_time {x} ≠ datePublished {dp[0]}")
            m = re.search(r'<p class="surum-kunye"[^>]*>(.*?)</p>', t, re.S)
            if not m:
                # O570: Dinleme Üstüne künyeyi <footer class="muhur"> ilk satırında taşır (surum-kunye yok).
                # Yalnız ilk-yayım etiketini taşıyan ilk satır künyedir; DOI, Rilke kaynağı ve hazırlayan
                # satırlarındaki tarihler (1904, hazırlama günü) künye tarihi sayılmaz.
                mm = re.search(r'<footer class="muhur">\s*(.*?)<br', t, re.S)
                if mm and re.search(ETIKET[dil], html.unescape(re.sub(r"<[^>]+>", "", mm[1]))):
                    m = mm
                    muhur += 1
            ma = re.search(r'<div class="footer-inner">\s*<p>(.*?)</p>', t, re.S)
            alt = html.unescape(re.sub(r"<[^>]+>", " ", ma[1])) if ma else ""
            if not (re.search(ETIKET[dil], alt) or re.search(REVIZYON, alt)):
                alt = ""
            if not m and not alt:
                # O570: künyesiz makale kapıyı düşürür (KÜNYE MUTLAK KURAL); yalnız sayılınca 5 sayfa
                # aylarca kıyas dışında kaldı, biri (Sobre la escucha) gerçek uyuşmazlık taşıyordu.
                kunyesiz += 1
                kunyesiz_yol.append(yol)
                hatalar.append(f"{yol}: görünür künye okunamadı (sürüm künyesi, etiketli alt satır ya da mühür satırı yok)")
                continue
            if alt:
                alt_satir += 1
            k = html.unescape(re.sub(r"<[^>]+>", "", m[1])) if m else ""
            asil = []
            if dil == "nihongo":
                # JA künyesi iki tarih taşır: 初版 (JA sayfası) + 初出 (TR aslı). Başlık çoğunlukla eserin
                # tarihini gösterir; datePublished ikisinden biri olur ve başlıkla (p.meta) tutarlı olmalı.
                asil = [tarih_cevir(dil, x) for x in re.findall(r"初出\s*(\d{4}年\d{1,2}月\d{1,2}日)", k)]
                k = k.split("トルコ語原文")[0]
            mi = re.search(ETIKET[dil] + r"\s*(.{4,40})", k)
            ilk = tarih_cevir(dil, mi[1]) if mi else None
            mia = re.search(ETIKET[dil] + r"\s*(.{4,40})", alt) if alt else None
            ilk_alt = tarih_cevir(dil, mia[1]) if mia else None
            if ilk_alt:
                if dil == "nihongo" and ilk:
                    asil.append(ilk_alt)  # alt satırdaki 初版 = eserin ilk yayımı
                elif ilk and ilk != ilk_alt:
                    hatalar.append(f"{yol}: künye ilk yayım {ilk} ≠ alt satır ilk yayım {ilk_alt}")
                else:
                    ilk = ilk or ilk_alt
            if ilk and dp:
                ilk_kiyas += 1
                gecerli = {ilk, *asil}
                if dp[0][:10] not in gecerli:
                    hatalar.append(f"{yol}: datePublished {dp[0]} ∉ künye ilk yayım {sorted(gecerli)}")
            dp_kiyaslandi = bool(ilk and dp)
            # O581: başlık tarihi yazar/tür satırında üç biçimde durur: p.meta (Katedral, Sturgeon…),
            # p|div.date (Çay Masası, Anlamak, Görünmez Boşluk, Yüzsüz İletişim), p.kunye (Dinleme Üstüne).
            mb = re.search(r'<(p|div) class="(?:meta|date|kunye)"[^>]*>(.*?)</\1>', t, re.S)
            if mb and dp:
                mt = html.unescape(re.sub(r"<[^>]+>", "", mb[2]))  # künye yoluyla aynı: etiket boşluksuz silinir
                b = re.search(r"(\d{4})年(\d{1,2})月(?:(\d{1,2})日)?", mt)
                if b:
                    beklenen = f"{b[1]}-{int(b[2]):02d}" + (f"-{int(b[3]):02d}" if b[3] else "")
                else:
                    # O581: Latin yazılı başlık tarihi de kıyaslanır (önce yalnız ZH/JA biçimi okunuyordu;
                    # Katedral'in beş Latin sayfasında künye ilk yayım etiketi taşımıyor, ilk yayım başlıkta
                    # ve sayfa sonu notunda; datePublished hiç kıyaslanmıyordu). Tam gün varsa gün, yoksa ay-yıl.
                    tam = tarihler(dil, mt)
                    beklenen = tam[0] if tam else ay_yil(dil, mt)
                if beklenen:
                    meta_kiyas += 1
                    dp_kiyaslandi = True
                    if not dp[0].startswith(beklenen):
                        hatalar.append(f"{yol}: datePublished {dp[0]} başlık tarihiyle ({beklenen}) uyuşmuyor")
                elif re.search(r"(?<!\d)(?:19|20)\d\d(?!\d)", mt):
                    # O581 kırıcı A: yıl taşıyan ama okunamayan başlık sessizce atlanmasın.
                    hatalar.append(f"{yol}: başlık tarihi okunamadı ({mt.strip()[:60]!r}); biçimi kapıya öğret")
            if dp and not dp_kiyaslandi:
                dp_kiyassiz.append(yol)
            ds = tarihler(dil, k) + (tarihler(dil, alt) if alt else [])
            me = re.search(r'<p class="hero-eyebrow">(.*?)</p>', t, re.S)
            if me and alt:
                e = html.unescape(me[1])
                ve = re.search(r"v(\d+\.\d+)", e)
                va = re.search(r"v(\d+\.\d+)", alt)
                ay = ay_yil(dil, e)
                if ve or ay:
                    baslik_kiyas += 1
                if ve and va and ve[1] != va[1]:
                    hatalar.append(f"{yol}: başlık sürümü v{ve[1]} ≠ alt satır sürümü v{va[1]}")
                if ay and dm and not dm[0].startswith(ay):
                    hatalar.append(f"{yol}: başlık ayı {ay} ≠ dateModified {dm[0]}")
            if ds and dm:
                mod_kiyas += 1
                if dm[0][:10] != max(ds):
                    hatalar.append(f"{yol}: dateModified {dm[0]} ≠ künyedeki en geç tarih {max(ds)}")
            if dp and dm and dm[0][:10] < dp[0][:10]:
                hatalar.append(f"{yol}: dateModified {dm[0]} < datePublished {dp[0]}")
    print(f"sayfa {sayfa} · görünür künyesiz {kunyesiz} · alt satırdan okunan {alt_satir} · "
          f"mühür satırından okunan {muhur} · "
          f"datePublished kıyası {ilk_kiyas} · dateModified kıyası {mod_kiyas} · başlık kıyası {baslik_kiyas} · "
          f"başlık tarihi kıyası {meta_kiyas}")
    if kunyesiz_yol:
        print("künyesiz (kıyaslanmadı): " + ", ".join(kunyesiz_yol))
    if dp_kiyassiz:
        # Bilgi (kapıyı düşürmez): görünür ilk yayım tarihi yok, datePublished doğrulanamıyor.
        print(f"datePublished hiçbir görünür tarihle kıyaslanamadı ({len(dp_kiyassiz)}): " + ", ".join(dp_kiyassiz))
    if hatalar:
        print("\n".join(hatalar))
        print(f"✗ {len(hatalar)} uyuşmazlık")
        return 1
    print("✓ Yapılandırılmış tarihler görünür künyeyle TUTARLI.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
