# ZeroTouch 1.3.0

ZeroTouch artık Apache-2.0 ile açık kaynaklıdır. Tek ve çift elle kontrol, özel jestler, uygulama profilleri, hızlı işlem tekerleği ve sanal klavye hesap gerektirmeden çalışır. Mevcut yerel ayarlar ve kalibrasyon profilleri korunur.

ZeroTouch is now open source under Apache-2.0. One- and two-hand controls, custom gestures, app profiles, quick actions and the on-screen keyboard are available to everyone. Local settings and calibration profiles are preserved.

## Windows x64 paketi

Python 3.12 x64, Inno Setup 7 gerekir. Temiz bir proje kopyasında PowerShell üzerinden çalıştırın.

~~~powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
~~~

- Kurulum dosyası [release/ZeroTouch_Setup.exe] ve özeti [release/SHA256SUMS.txt] yerel olarak üretilir. Betik otomatik yayın yapmaz.
- Uygulama, PyInstaller bağımsız dağıtımı olarak paketlenir. Hedef bilgisayarda Python kurulumu gerekmez.
- LICENSE, NOTICE ve THIRD_PARTY_NOTICES paketle birlikte dağıtılır. Eklenen model ve görsellerin kaynaklarını, dağıtım izinlerini ve üçüncü taraf bildirimlerini yayımdan önce kontrol edin.
- Güncelleme bildiriminin imzası Windows Authenticode imzasından bağımsızdır. Derleme betiği Authenticode imzası eklemez.
- Temiz kurulum ve önceki sürümden yükseltme sırasında ayarları, tek ve çift el geçişini, Deneme modunu, Esc ile duraklatmayı ve tepsiden çıkışı kontrol edin.

[Güncelleme yayımlama](UPDATE_PUBLISHING.md)
