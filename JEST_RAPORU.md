# ZeroTouch · Jest algılama ve ilk kullanım raporu

**Kaynak kod güncellendi.** Yeni kullanıcı, elle kalibrasyon yapmadan işaret parmağıyla imleci yönetebilir ve kısa bir kıskaç hareketiyle sol tıklayabilir. Gerçek kamera ve kullanıcı denemesi yapılmadığı için yanlış komutların ne kadar azaldığı henüz bilinmiyor.

## Hemen kullanmak için

1. Açık ZeroTouch sürecini kapatıp proje kökündeki [Start_ZeroTouch.bat](Start_ZeroTouch.bat) dosyasından başlatın. Mevcut kurulum paketi yeniden üretilmedi.
2. İlk denemede masaüstüne komut göndermemek için kamera kapalıyken **Ayarlar → Kamera → Deneme modu** seçeneğini açabilirsiniz.
3. Kamerayı açın. Sağ veya sol elinizi bir saniye rahatça açık gösterin. Sağ el ilk görüldüğünde aynalı önizlemenin sağında, sol el solunda olsun.
4. İşaret parmağınızı hedefe götürün. Başparmağınızla işaret parmağınızı kısa süre birleştirin. Önizlemede bırakma yönlendirmesi görününce ayırın. İki elle kullanırken sağ el hedefi gösterir, sol el tıklar.
5. **Esc** ile duraklatabilirsiniz. Devam etmek için **Etkinleştir** düğmesini kullanın ya da ellerinizi kadrajdan çıkarıp yeniden gösterin.

İlk açılışta sunulan Zero Akademisi isteğe bağlıdır. Eğitimi daha sonra üst çubuktan da başlatabilirsiniz.

## 1. Altı değişiklik

| Alan | Uygulama | Kullanıcıya etkisi |
|---|---|---|
| 3B analiz | Aynı el tespitinin ekran noktalarıyla 21 dünya koordinatı birlikte taşınıyor. Eklem açılarına ve parmak aralıklarına derinlik bilgisi katılıyor. | Yan görünüm ve kamera doğrultusunda üst üste gelen parmaklar ek bir ölçümle değerlendiriliyor. |
| Otomatik uyarlama | Kayıtlı profili olmayan eller için doğal açık el örneklerinden oturumluk eşikler hesaplanıyor. | Kullanıcıya zorunlu bir ölçüm sihirbazı gösterilmiyor. |
| Güven puanı | Avuç boyutu, kadraj dışına taşan noktalar, eklem geometrisi, ani sıçrama ve yakın karelerdeki poz tutarlılığı değerlendiriliyor. | Zayıf ölçümlerde kontrol bekliyor. Önizleme puanı gösteriyor. |
| Hareket geçmişi | Her fiziksel el için son 240 ms içindeki en fazla beş poz saklanıyor. | Tek karelik poz değişiminin doğrudan komuta dönüşmesi zorlaştırılıyor. |
| Çakışma önleme | Durdurma, özel kurallar, seçim, sağ tık, kıskaç ve kaydırma arasındaki öncelikler güncellendi. | Örneğin kıskaç kapanırken seçim ve sağ tıklama engelleniyor. |
| Canlı geri bildirim | Kamera önizlemesinde algılanan poz, 100 üzerinden puan ve çubuk görüntüleniyor. | El belirsizse yakınlaşma önerisi gösteriliyor. |

## 2. Jestlerin kullanımı

Tüm kullanıcılar aynı jest akışını kullanır. Jest editöründen komutları özelleştirebilirsiniz.

Tek elde kısa kıskaç tıklar, uzun tutma veya hareket pencere taşımayı başlatabilir. İki elde sağ el imleci yönetir, sol kıskaç tıklar. Uyarlanabilir imlecin %45 hız desteği korunur.

## 3. Kalibrasyon ve 3B ölçüm

**Kayıtlı sağ ve sol el profilleri ayrı ayrı korunuyor.** Geçerli bir profil varsayılan sayılarla aynı değerleri taşısa bile kayıtlı olduğu anlaşılabiliyor. Profil bulunmayan elde yazılım hemen hazır eşiklerle çalışıyor. Otomatik uyarlama yalnızca yeterince kaliteli ve rahat açık el örnekleri toplanırsa devreye giriyor.

Her el için en az altı örnek ve en az 320 ms süre gerekiyor. Hareketli, kapalı veya düşük kaliteli pozlardan yeni eşik çıkarılmıyor. Son 20 örnekle sınırlı pencerede her parmağın açı aralığı en fazla 18 derece olmalı. Ortanca açılara göre açılış ve kapanış eşikleri, açık el mesafesine göre kıskaç eşikleri belirleniyor. Parmakların açılma sınırı en fazla 13 derece, başparmağınki en fazla 20 derece gevşetiliyor. Kıskaç kapanma eşiği 0,30–0,40 aralığında tutuluyor.

Uyarlama el başına oturumda bir kez tamamlanıyor. Sonuçlar otomatik olarak diske yazılmıyor. Elle kalibrasyon isteğe bağlı olarak kullanılabiliyor. Kullanıcı tek el için elle kalibrasyon kaydederken diğer elin geçici öğrenme sonucu kayıt dosyasına karıştırılmıyor.

3B açı katkısı normal görünümde %28, dar avuç görünümünde %60 ile sınırlandı. Bir eklem açısının değişimi en fazla 28 derece. Geçersiz veya eksik 3B noktalar, makul olmayan avuç boyutları ya da çok kısa eklem vektörleri görüldüğünde 2B ölçümler kullanılıyor. İmleç konumu yine ekrandaki işaret parmağından geliyor.

## 4. Güven göstergesini okuma

Puan, görüntü geometrisi ve son pozların tutarlılığı için hesaplanan bir göstergedir. **90/100, ölçülmüş %90 doğruluk anlamına gelmez.** İki elde önizleme daha düşük olan puanı gösterir. Poz etiketi algılanan şekli, durum satırı ise kontrolün ne yaptığını gösterir. Örneğin iki parmağın görülmesi tek başına kaydırma komutu gönderildiği anlamına gelmez.

- Ölçüm kalitesi 0,55'in altına düşerse komutlar bekletilir ve basılı girdiler bırakılır. Bu eşik, ekrandaki birleşik puandan önce uygulanır.
- Kararlı poz için son iki ölçümün aynı olması ve aynı pozun yakın geçmişteki oyların en az %60'ını alması gerekir. Geçiş pozu kararlı sayılmaz.
- Seçim ve başparmak tıklaması için kıskaçla çakışmayan kararlı bir poz aranır. Yumruk işlemleri de poz geçmişinden yararlanır. İki el birden kapanırken özel kuralların durdurma hareketinin önüne geçmesi engellenir.

## 5. Değiştirilen dosyalar

| Dosya | Görevi |
|---|---|
| [jest_analizi.py](zerotouch/mfy/jest_analizi.py) | 3B ölçüm, oturumluk uyarlama, geçmiş ve güven |
| [el_takibi.py](zerotouch/mfy/el_takibi.py) | Tam kare ve bölgesel tespitlerde 3B verilerin ilgili elle eşleşmesi |
| [kamera_kalibrasyon.py](zerotouch/mfy/kamera_kalibrasyon.py) | Profil kaynağının ayrılması |
| [kamera_kontrolu.py](zerotouch/mfy/kamera_kontrolu.py) | Kamera döngüsü, karar sırası, giriş güvenliği ve önizleme |
| [en.json](zerotouch/en.json) | Jest geri bildirimlerinin İngilizce karşılıkları |
| [test_gesture_analysis.py](tests/test_gesture_analysis.py) | 7 sentetik test senaryosu |
| [README.md](README.md) | Güncel kullanım ve teknik akış |

## 6. Doğrulama ve kalan belirsizlikler

Model sonucundan komut gönderimine kadar veri akışını, kalibrasyon kaydını, önizlemeyi ve giriş korumasını statik olarak inceledim. Proje talimatı gereği test, derleme ve linter çalıştırmadım. Kamerayı açmadım. Mevcut kurulum dosyası güncellenmedi.

Eklenen testler derinlikte ayrık parmakları, 2B geri dönüşü, kayıtlı profilin korunmasını, doğal açık elden öğrenmeyi, kalitesiz örneklerin reddini, tek karelik yanlış pozu ve anlık konum sıçramasını kapsıyor. Testlerin çalışma sonucu bilinmiyor.

Gerçek kullanımda örtüşen eller, çok düşük ışık, zayıf derinlik tahmini ve düşük kare hızı hâlâ sorun yaratabilir. Birden fazla doğrulama çok hızlı hareketleri kaçırabilir. Eski 2B ölçümlerle elle oluşturulmuş profiller yeni 3B katkısıyla farklı hissedilebilir. Ek model veya yeni bağımlılık eklenmedi. FPS ve gecikme değişimi ölçülmedi.

### Sahada karşılaştırma planı

İlk kez kullanan kişilerde, aynı kamera ve ışık altında önceki ve yeni sürümün sırasını dönüşümlü uygulamak öğrenme etkisini azaltır. Her denemede ilk başarılı tıklamaya kadar geçen süreyi, yanlış komut sayısını ve kaçırılan hareketleri ayrı kaydetmek gerekir.

| Deneme | İzlenecek ölçüm |
|---|---|
| Kalibrasyonsuz ilk kullanım | Yardım almadan ilk hedefe ulaşma süresi ve başarılı ilk tık |
| 20 hedefe işaret etme, tıklamama | İstemsiz tık, seçim ve sürükleme sayısı |
| 20 kısa kıskaç | Başarılı, kaçırılan ve çift tetiklenen tık sayısı |
| 10 uzun kıskaç ve 10 hareket sırasında eli çekme | Taşıma ile tıklamanın karışması ve el kaybında girdilerin bırakılması |
| Karşıdan, yan açıdan ve uzaktan aynı hareketler | Poz kararlılığı, kopma, yanlış komut, FPS ve gecikme |
| Tek elden çift ele geçiş ve Esc | Yarım işlemin sürmesi veya basılı giriş kalması |
