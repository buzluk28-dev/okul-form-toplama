# Rehberlik İş Takip

Okul rehber öğretmenleri için iş takibi programı: form, plan ve rapor toplama, etkinlik uygulama takibi,
yıllık rehberlik planından iş takvimi, yaklaşan işlerin hatırlatılması, WhatsApp ile öğretmenlere duyuru ve
hatırlatma, risk haritası ve RİBA. (1.4.0 sürümünden önceki adı: Okul Form Toplama.)
Mustafa Buzluk (rehber öğretmen) tarafından kişisel olarak geliştirilmektedir. Program şu an test aşamasındadır.

## İndirme

**[Son sürümü indirin (RehberlikIsTakip.exe)](https://github.com/buzluk28-dev/okul-form-toplama/releases/latest)**

1. Sayfadaki `RehberlikIsTakip.exe` dosyasını indirin.
2. Masaüstünde ya da Belgeler'de "Rehberlik İş Takip" adlı bir klasör açıp exe'yi oraya koyun.
   Programın bütün bilgileri bu klasörde oluşur (Veriler, Çıktılar, Gönderim Raporları, Yedekler).
3. Exe'ye çift tıklayın. Windows "bilgisayarınızı korudu" uyarısı verirse "Ek bilgi" ve "Yine de çalıştır"ı seçin.

Python ya da başka bir şey kurmanız gerekmez. WhatsApp ile mesaj göndermek için bilgisayarda WhatsApp masaüstü
uygulaması kurulu ve oturumu açık olmalıdır.

## Güncelleme

Program yeni sürüm çıkınca haber verir ve tek tıkla kendini günceller (Yardım > Güncellemeleri denetle).
Bilgileriniz ve yedekleriniz olduğu gibi kalır. Güncellemeden sonraki ilk açılışta yenilikler gösterilir.

## Neler yapar?

- Yaklaşan İşler: RAM takvimi, okulun yıllık rehberlik planından gelen çalışmalar, kendi eklediğiniz işler ve
  süren işler tek listede, tarih sırasıyla.
- Yıllık planı yükle: e-Rehberlik'ten indirilen ya da Yıllık Çerçeve Plan şablonuyla hazırlanan Excel planı takvime aktarır.
- Hatırlatmalar: yaklaşan işler Windows bildirimiyle (isteğe bağlı WhatsApp ile) hatırlatılır; program Windows
  açılınca bildirim alanında başlar.
- İş Takibi: form toplama, plan/rapor toplama, etkinlik uygulama takibi; şube şube teslim takibi.
- WhatsApp ile öğretmenlere form, duyuru ve hatırlatma gönderme; gönderim raporu.
- Form kütüphanesi (ÖRGM form haritası), risk haritası, RİBA sonuç çizelgeleri, RAM'e e-postayla gönderim.
- Otomatik yedekleme.

Kullanım kılavuzu program içinde F1 tuşuyla açılır.

## Geliştirenler için

- `Program/` programın kaynak kodu (Python, wxPython). Giriş dosyası `rehberlik_is_takip.py`.
- `veri/guncel_veri.json` exe değiştirmeden programlara giden küçük güncellemeler (RAM takvimi, RİBA Google Form
  bağlantıları vb.). Program her gün bir kez okur.
- `google/` RİBA Google Form şablonlarını oluşturan Google Apps Script.
- Yeni sürüm: `Program/oft_cekirdek.py` içindeki `SURUM` ve `Program/oft_kilavuz.py` içindeki `YENILIKLER`
  güncellenip main dalına gönderilir; GitHub Actions exe'yi oluşturup "vSURUM" sürümünü yayımlar.
