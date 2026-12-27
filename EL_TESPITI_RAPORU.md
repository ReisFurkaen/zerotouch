# ZeroTouch el tespiti değişiklik raporu

**Durum** — Kaynak kod güncellendi ve statik olarak incelendi. Gerçek kamerada başarı oranı, erişilebilir mesafe, açı, FPS ve gecikme ölçülmedi. Aşağıdaki sayılar yapılandırma değerleri ve geometrik hesaplardır.

Değişiklikler proje kökündeki [Start_ZeroTouch.bat](Start_ZeroTouch.bat) ile başlatılan sürümdedir. Bu dosya projenin sanal ortamından `main.py` çalıştırır. Açık uygulama, yeniden başlatılana kadar eski kodu kullanır. Mevcut `release/ZeroTouch_Setup.exe` yeniden üretilmedi.

## 1. Aktif kamera yolunda bulduklarım

Kamera ayrı bir süreçte çalışıyor. [kamera_akis.py](zerotouch/mfy/kamera_akis.py) sürücüden okuduğu son kareyi yük durumuna göre sınırlandırıp kamera işçisine gönderiyor. [kamera_kontrolu.py](zerotouch/mfy/kamera_kontrolu.py) görüntüyü aynalıyor ve [el_takibi.py](zerotouch/mfy/el_takibi.py) içindeki `Vision` sınıfını çağırıyor. Bu nedenle değişiklikleri klasik el takibine uyguladım. Alternatif kişi takibi modülünü değiştirmedim.

| Bulgu | Etkisi | Değişiklik |
|---|---|---|
| Model ve önizleme aynı küçültülmüş kareyi kullanıyordu. | 1280×720 gelen bir kare 640×360'a iniyordu. Uzak elde az sayıda piksel kalıyordu. | Küçültme yalnızca kamera panelinin önizlemesine uygulanıyor. El modeli yayımlanan karenin tamamını alıyor. |
| Tek arama tüm kadrajı kapsıyordu. | Küçük el ilk seferde bulunamazsa doğrudan o bölgeye bakılmıyordu. | Örtüşen kesitlerde arama ve son konumda yeniden tespit eklendi. |
| Eklem açıları sabit 640×480 oranıyla hesaplanıyordu. Parmak aralıklarında yatay ve düşey koordinatlar doğrudan karşılaştırılıyordu. | Aynı poz, farklı en/boy oranlarında farklı ölçülebiliyordu. | Kalibrasyon ve canlı kontrol aynı görüntü geometrisini kullanıyor. |
| Kıskaç ve iki parmak aralığının ölçeği işaret ve serçe parmak kökleri arasındaki açıklığa bağlıydı. | El yana döndüğünde bu açıklık çok küçülerek oranları büyütebiliyordu. | Bilekten orta parmak köküne olan mesafe de ölçeğe katılıyor. |

## 2. Uzakta veya kenarda kalan eli bulma

1. **Tam kare.** MediaPipe HandLandmarker video modunda çalışıyor. Avuç adayı bulma eşiğini kurulu sürümün varsayılanı olan 0,50'den 0,40'a indirdim. El varlığı ve takip eşikleri 0,50'de kaldı. Daha fazla adayın değerlendirilmesi yanlış tespit riskini de artırabilir.
2. **Son konum.** Önceki 250 ms içinde görülen bir el kaybolursa son konumunu çevreleyen kare kesit, güncel görüntüden alınır. Kesitin kenarı, elin görüntüde kapladığı en uzun boyutun 2,4 katı olarak hesaplanır ve karenin kısa kenarının %28–100 aralığına sınırlanır. Kesit kadraj dışına taşmadan kenara kaydırılır.
3. **Yeni el.** Boşta kalan el için kadraj sırayla taranır. 4∶3 ve 16∶9 yatay görüntülerde üç sütun ve iki sıra kullanılır. Her kesitin kenarı, kısa görüntü kenarının %70'idir. Örneğin 1280×720 karede 504×504 kesit kullanılır. 40 piksel genişliğindeki bir el tam karenin eninin %3,1'ini, bu kesitin eninin yaklaşık %7,9'unu kaplar. Bu hesap, eldeki gerçek ayrıntı veya doğruluk artışını ölçmez.
4. **Doğrulama.** Kesitler aynı yerel modelin bağımsız görüntü örneğinde işlenir. Böylece farklı bölgelerin koordinatları ana video takibine girmez. Ek aramada aday eşiği 0,32 ve el varlığı eşiği 0,60'tır. İlk kez yalnızca kesitte görülen aday hemen komut üretemez. Sonraki karede ana model eli bulabilir veya odaklı arama yakın konumda benzer boyutlu bir el görmelidir.
5. **Birleştirme.** Noktalar tam kadraja geri taşınır. Eksik nokta dizileri, geçersiz konumlar, görüntü dışında kalan bilek veya kritik parmak noktaları ve avuç ölçüsü 8 pikselin altındaki sonuçlar elenir. Ek aramanın zaten görülen bir eli ikinci el olarak saymasını azaltmak için avuç merkezleri el boyutuna göre karşılaştırılır. Önceki elin koordinatları güncel ölçüm olarak döndürülmez.

## 3. Yan görünüm ve jestler

- İlk bölgesel tarama doğal oranlarla çalışır. Sonraki taramalar doğal görünüm ile yatayda 1,3 kat genişletilmiş görünüm arasında dönüşümlü ilerler. Amaç, dik tutulan ince profilli ele ikinci bir algılama fırsatı vermektir.
- Son konum biliniyorsa, avuç eni bilek–orta parmak kökü uzunluğunun %55'inden küçük olduğunda elin yönüne göre yatay veya dikey eksen genişletilir. İşaretlerin x ve y koordinatları komutlara aktarılmadan önce özgün kadraja çevrilir.
- Eklem açıları ve parmak aralıkları gerçek görüntü oranıyla hesaplanır. Kıskaç, iki parmak yakınlığı ve sürükleme ölçeğinde avuç eni için aynı %55 alt sınırı kullanılır. Kalibrasyon örneklerinde ölçeğin en az 18 piksel olması gerekir. Bu eşik canlı el tespitinden ayrıdır.
- Kayıtlı profillerin içeriği ve dosya biçimi değişmedi. Özellikle geniş ekranlı görüntüde eski ölçümlerle kaydedilen kıskaç veya iki parmak eşikleri farklı hissedilebilir. Bu durumda ilgili eli yeniden kalibre etmek yararlı olabilir.

## 4. İkinci turda değişenler

| Durum | Uygulanan yöntem | Sınır |
|---|---|---|
| El kadraja kenardan giriyor | Son taramadan itibaren değişen piksellerin yoğun olduğu bölgeye, kısa kenarın %52'si boyutunda bir kesitle öncelik veriliyor. Zaten görünen ellerin çevresi bu aramadan çıkarılıyor. | Hareket iki taramada üst üste öncelik alamıyor. Kadraj genelindeki büyük ışık değişimlerinde sırayla tarama sürüyor. Başka hareketli nesneler de bir tarama hakkını kullanabilir. |
| El hareket ederken tam karede kayboluyor | Önceki karedeki avuç çevresi güncel görüntüde aranıyor. Güçlü ve benzersiz bir eşleşme bulunursa odak kesiti o yöne kaydırılıyor. | Doku ayrıntısı azsa, sonuç belirsizse veya kareler arası süre 180 ms'yi geçerse eski arama merkezi korunuyor. Doku eşleşmesi tek başına el olarak kabul edilmiyor. |
| Küçük el uzakta sabit duruyor | İlk altı geniş kesitten sonra, hareket önceliği almayan her üç taramadan biri kısa kenarın %46'sı boyutundaki kesitlere ayrılıyor. 1280×720 görüntüde bunlar 331×331 piksel. | Kare başına ek model çağrısı artmıyor. Geniş bölgelerin yeniden taranması biraz daha uzun sürebilir. |
| Küçük veya yan duran elde parmaklar titriyor | Avuç merkezinin yer değiştirmesi ayrıştırılıyor. Parmaklarda kalan küçük dalgalanmalar, el boyutuna ve kare aralığına göre yumuşatılıyor. | Bilek ve dört parmak kökü korunuyor. Eşik üzerindeki hareket doğrudan aktarılıyor. Çok küçük kasıtlı hareketler de yumuşayabilir. Bir karede el kaybolursa ya da aralık 120 ms'yi aşarsa eski noktalar kullanılmıyor. |

Hareket araması en uzun kenarı 320 piksel olan gri görüntülerle çalışıyor. Önceki kare ve son tarama için bu küçük görüntüler geçici olarak bellekte tutuluyor. Diske görüntü yazılmıyor. Ana modelin ham tespitleri ve arama geçmişi parmak filtresiyle değiştirilmiyor.

## 5. Kaynak kullanımı ve sınırlar

İki el tam karede bulunursa ek çıkarım yapılmaz. Diğer durumlarda kare başına en fazla iki ek çıkarım yapılır. Yeni bölge taramaları arasında el görünmüyorsa en az 100 ms, bir el görünüyorsa en az 200 ms beklenir. Kare yaşı 65 ms'ye ulaştığında yeni bölge taraması, 85 ms'ye ulaştığında odaklı arama başlatılmaz. Bunlar başlama sınırlarıdır. Devam eden bir çıkarım daha uzun sürebilir.

Tam boyutlu RGB kareler ve ikinci model örneği işlemci ve bellek kullanımını artırabilir. Ek model başlatılamazsa veya çıkarım sırasında desteklenen hata türlerinden biri oluşursa hata günlüğe yazılır ve ana görüntüyle takip sürer. Yeni model dosyası veya bağımlılık eklenmedi. Görüntü kaydı ya da dışarı aktarım eklenmedi.

Kamera sürücüsünün çözünürlüğü zorlanmıyor. Kaynak 640×480 ise yazılım daha fazla gerçek piksel elde edemez. Bekleme modunda mevcut 8 FPS sınırı korunur. Bölgesel tarama sırayla yapıldığı için ilk tanıma gecikebilir. Örtüşen parmaklar, çok düşük ışık, hareket bulanıklığı ve aşırı yan açı hâlâ hata kaynağıdır. Çok yakın iki el tek el gibi değerlendirilebilir. Klasik takip kişiyi doğrulamadığı için başka birinin eli de algılanabilir.

## 6. Doğrulama durumu

Proje talimatı gereği test, derleme ve linter çalıştırmadım. Kamerayı açmadım. Statik incelemede model seçeneklerini kurulu MediaPipe sürümüyle, koordinat dönüşümünü önizlemeyle, el kaybı akışını kontrol durumu ve kalibrasyon çağrılarıyla karşılaştırdım.

[test_hand_search.py](tests/test_hand_search.py) içinde toplam 14 sentetik senaryo bulunuyor. İlk sekiz senaryo aday doğrulama, el kaybı, çift sayım, ikinci el, geçersiz veya gecikmiş ölçüm, kesit dönüşümü, kenar kapsamı ve kalibrasyon tutarlılığını kapsıyor. İkinci turda hareket önceliği, ışık değişimi, dar kesitlerin sırası, avuç hareketi, parmak titreşimi ve el kaybında filtrenin sıfırlanması için altı senaryo ekledim. **Testler çalıştırılmadı.**

### Gerçek kamerada karşılaştırma planı

Aynı kamera, ışık ve arka planda, önceki ve yeni sürümü komutların kapalı olduğu deneme modunda karşılaştırmak uygun olur. Her konumda eli kadrajdan çıkarıp 10 kez yeniden göstermek ve her denemede 5 saniye tutmak ilk algılama ile takip kararlılığını ayrı değerlendirmeyi sağlar.

| Senaryo | İzlenecek sonuç |
|---|---|
| Yakın ve karşıdan, ardından 1 m, 1,5 m ve 2 m | 10 denemede kaç kez bulunduğu, ilk iskelete kadar geçen süre ve 5 saniyedeki kopma sayısı |
| Avuç karşıya bakarken, yaklaşık 45° ve 70° yana dönükken | İskeletin devamlılığı, açık elin yanlış kıskaç veya yumruk sayılması |
| Sol ve sağ kenar, üst ve alt köşeler | El bütünüyle kadrajdayken işaretlerin gerçek parmaklarla örtüşmesi |
| Kenardan hızlı giriş, ardından aniden durma | İlk tespit süresi, hareket sırasında kopma ve durduktan sonraki parmak titremesi |
| Sabit elde yavaş kıskaç, ardından hızlı açma | Küçük hareketlerin bastırılması veya bırakmanın gecikmesi |
| Bir el yakın, diğer el uzakta | İkinci elin bulunması, aynı elin çift sayılması, sağ/sol görevlerinin karışması |
| Boş kadraj ve elin aniden çekilmesi | Hayalet el oluşması veya eski iskeletin görünmeye devam etmesi |
| Her senaryoda kamera paneli | FPS, gecikme, işlemci ve bellek kullanımı |

Bu mesafeler ve açılar karşılaştırma noktalarıdır. Desteklenen azami menzil veya açı için henüz ölçüm yoktur.
