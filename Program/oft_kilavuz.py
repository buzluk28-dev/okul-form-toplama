# -*- coding: utf-8 -*-
"""Okul Form Toplama - Kullanım Kılavuzu (program içinde F1 ile açılır)."""

KILAVUZ = [
    ("1. Program ne işe yarar?", """\
Okul Form Toplama, rehber öğretmenin sınıf öğretmenlerinden form toplama işini kolaylaştırır:

- ÖRGM form haritasındaki formlar programın form kütüphanesinde hazır durur. Her formu açabilir, düzenleyebilir, yazdırabilir, silebilir ve öğretmenlere WhatsApp'tan gönderebilirsiniz.
- Bir formu toplamaya başladığınızda program hangi şubenin teslim ettiğini, hangisinin etmediğini takip eder.
- Teslim etmeyen öğretmenlere tek tuşla, adlarına ve şubelerine göre hazırlanmış WhatsApp hatırlatması gönderilir.
- Risk haritasında kâğıtla gelen bilgileri programa girersiniz; program hataları giriş sırasında yakalar ve RAM'e gönderilecek okul risk haritası dosyasını hazırlar.
- Bütün bilgiler kendiliğinden yedeklenir.

Bilgileriniz yalnızca bu bilgisayarda (ve seçtiğiniz yedek yerinde) saklanır, internete gönderilmez.
"""),
    ("2. İlk kurulum (bir kez yapılır)", """\
1) Okul Bilgileri sayfasında okulun adını, ilçeyi, adınızı, toplam öğrenci ve öğretmen sayısını yazıp "Okul bilgilerini kaydet" düğmesine basın.

2) Öğretmenleri ekleyin. İki yol vardır:
   - "Ekle" düğmesiyle tek tek: ad soyad ve cep telefonu.
   - "Excel'den al" ile toplu: Excel dosyasının ilk satırında "Ad Soyad" ve "Telefon" başlıkları olmalıdır. Hazır bir örnek için "Örnek Excel" düğmesine basın.

3) Şubeleri ekleyin: şube adı (ör. 5/A), mevcut ve sınıf öğretmeni. Excel'den alırken ilk satırda "Şube", "Mevcut" ve "Sınıf Öğretmeni" başlıkları olmalıdır. Sınıf öğretmeninin adı öğretmen listesindeki adla aynı yazılırsa program eşleştirir.

4) Yedekleme sayfasında "İkinci yedek yerini seç" düğmesiyle flash bellek, başka bir disk ya da OneDrive / Google Drive klasörü seçin. Bu adım bilgisayar bozulduğunda verilerinizi kurtarır.

5) Form Kütüphanesi sayfasında "ÖRGM formlarını indir" düğmesine basın (internet gerekir).
"""),
    ("3. Form kütüphanesi", """\
Kütüphanede ÖRGM form haritasındaki okul formları ve sizin yüklediğiniz formlar bulunur. Listeden bir form seçip şu düğmeleri kullanın:

- Aç / Düzenle: Form kendi programında açılır (Word, Excel ya da PDF okuyucu). Word ve Excel formlarında değişiklik yapıp kaydederseniz kütüphanedeki form da değişmiş olur. PDF formlar düzenlenemez, yalnızca yazdırılır. Bir PDF formu değiştirmek istiyorsanız Word sürümünü hazırlayıp "Dosyasını değiştir" ile yükleyin.
- Yazdır: Kopya sayısını seçersiniz. PDF formlarda "Her şube için ayrı çıktı" seçilirse her sayfanın sağ üstüne şube ve sınıf öğretmeninin adı basılır.
- WhatsApp'tan gönder: Form, seçtiğiniz öğretmenlere dosya olarak gönderilir.
- Dosyasını değiştir: Formun yeni sürümü elinizdeyse (ör. WhatsApp grubundan gelen güncel form) eski dosyanın yerine koyar. Eski dosya silinmez, "Silinen Formlar" klasöründe saklanır.
- Sil: Form kütüphaneden kaldırılır ama hemen yok edilmez. Göster kutusundan "Silinen formlar" seçilerek geri alınabilir.
- Yeni form yükle: Bilgisayarınızdaki herhangi bir Word, Excel ya da PDF dosyasını kütüphaneye ekler.
- ÖRGM formlarını indir: Programdaki form haritası listesinden yeni ya da değişmiş formları gösterir; seçtiklerinizi indirir.
- Formlar güncel mi?: Program ÖRGM sitesindeki güncel form haritasını ve kütüphanenizdeki her ÖRGM formunun dosyasını denetler. Form haritası yenilenmişse, bir formun yeni hâli yayımlanmışsa ya da bir form kaldırılmışsa listeler ve tek tıkla günceller. Bu denetimi program her gün kendiliğinden de yapar ve yalnızca bir değişiklik olduğunda haber verir. Değişen formla süren bir toplamanız varsa onu da söyler.
- Form haritasından güncelle: Elinizde ÖRGM'nin form haritası PDF'i varsa bu düğmeyle programa gösterebilirsiniz (internet yoksa işe yarar).

Kodu b ile biten formlar yalnızca RAM'larda kullanıldığı için listede gösterilmez.
"""),
    ("4. Form toplama ve teslim takibi", """\
1) Form Toplama sayfasında "Yeni toplama" düğmesine basın. Formu, son teslim tarihini ve formu verecek şubeleri seçin.
2) Formu öğretmenlere ulaştırın:
   - Kâğıtla: "Şube formlarını yazdır" her şube için ayrı çıktı alır.
   - WhatsApp ile: "Formu WhatsApp'tan gönder" formu dosya olarak öğretmenlere gönderir.
   - Risk haritasında bilgisayar kullanan öğretmenler için "Excel şablonlarını oluştur" her şubeye kilitli, yalnızca sayı kabul eden bir Excel dosyası hazırlar.
3) Formlar geldikçe:
   - Kâğıtla gelen form için şubeyi seçip "Teslim alındı" düğmesine (ya da Boşluk tuşuna) basın.
   - WhatsApp ya da e-postayla gelen dosyaları bilgisayarınıza indirin ve "Gelen dosyaları al" düğmesine basın. Program İndirilenler klasörünü tarar. Programın hazırladığı Excel dosyalarını adı değişmiş olsa bile tanır; diğer dosyaların hangi şubeye ait olduğunu siz seçersiniz.
4) Liste renkleri: yeşil teslim edildi, sarı bekliyor, kırmızı son tarihi geçti.
"""),
    ("5. Hatırlatma ve WhatsApp", """\
Bilgisayarınızda WhatsApp masaüstü uygulaması kurulu ve oturumu açık olmalıdır. (Microsoft Store'dan "WhatsApp" uygulamasını kurup telefonunuzdaki WhatsApp ile QR kodunu okutarak oturum açabilirsiniz.)

"Hatırlatma gönder" düğmesi teslim etmeyen şubelerin öğretmenlerini seçili olarak getirir. İsterseniz kişileri değiştirebilir, mesaj metnini düzenleyebilirsiniz. Mesajda şu ifadeler kendiliğinden doldurulur:
  {ad} öğretmenin adı, {sube} şube, {form} formun adı, {son_tarih} son teslim tarihi, {okul} okulun adı, {rehber} sizin adınız.

Gönderim sırasında:
- Fareye ve klavyeye dokunmayın; program WhatsApp penceresini kendisi kullanır.
- Durdurmak için "Durdur" düğmesine basın ya da fareyi ekranın sol üst köşesine götürün.
- Mesajlar arasında birkaç saniye beklenir. Çok sayıda mesajı art arda göndermek WhatsApp hesabının kısıtlanmasına yol açabileceği için bekleme süresini çok kısaltmayın.
"""),
    ("6. Gönderim raporu", """\
Her gönderimin sonucu kaydedilir. Gönderim bitince kaç mesajın gittiği ve kimlere gidemediği bir özet penceresinde gösterilir.

Gönderim Geçmişi sayfasında bütün gönderimleri öğretmene, mesaj türüne ve sonuca göre süzebilir, bir satırı seçerek gönderilen mesajın tam metnini görebilirsiniz.

"Raporu Excel'de aç" düğmesi bütün gönderimleri içeren Excel raporunu açar. Raporda tarih ve saat, öğretmen, telefon, şube, form, mesaj türü, mesaj metni, dosya, durum, sonuç ve açıklama sütunları bulunur. Eski kayıtlar silinmez.

Sonuç türleri:
- Gönderildi ve doğrulandı
- Gönderildi ama doğrulanamadı: WhatsApp'ta kontrol edin
- Mesaj gitti, dosya gönderilemedi
- Gönderilemedi: açıklamada nedeni yazar (ör. numara WhatsApp'ta kayıtlı değil)
- Atlandı: öğretmenin telefonu yok ya da hatalı
Not: WhatsApp'ta dosyanın gittiği program tarafından doğrulanamaz.
"""),
    ("7. Risk haritası", """\
1) "Yeni toplama" ile "Sınıf Risk Haritası (veri girişli)" formunu seçin.
2) "Şube formlarını yazdır" ile her şube için numaralı risk haritası formu yazdırın ve sınıf öğretmenlerine verin.
3) Kâğıtlar geldikçe "Veri gir" düğmesine basın:
   - Alanlar kâğıttaki sırayla ve aynı numaralarla gelir.
   - Sayıyı yazıp Enter'a basınca sonraki alana geçilir. Boş bırakılan alan 0 sayılır.
   - Harf yazılırsa ya da sayı şube mevcudundan büyükse program hemen uyarır ve imleç o alanda kalır.
   - Son alanda Enter'a basınca girilen değerlerin özeti gösterilir; kâğıtla karşılaştırıp onaylayın. Şube kaydedilir ve sıradaki şube açılır.
   - Girişi yarıda bırakabilirsiniz; kaydedilen şubeler kaybolmaz.
4) Bütün şubeler girilince "RAM'e gönderilecek dosyayı oluştur" düğmesine basın. Program dosyayı nereye kaydedeceğinizi sorar (varsayılan Masaüstü) ve ÖRGM okul risk haritası düzeninde Excel dosyası hazırlar: üstte okul adı, ilçe, toplam öğrenci ve öğretmen sayısı; altında her şube bir satır; en altta toplamlar. Bilgileri girilmemiş şube varsa program uyarır.
5) Açılan pencerede "RAM'e e-postayla gönder" düğmesine basın. Bilgisayarınızda Outlook varsa e-posta alıcı, konu, metin ve dosya ekli olarak hazırlanır; kontrol edip Gönder'e basmanız yeterlidir. RAM'in e-posta adresi Okul Bilgileri sayfasına bir kez yazılır. Outlook yoksa program dosyanın bulunduğu klasörü açar ve RAM'in adresini panoya kopyalar; kendi e-posta hesabınızdan dosyayı ekleyip gönderirsiniz.
"""),
    ("8. RİBA (Rehberlik İhtiyacı Belirleme Anketi)", """\
RİBA'da ÖRGM'nin resmi Excel çizelgeleri kullanılır. Form Kütüphanesi'ne dört kademenin "RİBA ... Sınıf Sonuç Çizelgesi" ve "RİBA ... Okul Sonuç Çizelgesi" dosyalarını ÖRGM form haritasından indirebilirsiniz. Kütüphanede ayrıca "Örnek (dolu)" adıyla her kademe için doldurulmuş birer örnek bulunur; uydurma isimler içerir, öğretmenlere nasıl doldurulacağını göstermek için kullanabilirsiniz.

Yönergeye göre kim neyi girer:
- Öğrenci yanıtlarını sınıf rehber öğretmeni, veli ve öğretmen yanıtlarını okulun rehber öğretmeni çizelgeye girer. Okul öncesinde bütün yanıtları rehber öğretmen girer.
- Anketler öğrenci, veli ve öğretmenlerin yüzde 30'una uygulanır. İlkokulda öğrenci anketi yalnız 3. ve 4. sınıflara uygulanır.
- Her madde için yalnızca bir seçeneğe 1 verilir; A ve B'nin ikisine birden 1 vermek hatalıdır.

Programda adımlar:
1) Form Toplama sayfasında "Yeni toplama" ile kademenize uygun "RİBA ... Sınıf Sonuç Çizelgesi" formunu seçin ve şubeleri işaretleyin.
2) "Formu WhatsApp'tan gönder" ile çizelgeyi sınıf rehber öğretmenlerine gönderin. Dosya adını şube adıyla kaydetmelerini isteyin (ör. 4-A RİBA.xlsx); program şubeyi dosya adından tanır.
3) Gelen dosyaları "Gelen dosyaları al" ile alın. Veli ve öğretmen yanıtlarını siz girdikten sonra dosyayı kaydedin.
4) "RAM'e gönderilecek dosyayı oluştur" düğmesine basın. Program her sınıf çizelgesini okur ve denetler: boş sayfa, hatalı giriş, hesaplanamayan ASP gibi sorunları tek tek söyler. Sorunlu sınıflar okul sonucuna katılmaz.
5) Program en yüksek puanlı hedefleri gösterir ve okulun özel hedeflerini sorar. Yönergeye göre özel hedefleri siz belirlersiniz: en yüksek puanı alan hedefler ile yıl içindeki gözlem ve görüşme sonuçlarını birlikte değerlendirin. Yazdıklarınız çizelgenin Yönerge sayfasındaki "OKULUN ÖZEL HEDEFLERİ" tablosuna işlenir.
6) Program resmi Okul Sonuç Çizelgesi'ni doldurur: her sınıfın ASP değerleri SINIFLAR başlığı altına sırayla, değer olarak yazılır; sütun başlığında şube adı görünür. Ortalama ve sıra çizelgenin kendi formülleriyle hesaplanır.
7) "RAM'e e-postayla gönder" düğmesi Outlook'ta dosya ekli bir e-posta hazırlar; kontrol edip Gönder'e basarsınız. Gönderim, gönderim raporuna yazılır.

Google Forms ile toplamak isterseniz (ayrıntılı açıklama Dosya menüsündeki "RİBA Google Form şablonları" penceresinde de var):
1) Dosya menüsündeki "RİBA Google Form şablonları" penceresinden kademenize uygun öğrenci, veli ve öğretmen şablonlarını seçip "Kopyasını oluştur" deyin. Şablonlar resmi RİBA formlarıyla birebir aynıdır; her formun başında sınıf/şube sorusu vardır. Kopyanın başlığına okul adını ekleyebilirsiniz ama soru başlıklarını ve seçenekleri değiştirmeyin.
2) Form bağlantılarını öğrencilere, velilere ve öğretmenlere gönderin. Herkes kendi telefonundan ya da bilgisayarından, Google hesabı olmadan doldurabilir. Öğretmen formu her sınıf için ayrı doldurulur.
3) Yanıtlar toplanınca Google Formlar'da her formun Yanıtlar sekmesinden yanıtları CSV olarak indirin.
4) Dosya menüsündeki "RİBA: Google Forms yanıtlarını al" ile indirdiğiniz dosyaların hepsini birlikte seçin. Program hangi formun hangi kademe ve gruba ait olduğunu kendisi anlar; şube yazımlarını (9a, 9/A, 9.sınıf A şubesi) tek biçime getirir; çift gönderimleri ayıklar; her şubede kaç yanıt geldiğini ve öğrenci ile velide yüzde 30'a ulaşılıp ulaşılmadığını gösterir.
5) Program her şube için resmi RİBA sınıf sonuç çizelgesini doldurur (Çıktılar klasöründe) ve isterseniz hemen okul sonuç çizelgesini hazırlar.

Toplama yapmadan da kullanabilirsiniz: Dosya menüsündeki "RİBA okul sonuç çizelgesi oluştur (dosyaları seçerek)" ile sınıf çizelgelerini kendiniz seçersiniz. Farklı kademelerin dosyalarını birlikte seçerseniz her kademe için ayrı okul çizelgesi hazırlanır."""),
    ("9. Yedekleme", """\
Program kendiliğinden yedek alır: her kapatıldığında, açık kaldığı her gün bir kez ve geri yükleme gibi büyük işlemlerden önce.

Yedekler iki yerde tutulur: programın klasöründeki "Yedekler" klasörü ve sizin seçtiğiniz ikinci yer (flash bellek, başka disk ya da OneDrive / Google Drive klasörü). İkinci yere birkaç gündür yedek yazılamazsa program açılışta uyarır.

Son 30 günün yedekleri ve daha eski her ayın bir yedeği saklanır.

Yedekleme sayfasındaki düğmeler:
- Şimdi yedekle
- İkinci yedek yerini seç
- Şifre koy / kaldır: Yedekler isterseniz şifrelenir. Şifre zorunlu değildir. Şifreyi unutursanız şifreli yedek açılamaz; şifreyi güvenli bir yere not edin.
- Yedekten geri yükle: Yedekler tarihleriyle listelenir. Geri yüklemeden önce mevcut durumun da yedeği alınır.
- Başka bilgisayara taşı: Bütün bilgileri tek dosyaya kaydeder. Yeni bilgisayarda programı açıp "Yedekten geri yükle" ile bu dosyayı seçin.

Öğrenci bilgilerinin korunması rehber öğretmenin sorumluluğundadır.
"""),
    ("10. Sık sorulan sorular", """\
Dosyalarım nerede?
  Hepsi programın (OkulFormToplama.exe) bulunduğu klasörde. Programı kendi klasörüne koyup oradan açmanız önerilir:
  - Çıktılar: RAM'e gönderilecek dosyalar, yazdırılan şube formları, Excel şablonları
  - Gönderim Raporları: kime, ne zaman, hangi mesajın gönderildiğini gösteren Excel raporu
  - Veriler: programın bilgileri, form kütüphanesi ve öğretmenlerden gelen dosyalar
  - Yedekler: otomatik yedekler
  Yardım menüsündeki "Programın klasörünü aç" bu klasörü açar.

Exe dosyasını başka bir yere taşıdım.
  Program açılışta bilgilerinizin eski klasörde olduğunu fark eder ve sorar: bilgileri yeni yere taşıyabilir, eski klasörle devam edebilir ya da boş başlayabilirsiniz.

Program açılmıyor ya da hata veriyor.
  Programın klasöründeki "Veriler\\log.txt" dosyası hatanın ayrıntısını içerir. Yardım menüsünden "Hata kayıtlarını aç" ile açabilirsiniz.

WhatsApp mesajı gitmedi.
  WhatsApp masaüstü uygulamasının açık ve oturumunun açık olduğunu, öğretmenin numarasının doğru yazıldığını kontrol edin. Gönderim Geçmişi'nde açıklama sütunu nedeni gösterir.

Yazdır düğmesi yazıcıya göndermedi.
  Bazı bilgisayarlarda dosyalar doğrudan yazıcıya gönderilemez. Bu durumda dosya açılır; açılan pencerede yazdırma komutunu kullanın.

Bilgisayarım değişti.
  Eski bilgisayarda "Başka bilgisayara taşı" ile dosya oluşturun ya da ikinci yedek yerindeki son yedeği kullanın. Yeni bilgisayarda programı açıp "Yedekten geri yükle" ile bu dosyayı seçin.

Klavye kısayolları
  F1 Kullanım kılavuzu, F5 Sayfayı yenile, Boşluk (teslim listesinde) Teslim alındı / geri al, Enter (form listesinde) Formu aç, Delete (form listesinde) Formu sil.
"""),
]


def kilavuz_metni():
    return "\n\n".join("%s\n%s\n%s" % (b, "=" * len(b), m) for b, m in KILAVUZ)


RIBA_GOOGLE_ACIKLAMA = """\
RİBA'YI GOOGLE FORMLARLA UYGULAMA

Resmi RİBA formlarının Google Form şablonları hazırdır. Şablonlar Bakanlığın formlarıyla birebir aynıdır: maddeler, A ve B ifadeleri ve sıraları değiştirilmemiştir. Her formun başında sınıf/şube sorusu vardır; addan, e-postadan ya da cinsiyetten soru yoktur.

1) ŞABLONUN KOPYASINI ALIN
Bu penceredeki listeden kademenize uygun formu (öğrenci, veli, öğretmen) seçip "Kopyasını oluştur" düğmesine basın. Tarayıcıda Google hesabınızla "Kopya oluştur" deyin. Form artık sizin hesabınızdadır; yanıtlar yalnızca sizin formunuza gelir, başka kimse göremez.
- Form başlığına okul adınızı ekleyebilirsiniz.
- Soru başlıklarını (Soru 1, Soru 2...) ve seçenekleri DEĞİŞTİRMEYİN. Program yanıtları bunlardan tanır.

2) FORMU GÖNDERİN
Formunuzda sağ üstteki "Gönder" düğmesinden bağlantıyı kopyalayıp öğrencilere, velilere ve öğretmenlere iletin (WhatsApp, e-posta, okul sitesi...).
- Herkes bağlantıyı kendi telefonundan ya da bilgisayarından, istediği zaman doldurabilir. Google hesabı gerekmez.
- İsterseniz öğrenciler bilişim sınıfında aynı bilgisayardan art arda da doldurabilir; her yanıttan sonra "Başka bir yanıt gönder" bağlantısı çıkar.
- Öğrenci ve veli formunu her şubede en az yüzde 30'a uygulayın. İlkokulda öğrenci formu yalnız 3. ve 4. sınıflara uygulanır.
- Öğretmenler formu derse girdikleri her sınıf için ayrı doldurur.

3) YANITLARI İNDİRİN
Yanıtlar toplanınca her formun "Yanıtlar" sekmesinde üç nokta menüsünden "Yanıtları indir (.csv)" deyin. Dosyalar bilgisayarınızın İndirilenler klasörüne iner.

4) PROGRAMA VERİN
Dosya menüsünden "RİBA: Google Forms yanıtlarını al" deyin ve indirdiğiniz dosyaların hepsini birlikte seçin. Program:
- hangi dosyanın öğrenci, veli ya da öğretmen formu olduğunu kendisi anlar,
- yanlış yazılmış şubeleri (9a, 9/A, 9.sınıf A şubesi gibi) düzeltir, iki kez gönderilen yanıtları ayıklar,
- her şubede kaç yanıt geldiğini ve yüzde 30'a ulaşılıp ulaşılmadığını gösterir,
- her şube için resmi RİBA Sınıf Sonuç Çizelgesini doldurur (Çıktılar klasörüne).

5) RAM'E GÖNDERİN
Program ardından RİBA Okul Sonuç Çizelgesini hazırlar. En yüksek puanlı hedefleri görüp okulunuzun özel hedeflerini yazarsınız. "RAM'e e-postayla gönder" düğmesi dosya ekli e-postayı hazırlar; kontrol edip gönderirsiniz.

Kâğıtla uygulayanlar da sınıf çizelgelerini teslim aldıktan sonra Form Toplama sayfasından ya da Dosya menüsündeki "RİBA okul sonuç çizelgesi oluştur (dosyaları seçerek)" ile okul sonuç çizelgesini aynı şekilde hazırlayabilir."""


# Sürüm notları: en yeni en üstte. Program yeni bir sürümle ilk kez açıldığında, kullanıcının
# önceki sürümünden sonraki bütün notlar gösterilir. GitHub'daki sürüm açıklaması da buradan üretilir.
YENILIKLER = [
    ("1.3.2", "05.12.2026", [
        "Program ÖRGM'deki formların güncelliğini her gün kendiliğinden denetliyor: form haritası yenilenirse, "
        "bir formun yeni hâli yayımlanırsa ya da bir form kaldırılırsa haber verir ve tek tıkla günceller. "
        "Form Kütüphanesi'ndeki 'Formlar güncel mi?' düğmesiyle istediğiniz zaman da denetleyebilirsiniz.",
        "Değişen bir formla süren bir toplama varsa program bunu da söyler; formun yeni hâlini öğretmenlere "
        "gönderebilirsiniz. Eski hâller Silinen Formlar'da saklanır.",
        "'ÖRGM formlarını indir' listesi artık ÖRGM'nin en son form haritasını gösteriyor.",
    ]),
    ("1.3.1", "05.12.2026", [
        "Güncelleme sırasında indirilen dosyanın doğrulanmasındaki bir hata düzeltildi.",
    ]),
    ("1.3.0", "05.12.2026", [
        "Program artık kendi kendini güncelliyor: yeni sürüm çıkınca açılışta haber verir, tek tıkla güncellenir. "
        "Yardım menüsünde 'Güncellemeleri denetle' de var. Bilgileriniz ve yedekleriniz olduğu gibi kalır.",
        "Güncellemeden sonra programın ilk açılışında bu 'Yenilikler' penceresi çıkar; Yardım menüsünden de açılır.",
        "RİBA: Google Formlar ile uygulama. Resmi 11 RİBA formunun Google Form şablonları hazır "
        "(Dosya > RİBA Google Form şablonları). Yanıt dosyaları 'RİBA: Google Forms yanıtlarını al' ile okunur; "
        "her şube için resmi sınıf sonuç çizelgesi kendiliğinden doldurulur.",
        "RİBA okul sonuç çizelgesi: sınıf çizelgeleri denetlenir (boş sayfa, hatalı giriş), okulun özel hedefleri "
        "sorulur, resmi okul çizelgesi doldurulur ve RAM'e e-postayla gönderilebilir.",
        "Form haritasındaki okul formlarının hepsi indirilebiliyor; RİBA sınıf ve okul sonuç çizelgeleri eklendi.",
        "Form kütüphanesinde dört kademe için doldurulmuş örnek RİBA çizelgeleri var.",
        "Gelen dosyalarda şube adı dosya adından tanınıyor; aynı dosyanın adı tekrar tekrar uzamıyor.",
    ]),
]


def yenilikler_metni(onceki_surum=None):
    """onceki_surum'dan sonraki sürümlerin notları (None ise hepsi)."""
    import re as _re

    def sayi(m):
        p = [int(x) for x in _re.findall(r"\d+", m)[:3]]
        return tuple(p + [0] * (3 - len(p)))
    satirlar = []
    try:
        from oft_cekirdek import SURUM as _simdiki
    except Exception:
        _simdiki = "999"
    for surum, tarih, maddeler in YENILIKLER:
        if onceki_surum and sayi(surum) <= sayi(onceki_surum):
            continue
        if sayi(surum) > sayi(_simdiki):  # henüz yayımlanmamış sürümün notları gösterilmez
            continue
        satirlar.append("SÜRÜM %s (%s)" % (surum, tarih))
        satirlar.extend("- " + m for m in maddeler)
        satirlar.append("")
    return "\n".join(satirlar).strip()
