# ZeroTouch

Windows 10/11 x64 için ücretsiz ve açık kaynaklı el kontrolü. Web kameranızla imleci hareket ettirin, pencereleri taşıyın ve sayfaları kaydırın. Tek ve çift el kontrolü, sanal klavye, hızlı işlem tekerleği, uygulama profilleri ve jest editörü aynı sürümde sunulur. Hesap veya etkinleştirme anahtarı gerekmez.

[Kaynak kodu](https://github.com/ReisFurkaen/zerotouch) · [Hata bildir](https://github.com/ReisFurkaen/zerotouch/issues) · [Apache-2.0](LICENSE)

## Kaynaktan çalıştırma

Windows x64, Python 3.12 x64 ve bir web kamerası gerekir. Proje klasöründe PowerShell açın.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe main.py
```

Sonraki açılışlarda `Start_ZeroTouch.bat` kullanabilirsiniz. El modeli `models/hand_landmarker.task` yolunda bulunur. [Modelin kaynağı](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task).

## İlk kullanım

1. Ayarlar’da **Deneme modu** seçiliyken kamerayı açın. Zero Akademisi ile masaüstüne komut göndermeden pratik yapın.
2. Gerçek kontrol için kamerayı kapatın, Deneme modunu kapatıp kamerayı yeniden açın. Bir elinizi bir saniye gösterin ve kıskacı bırakın. İkinci el kadraja girdiğinde çift el kontrolüne geçilir.
3. Duraklatmak için **Esc**, **Ctrl+Shift+Z** veya iki yumruğu bir saniye tutma hareketini kullanın. Uygulamayı tamamen kapatmak için sistem tepsisinden **Çıkış** seçin.

## Tek el (sağ veya sol)

| Hareket | İşlem |
|---|---|
| İşaret parmağını hareket ettir | İmleç |
| Kısa kıskaç kapat/aç | Sol tık |
| Kıskacı tut (250 ms) veya hareket ettir | Aktif pencereyi taşı; açınca bırak |
| Başparmağı bük/aç, diğer parmaklar açık | Sağ tık |
| Yalnız işaret açık, diğer dört parmak kapalı | Sol tuş basılı seçim/sürükleme; açınca bırak |
| İşaret ve orta açık/yakın, diğerleri kapalı; dikey hareket | Kaydırma |
| Aynı iki parmak pozu; yatay hareket | Sekme değiştir |
| Yumruk 150–450 ms, ardından aç | Sanal klavye |

Tek elde kıskaç sol tık ve taşıma arasında süre/hareketle ayrılır. Taşıma bittikten sonra sol tık gönderilmez. Tek elde çift kıskaç, çift eldeki büyütme kısayoluna dönüştürülmez; tıklama için ayrılmıştır.

## Çift el

| Hareket | İşlem |
|---|---|
| Sağ işaret parmağını hareket ettir | İmleç |
| Sol kıskaç yap | Sol tık |
| Sağ kıskacı tutup hareket ettir | Pencereyi taşı |
| İki kıskacı kapatıp elleri hareket ettir | Sol üst ve sağ alt köşeden boyutlandır |
| Sağ başparmağı büküp aç | Sağ tık |
| Sağ elde yalnız işareti açık tut | Seçim / sürükleme |
| Sağ elle art arda iki kısa kıskaç yap | Pencereyi büyüt / geri yükle |
| Sağ kıskacı tutup sol işaret ve orta parmağı birlikte hareket ettir | Sol elle pencere taşı |
| Sol işaret ve orta parmağı yakın tutup dikey hareket ettir | Kaydır |
| Aynı pozu yatay hareket ettir | Sekme değiştir |
| Sol yumruğu 150–450 ms tutup aç | ZeroTouch'u öne getir |
| Sol yumruğu en az 600 ms tut | Hızlı işlem tekerleğini aç / kapat |
| Tekerlek açıkken sol yumruğu hareket ettir | Tekerleği taşı |
| Sağ yumruğu 150–450 ms tutup avucu aç | Sanal klavyeyi aç / kapat |
| İki yumruğu 1 saniye tut | Kontrolü duraklat |

## Güncel kamera ve kontrol akışı

Elle kalibrasyon isteğe bağlıdır. Kayıtlı profili olmayan eller için kamera açıkken rahat avuç pozundan geçici eşikler öğrenilir. [Jest değişiklikleri ve kullanım rehberi](JEST_RAPORU.md)

- Varsayılan klasik kontrolde herhangi bir elinizi bir saniye gösterin. İlk algılamada sağ elinizi önizlemenin sağında, sol elinizi solunda tutun. İmleç eski hassasiyet ayarını ve işaret parmağı konumunu kullanır. Duraklatma sonrası ellerinizi kadrajdan çıkarıp geri getirin veya **Etkinleştir** düğmesine basın.
- Varsayılan el kontrolü elleri izler. Kadraja giren başka bir el de kontrolü etkileyebilir. Uyarlanabilir imleç varsayılan olarak açıktır. El hızına bağlı olarak imleç hassasiyeti %45'e kadar artar.
- Ayarlar bölümünde kalibrasyon el başına eşikleri kaydeder. Uyarlanabilir imleç açıkken avuç boyutu, hız ve titreme ölçümleri yalnızca o oturumda öğrenilir. Yorgunluk azaltma, daha alçak ve küçük hareketlere izin verir. Etkin programın .exe adına göre hassasiyet ve yorgunluk ayarlarını kaydedebilirsiniz.
- Kamera ekranı işlenen kare hızını, sürücüden okuma sonrasından algılama bitimine kadar geçen süreyi, kare boyutunu, sistem CPU/RAM yükünü ve Windows sayaçları varsa en yoğun GPU motorunu gösterir. Sürücü kendi çözünürlüğünde açık kalır. Yazılım, işleme için kare boyutunu ve yayın hızını 640×480 / 8 FPS ile 1280×720 / 30 FPS arasında sınırlar. Üç saniye boyunca el algılanmazsa bekleme modunda üst sınır 8 FPS olur. Etkin kullanımda yük durumuna göre 15, 24 veya 30 FPS hedeflenir. Gerçek hız sürücüye ve işleme süresine bağlıdır.
- **Ayarlar → Tanılama raporu oluştur** ölçümleri ve güncelleme hata durumunu %LOCALAPPDATA%\ZeroTouch\reports altında JSON olarak kaydeder. Görüntü içermez. Dönen günlükler aynı uygulama dizinindedir.
- Kamera süreci kamera_akis.py, görüntü analizi el_takibi.py, kontrol ve giriş güvenliği kontrol_durumu.py, hareket ayarları hareket_profili.py, ölçümler tanilama.py içindedir. El takibi için yalnızca HandLandmarker modeli yüklenir.

## Doomsday

Kamera açıkken iki elini parmaklar yukarı bakacak şekilde göster. Avuçlarını göğüs hizasında birleştirip bir saniye tut. Önizlemenin altındaki ince çizgi dolana kadar iki elini de görünür tut. Elleri birbirinden ayırıp aynı hareketi tekrarlayarak çıkabilirsin. Ayarlar → Tema rengi bölümündeki Doomsday seçeneğini kapatmak da efekti sonlandırır. Kamera kapanınca önceki tema geri gelir.

Jest yalnızca el noktalarını kullanır. Akademi, kalibrasyon ve duraklatma sırasında devre dışıdır. Önizlemedeki metal maske, MediaPipe yüz modelinden gelen 23 noktaya göre yüz hatlarına uyar. Koyu yeşil kapüşon saçları, enseyi ve boğazı örter. Gözler ve kapüşonun ya da maskenin önünden geçen eller görünür kalır. Vücut modeli çalıştırılmaz. El ve yüz takibi efekt eklenmeden önceki görüntüyle çalışır. Bu özellik görüntü kaydetmez veya göndermez.

Mod açıkken her ekranda hafif bir karartma ve köşe mühürleri görünür. Bu katman tıklamaları almaz ve ekranın parlaklık ayarını değiştirmez. Esc tuşu kontrolü duraklatır ve modu kapatır.

## Görünüm ve ilk açılış

- Ayarlar → Tema rengi altında Okyanus, Nane, İris, Gül, Kehribar ve Grafit seçenekleri bulunur. Seçim anında uygulanır ve kullanıcı ayarlarında saklanır.
- İlk açılışta Akademi kamerayı açmadan önce izin ister. Hayır seçilirse eğitim daha sonra üst çubuktan başlatılabilir.
- Klasik modda 750 ms veya daha uzun el kaybı sonrası tekrar bir saniyelik etkinleştirme gerekir.

## Kolay işlem tekerleği

Çift el kullanımında sol yumruğu 600 ms tutmak masaüstü komutu yerine tekerleği açar. Aynı yumruk tutulurken sol el hareketi halkayı taşır; bırakınca konum korunur. Yeniden yumruk tutmak kapatır. Çift yumrukla durdurma önceliklidir. Tek el jestleri değişmez.

Sekiz işlem: sağ tık, klavye, oynat/duraklat, ses azalt/artır, kopyala, yapıştır ve masaüstü. Halka odağı almaz; merkezi boş ve tıklama geçirgendir. Menü açıkken jestler devam eder. Sağ tık hedefi halkaya girmeden önceki imleç konumudur. Deneme modunda menü sistem komutları uygulanmaz.

Başlatma, çift yumrukla durdurma, sol yumruk menüsü, klavye için kısa yumruk ve kıskaç beklemesi sırasında imleç çevresinde saat yönünde dolan mavi halka görünür. Kamera verisi kesilirse gösterge gizlenir. `zerotouch/quick_wheel.py` arayüzü, kamera işçisinin durum örneklerini tüketir. Kontrol: sözdizimi, import ve widget çizimi; gerçek kamera testi yapılmadı.

## Kalibrasyon: tekrarlar ve bağımsız doğrulama

Her el için açık avuç, yumruk, başparmak, kıskaç, seçim ve kaydırma pozları üç ayrı tekrar ile ölçülür. Tekrarlar arasında açma/gevşetme doğrulanır. Hafif mesafe/açı değişimleri yapılabilir; her örnekte en az 8 kare ve 450 ms kararlı gözlem gerekir. El kadraj dışında veya çok küçükse ölçüm kabul edilmez; bu kontrol örtülme tespiti değildir.

Hesaplanan profil, ölçüme katılmayan yeni poz örnekleriyle doğrulanır. Sağ tık pozunda kıskacın açık olması da denetlenir. Uyuşmayan poz tek başına yeniden ölçülür. Bu aşama güvenli poz provasıdır; hedef tıklama/sürükleme oyunu veya hareket alanı kalibrasyonu içermez. Model eğitimi yapılmaz. Kalıcı kayıt için mevcut Profili onayla düğmesi kullanılır; iptal ve önceki profili geri yükleme korunur. Mevcut profil dosyası geliştirme sırasında değiştirilmemiştir.

Kamera ve kalibrasyon önizlemesinde 21 nokta, 1 piksel kalınlığında yumuşatılmış mavi çizgilerle birleştirilir; eklem noktaları 3 piksel yarıçapla çizilir. Kısa sözdizimi/import, profil yükleme ve çizim kontrolü yapılmıştır; gerçek kamera doğrulaması kullanıcıya bırakılmıştır.


### Rahat poz kabulü ve kalibrasyon kamera sekmesi

Kalibrasyona girişteki açık el, yumruk, başparmak, kıskaç ve parmak aralığı kabul koşulları gevşetildi. Kıskaç sabit dar mesafe yerine kişisel açık el mesafesiyle karşılaştırılır. Tekrar arası açma/gevşetme kişisel açık el ölçümüne göre değerlendirilir. Kararlılık toleransı genişletildi; profil üretiminde minimum açı ayrışması 10 derece, kıskaç ayrışması 0.15 olarak tutulur. Bağımsız prova çalışma eşikleriyle yapılır; belirsiz ölçümler doğrudan başarılı sayılmaz.

Kalibrasyonu başlat düğmesi gerektiğinde kamerayı başlatıp Kalibrasyon kamerası sekmesini seçer. Aynı kamera önizlemesi ana sekmeyle paylaşılır; ikinci kamera açılmaz. Büyük yönergeler el, tekrar ve yapılacak hareketi gösterir. Sekmede yeniden başlat, onayla ve iptal düğmeleri vardır. Kaydedilmiş profiller değiştirilmedi. Kontrol: kısa kabul sınırı kontrolleri ve sekmeler arasında widget geçişi; kamera testi yapılmadı.

## Veriler ve güncellemeler

Kamera kareleri cihazda işlenir. Ayarlar ve profiller `%LOCALAPPDATA%\ZeroTouch` altında saklanır. Uygulama açılışta `/version` üzerinden güncellemeleri denetler. Bu istek kamera görüntüsü, profil veya cihaz kimliği içermez. Bağlantı olmadan da el kontrolünü kullanabilirsiniz.

## Geliştirme

- `main.py` ve `zerotouch/integrated_ui.py` uygulamayı başlatır ve arayüzü yönetir.
- `zerotouch/mfy/` kamera, el takibi, kalibrasyon ve masaüstü komutlarını içerir. [El tespiti](EL_TESPITI_RAPORU.md) ve [jest analizi](JEST_RAPORU.md) raporlarında ayrıntılar bulunur.
- `tests/` donanımsız kontrolleri, `dev/` arayüz ve kamera denetim araçlarını içerir. `dev.camera_check` gerçek kamerayı açar.
- `server/worker.js` imzalı güncelleme bilgisini sunar. Kaynaktan çalıştırmak için sunucu kurmanız gerekmez.
- [Windows paketi](packaging/RELEASE_NOTES.md) ve [güncelleme yayımlama](packaging/UPDATE_PUBLISHING.md) yönergeleri.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m dev.ui_tabs_check
```

Hata bildirimine Windows sürümünü, beklenen davranışı ve tekrarlama adımlarını ekleyin. Kişisel ayarları, kamera görüntülerini ve özel anahtarları paylaşmayın.

## Lisans

Copyright 2026 Mehmet Furkan Yelkaya. ZeroTouch kaynak kodu [Apache License 2.0](LICENSE) kapsamında sunulur. Üçüncü taraf kütüphaneler ve modeller kendi kullanım koşullarına tabidir. Ayrıntılar [NOTICE](NOTICE) dosyasında bulunur.
