<p align="center">
<a href="README.md">English</a> ·
<a href="README.de.md">Deutsch</a> ·
<a href="README.fr.md">Français</a> ·
<a href="README.it.md">Italiano</a> ·
<a href="README.el.md">Ελληνικά</a> ·
<b>Türkçe</b> ·
<a href="README.ro.md">Română</a> ·
<a href="README.es.md">Español</a>
</p>

# PotteryDrawer

**Arkeolojik seramik çizimleri ve yayın levhaları için vektör çizim programı.**

Parçaların kurşun kalemle yapılmış taslak çizimlerini içe aktarın, üzerlerinden temiz vektör çizgileriyle çizin, kabı profilden ve ağız çapından tamamlayın, her şeyi ölçekli olarak DIN A4 levhalara yerleştirin ve SVG, PNG veya JPG olarak dışa aktarın – kazı raporu, tez veya dergi için hazır.

PotteryDrawer, aynı işlevlere ve aynı proje biçimine sahip iki sürüm hâlinde sunulur:

- **Masaüstü sürümü (Python):** kendi penceresi olan bağımsız bir program (PySide6); tarayıcı gerekmez.
- **Tarayıcı sürümü:** güncel her web tarayıcısında, yerel bir klasörden çevrimdışı olarak da çalışır.

**İndirme:** Windows ve macOS için kullanıma hazır programlar [Releases](https://github.com/pemeurer/PotteryDrawer/releases/latest) bölümünde – Python kurulumu gerekmez.

![Standart stilde levha](docs/screenshots/01_tafel_standard.png)

## Özellikler

**Çizim ve üzerinden çizim**
- Taranmış kurşun kalem taslak çizimlerini içe aktarma (PNG, JPG, TIFF). Tarama çözünürlüğü dosyadan okunur; çizim gerçek boyutunda (1:1) tanınır ve levha ölçeğinde gösterilir (varsayılan 1:3).
- Illustrator veya Photoshop'taki gibi kalem aracı: tıklama = köşe, sürükleme = eğri, başlangıç noktasına tıklama = kapat. Ayrıca serbest çizim, çizgi, dikdörtgen ve elips araçları.
- Mevcut çizgileri her zaman düzenleme: çizgiye devam etme veya çizgileri birleştirme, bağlantı noktası ekleme veya silme, segmentleri sürükleyerek bükme (yalnızca sürüklenen segment değişir), noktaları çerçeveyle seçme, çizgileri ayırma, yönü ters çevirme. Illustrator veya GIMP'teki gibi Bézier tutamaçları: seçili bir bağlantı noktası kendi tutamaçlarını ve komşu noktaların ona bakan tutamaçlarını gösterir. Araç çubuğundaki iki araç, herhangi bir çizgiye tek tıklamayla nokta ekler veya siler: *Nokta ekle* (I) ve *Nokta sil* (U; ardından iki komşu nokta doğrudan birleştirilir).
- Düzenlerken yaslama: sürüklenen bağlantı noktaları, yeni kalem noktaları ve yeni çizgilerin başlangıç ve bitiş noktaları çizgi uçlarına, bağlantı noktalarına, kesişim noktalarına ve çizgilere yaslanır.
- *Ölç* (cetvel, M tuşu): sürükleme = mesafe, bir çizgiye tıklama = çizginin uzunluğu veya çevresi. Gerçek boyutta (buluntunun ölçeğine göre) ve levha üzerindeki boyutta gösterilir; bağlantı noktalarına, kesişim noktalarına ve çizgilere yaslanır.
- *Silgi/makas* (X tuşu): çizgilerin üzerine çerçeve çizme = içindeki kısmı silme (eğrilerde de tam olarak); bir çizgiye tıklama = orada bölme (makas); Alt+tıklama = segmenti silme.
- *Dönüştür:* Ctrl/⌘ ve Shift ile tıklayarak çoklu seçim. Bir veya birden fazla nesne için köşe tutamaçları (boyut veya ölçek) ve döndürme tutamacı (Shift = 15° adımlar) olan seçim çerçevesi. 3×3 referans noktası, X/Y, G/Y (orantılı, ölçeği değiştirir), açı ve düğmeler (±90°/±15° döndürme, yatay/dikey çevirme, ±%10) içeren “Dönüştür” alanı. Klavye: Ctrl+←/→ döndürme, Ctrl+↑/↓ boyut. Sol araç çubuğunda ayrı araçlar olarak da: taşı (W), döndür (D) ve ölçekle (K) – levhanın herhangi bir yerinde, seçilen referans noktası etrafında sürükleyin; seçili tek bir görüntü veya çizgi üzerinde de çalışırlar.
- Görüntüyü veya taslak çizimi *değiştir:* gözden geçirilmiş bir sürüm aynı yere gelir (merkez, döndürme ve katman korunur). *Yerinde yapıştır* (Ctrl+Shift+V), başka bir levhada da.
- Çizgi kalınlığı (varsayılan 0,5 pt), renk, kesikli/noktalı çizgiler, kapalı alanları doldurma – birden fazla çizginin çevrelediği alanlar dahil.
- Backspace veya Ctrl+Z ile geri alma, Ctrl+Y ile yineleme.

**Kaplar ve ölçek**
- *Kabı tamamla:* çizilen profilden ve ağız çapından orta eksen, ağız çizgisi ve yansıtılmış dış kontur oluşturulur. Belirsiz çaplar kesik ağız çizgisiyle gösterilir. Dosya adındaki bir çap (örn. `…_dm26_…`) otomatik olarak alınır.
- Karşı taraf profildeki değişiklikleri otomatik olarak izler (“Karşı tarafı otomatik yansıt”, örneğin dipler için kapatılabilir). Profilin eksenin ötesinde kalan kısımları (örneğin bir dip) gizlenir.
- Çapı doğrudan çizimde sürükleme (ağız çizgisinin ucundaki turuncu eşkenar dörtgen); sağdaki değer birlikte güncellenir.
- *İç yüzü oluştur …:* duvar kalınlığı mesafesinde paralel eğri.
- *Kap profiline aittir:* dış kontur ve yansıtma, bu şekilde işaretlenmiş tüm çizgilerden oluşturulur; boşluklar kesik çizgiyle tamamlanır (dışta, içte ve karşı tarafta).
- *Tek kapta birleştir:* bir ağız parçası ile daha sonra bulunan bir dip parçası (iki buluntu) ortak eksende hizalanır ve birleştirilir. Bir taslak çizim mevcut bir buluntunun içine aktarılabilir; merkezi kap eksenine yaslanır.
- Seçili buluntunun dışında çizmeye başlamak yeni bir buluntu başlatır. *Ayrı buluntu olarak ayır* parçaları ayırır.
- Her buluntunun kendi ölçeği vardır. Köşe tutamacını sürükleme = ölçeği değiştirme; etiket (örn. “(ölçek 2:3)”) ve levha açıklaması kendiliğinden uyarlanır.
- *Ölçek bilgisini düzelt:* bir tarama veya büyütme hatası sonradan fark edilirse, çizimin sayfadaki boyutu değiştirilmeden ölçek bilgisi değiştirilebilir.
- Fotoğraflar, aralarındaki mesafe bilinen iki nokta yardımıyla kalibre edilebilir.
- İsteğe bağlı olarak çizimin üstünde veya altında yarıçap bilgisi (“r = 13 cm”) ve ölçeğe uyum sağlayan bir ölçek çubuğu.

**Levhalar**
- Çerçeveli, yatay ve dikey bölüm ayırma çizgileri, bölüm başlıkları ve otomatik açıklaması olan DIN A4 levhalar.
- Bölümlerin ölçekleri farklıysa her biri kendi ölçek satırını alır ve ortak açıklamada ölçek belirtilmez.
- Bölüm ortalarına, kap eksenine (iç/dış ayırma çizgisi) ve komşu çizimlerin ağız yüksekliğine yaslama – kapatılabilir (S tuşu, sürüklerken Alt = serbest).
- Sınır uyarıları: bir çizgi, görüntü veya metin çerçeveyi ya da bir bölüm ayırma çizgisini keserse durum çubuğunun solunda küçük bir uyarı düğmesi belirir; tıklandığında ilgili çizgi vurgulanır. Buna yine de izin verilir.
- “Levha N” konumu her levha için ayrı: otomatik (çift solda/tek sağda veya çift sağda/tek solda; kendi ayarı olmayan levhalar için proje genelinde geçerli), sol veya sağ.
- Katmanlar sekmesi: çizimleri ve parçalarını yeniden sıralama, opaklığı değiştirme, öğeleri gizleme.
- Gerçek yayınlara dayanan stil şablonları: *Standard*, *Archäologie im Rheinland*, *Bonner Jahrbücher*, *Kölner Jahrbuch* – her ayar tek tek uyarlanabilir, yazı tipleri seçilebilir.
- 150–1200 dpi ile SVG (vektör), PNG veya JPG olarak dışa aktarma; taslak çizimler dışa aktarılmaz.

**CAD ile veri alışverişi (DXF)**
- AutoCAD, QGIS, Illustrator vb. programlardan gelen çizimler için DXF içe aktarma: çizgiler, çoklu çizgiler, yaylar, daireler, elipsler, spline'lar, metinler ve bloklar.
- DXF dışa aktarma: seçili buluntular gerçek boyutta veya levhanın tamamı kâğıt boyutunda; çerçeve, buluntular ve etiketler için ayrı katmanlar; kesikli çizgiler korunur, eğriler spline olarak yazılır. Görüntüler DXF'e dahil edilmez.
- DWG kapalı bir Autodesk biçimidir: bir DWG dosyası tanınır ve AutoCAD'de DXF olarak kaydedilmesi (veya ücretsiz ODA File Converter ile dönüştürülmesi) gerektiğine dair bir uyarı gösterilir.

**Diller**
- Almanca, İngilizce, Fransızca, İtalyanca, Yunanca, Türkçe, Rumence ve İspanyolca arayüz – sağ üstteki bayrakla değiştirilir.
- Levha metinlerinin dili (“Levha 1” / “Tafel 1” / “Plate 1”, “doğal büyüklüğün üçte biri” …) her belge için ayrı olarak ayarlanır.

| Yaslama ve Kölner Jahrbuch stili | Bir taslak çizimin üzerinden çizim |
|---|---|
| ![Yaslama](docs/screenshots/02_kjb_einrasten.png) | ![Üzerinden çizim](docs/screenshots/03_nachzeichnen.png) |
| **Katmanlar, Yunanca arayüz, Bonner Jahrbücher stili** | **İngilizce arayüz, Archäologie im Rheinland stili** |
| ![Katmanlar](docs/screenshots/04_ebenen_griechisch.png) | ![AiR stili](docs/screenshots/05_air_englisch.png) |

Dışa aktarılmış levha (PNG): [docs/screenshots/06_export_tafel.png](docs/screenshots/06_export_tafel.png)

## Başlarken

### Masaüstü sürümü (Python)

Gereksinimler: Python 3.10 veya üstü ve üç paket:

```bash
pip install PySide6-Essentials numpy pillow
python native/main.py
```

Windows'ta `PotteryDrawer (Python) starten.bat` dosyasına çift tıklamak yeterlidir. Bir proje dosyası argüman olarak verilebilir: `python native/main.py my_plates.potterydrawer.json`.

### Tarayıcı sürümü

`index.html` dosyasını güncel bir tarayıcıda (Chrome, Edge, Firefox) açın. Otomatik ara kaydetmenin güvenilir biçimde çalışması için programı küçük yerel sunucu üzerinden başlatmanız en iyisidir:

```bash
python potterydrawer_browser.py
```

Windows'ta: `PotteryDrawer (Browser) starten.bat` dosyasına çift tıklayın. İnternete hiçbir şey gönderilmez; tüm veriler kendi bilgisayarınızda kalır.

## Proje dosyaları

Projeler `*.potterydrawer.json` olarak kaydedilir (görüntüler gömülüdür). Her iki sürüm de aynı biçimi okur ve yazar; bu sayede sürümler arasında istediğiniz zaman geçiş yapabilirsiniz. Programın eski adı *Scherbenzeichner* ile oluşturulmuş dosyalar (`*.scherben.json`) hâlâ açılabilir.

## Klavye kısayolları (başlıcaları)

| Tuş | İşlev | Tuş | İşlev |
|---|---|---|---|
| V | Seçim | A | Doğrudan seçim (noktalar, tutamaçlar) |
| P | Kalem | B | Serbest çizim |
| L / R / E | Çizgi, dikdörtgen, elips | G / T | Doldur, metin |
| Backspace / Ctrl+Z | Geri al | Ctrl+Y | Yinele |
| S | Yaslama açık/kapalı | N | Yeni buluntuya başla |
| M | Ölç | X | Silgi/makas |
| W, D | Taşı, döndür | K | Ölçekle (büyüt/küçült) |
| I | Çizgiye nokta ekle | U | Nokta sil |
| Ctrl+← / → | Döndür | Ctrl+↑ / ↓ | Boyutu değiştir |
| Ctrl+Shift+V | Yerinde yapıştır | O | Taslak çizimler açık/kapalı |
| F1 | Yardım | | |

## Geliştiriciler için

```
index.html, style.css, js/   browser version
native/                      desktop version (PySide6): main.py, scherben/, tests/
i18n/                        translations (shared by both versions)
tools/gen_i18n.py            generates js/i18n.js, --check verifies all translations
```

Masaüstü sürümünün testleri: `python native/tests/test_<name>.py` (bazı testler depoda bulunmayan örnek taramalara ihtiyaç duyar). Çeviri denetimi: `python tools/gen_i18n.py --check`.

## Sorumluluk reddi

PotteryDrawer, satılabilirlik, belirli bir amaca uygunluk veya üçüncü kişi haklarını ihlal etmeme dahil olmak üzere açık ya da örtük hiçbir garanti olmaksızın “olduğu gibi” sunulmaktadır. Kullanım tamamen kendi sorumluluğunuzdadır.

- Yazar, özellikle veri kaybı, hatalı dışa aktarımlar veya yanlış sonuçlar olmak üzere her türlü zarardan sorumlu tutulamaz.
- Ölçüler, ölçekler, çaplar ve yarıçaplar sizin girdilerinizden (tarama çözünürlüğü, kalibrasyon, seçilen ölçek) hesaplanır. Çizimleri ve levhaları yayınlarda veya raporlarda kullanmadan önce lütfen kendiniz kontrol edin.
- “Archäologie im Rheinland”, “Bonner Jahrbücher” ve “Kölner Jahrbuch” stil şablonları yayımlanmış sayfalardan türetilmiş yaklaşık uyarlamalardır. PotteryDrawer bu yayınlar veya yayıncıları ile bağlantılı değildir, onlar tarafından yetkilendirilmemiş veya önerilmemiştir; adlar yalnızca sayfa düzenini tanımlamak için kullanılır. Her zaman ilgili derginin güncel yazar yönergeleri esastır.
- Proje dosyalarınızı düzenli olarak yedekleyin.

## Lisans ve destek

© 2026 Peter Meurer – **GNU General Public License v3** kapsamında açık kaynak yazılım (bkz. [LICENSE](LICENSE)). Garanti yoktur – kullanım sorumluluğu size aittir.

İşe yaradı mı? [Bana bir malt içeceği ısmarlayın!](https://paypal.me/PeMeurer)
