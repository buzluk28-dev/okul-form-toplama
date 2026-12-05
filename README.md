# Okul Form Toplama

Okul rehber öğretmenleri için form toplama, teslim takibi, WhatsApp hatırlatma, risk haritası ve RİBA programı.
Çubuk Rehberlik ve Araştırma Merkezi tarafından hazırlanmıştır.

## İndirme

**[Son sürümü indirin (OkulFormToplama.exe)](https://github.com/buzluk28-dev/okul-form-toplama/releases/latest)**

1. Sayfadaki `OkulFormToplama.exe` dosyasını indirin.
2. Masaüstünde ya da Belgeler'de "Okul Form Toplama" adlı bir klasör açıp exe'yi oraya koyun.
   Programın bütün bilgileri bu klasörde oluşur (Veriler, Çıktılar, Gönderim Raporları, Yedekler).
3. Exe'ye çift tıklayın. Windows "bilgisayarınızı korudu" uyarısı verirse "Ek bilgi" ve "Yine de çalıştır"ı seçin.

Python ya da başka bir şey kurmanız gerekmez.

## Güncelleme

Program yeni sürüm çıkınca açılışta haber verir ve tek tıkla kendini günceller
(Yardım > Güncellemeleri denetle). Bilgileriniz ve yedekleriniz olduğu gibi kalır.
Güncellemeden sonraki ilk açılışta yenilikler gösterilir.

## Neler yapar?

- ÖRGM form haritasındaki formların kütüphanesi: indirme, düzenleme, yazdırma.
- Öğretmenlerden form toplama ve şube şube teslim takibi.
- WhatsApp ile hatırlatma ve form gönderme; gönderim raporu.
- Risk haritası: veri girişi, denetim, RAM'e gönderilecek okul risk haritası.
- RİBA: resmi sınıf ve okul sonuç çizelgeleri, Google Form şablonları ve Google Forms yanıtlarının okunması.
- Otomatik yedekleme.

Kullanım kılavuzu program içinde F1 tuşuyla açılır.

## Geliştirenler için

- `Program/` programın kaynak kodu (Python, wxPython).
- `veri/guncel_veri.json` exe değiştirmeden programlara giden küçük güncellemeler (RİBA Google Form bağlantıları vb.).
- `google/` RİBA Google Form şablonlarını oluşturan Google Apps Script.
- Yeni sürüm: `Program/oft_cekirdek.py` içindeki `SURUM` ve `Program/oft_kilavuz.py` içindeki `YENILIKLER`
  güncellenip main dalına gönderilir; GitHub Actions exe'yi oluşturup "vSURUM" sürümünü yayımlar.

İletişim: Mustafa Buzluk, Rehber Öğretmen, Çubuk RAM — buzluk28@gmail.com
