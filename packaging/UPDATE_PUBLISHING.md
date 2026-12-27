# ZeroTouch güncelleme yayını

Kaynak kodu [ReisFurkaen/zerotouch](https://github.com/ReisFurkaen/zerotouch) deposunda, kurulum dosyaları [ReisFurkaen/zerotouch-releases](https://github.com/ReisFurkaen/zerotouch-releases) deposunda tutulur. Eski istemciler yalnızca ikinci deponun indirme yolunu kabul eder.

## 1.3.0 geçiş sırası

1. Kaynak kodunu ve aynı sürüm etiketini yayımlayın. [Windows paketini](RELEASE_NOTES.md) hazırlayın. Eski kurulum dosyasını yeni sürüm olarak yüklemeyin.
2. Son kurulum dosyasını zerotouch-releases deposundaki v1.3.0 sürümüne ZeroTouch_Setup.exe adıyla ekleyin. Dosya sonradan imzalanırsa boyut ve özeti yeniden hesaplayın.
3. Aşağıdaki PowerShell komutlarıyla son dosyanın bayt sayısını ve SHA-256 değerini alın. [Worker](../server/worker.js) içindeki RELEASE.size ve RELEASE.sha256 alanlarına yazın. Boş bırakıldığında /version güncelleme sunmaz.

~~~powershell
(Get-Item .\release\ZeroTouch_Setup.exe).Length
(Get-FileHash .\release\ZeroTouch_Setup.exe -Algorithm SHA256).Hash.ToLowerInvariant()
~~~

4. Cloudflare üzerinde zerotouch-api adresini ve mevcut ED25519_PRIVATE_KEY_HEX secret değerini koruyun. Bu anahtar hiçbir zaman Git deposuna, istemciye veya siteye eklenmez. İstemcide yalnızca eşleşen açık anahtar bulunur. GET /version imzalı bildirimi, GET /health ve GET / sağlık durumunu sunar.
5. Eski kullanıcıların geçişi için önce mevcut Worker üzerinde yalnız RELEASE bilgisini güncelleyin. Eski istemciden yeni sürüme geçilebildiğini doğrulayın. Yeni sürüm olmadan eski doğrulama servisini kapatırsanız önceki ücretli sürümler çevrimdışı süre dolduğunda bazı özellikleri kaybedebilir.
6. Yeni paket erişilebilir olduğunda siteyi güncelleyin. Eski ödeme bağlantısını devre dışı bırakın. Geçiş tamamlandığında yeni worker.js dosyasını aynı adrese dağıtın. /activate ve /verify artık gerekli değildir. POLAR_ACCESS_TOKEN ve POLAR_ORGANIZATION_ID değişkenlerini kaldırın. Yalnız bu uygulamaya ait eski API anahtarını Polar üzerinden iptal edin. Başka uygulamalarla paylaşılan anahtarları ve müşteri kayıtlarını silmeyin.
7. /health ve /version yanıtlarını, imza denetimini ve gerçek indirme bağlantısını kontrol edin. Yeni sürümün çevrimdışı çalışmasını ve iptal edilen indirmeden sonra yeniden denemeyi doğrulayın.

## Sonraki sürümler

Sürümü zerotouch/version.py, packaging/build_release.py, installer.iss ve server/worker.js dosyalarında eşleştirin. Yeni paket için sürüm etiketini, indirme adresini, notları, boyutu ve özeti birlikte güncelleyin. Bildirimin imzalanan içeriği zerotouch-update-v1 biçimindedir. İstemci imzayı, hedef sürümü, izin verilen indirme yolunu, boyutu ve dosya özetini denetler. Yükleme kullanıcı onayı gerektirir.
