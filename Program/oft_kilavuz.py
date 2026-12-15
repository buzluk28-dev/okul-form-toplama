# -*- coding: utf-8 -*-
"""Rehberlik İş Takip - Kullanım Kılavuzu (program içinde F1 ile açılır)."""

KILAVUZ = [
    ("1. Program ne işe yarar?", """\
Rehberlik İş Takip, rehber öğretmenin sınıf öğretmenlerinden istediği işleri (form, plan, rapor, etkinlik uygulaması) ve yıl içindeki görevlerini takip etmesini kolaylaştırır.

- Yaklaşan İşler sayfası yıl içindeki işleri tarih sırasıyla gösterir: RAM'in programa gönderdiği takvim, sizin eklediğiniz işler ve sürmekte olan işlerin son tarihleri. Tarihi yaklaşan ya da geçen işler renkle belirtilir.
- İş Takibi sayfasında form toplamanın yanında sınıf rehberlik planı, dönem sonu ve yıl sonu faaliyet raporu gibi belgeleri toplayabilir, bir rehberlik etkinliğinin şubelerde uygulanıp uygulanmadığını izleyebilirsiniz.

- ÖRGM form haritasındaki formlar programın form kütüphanesinde hazır durur. Her formu açabilir, düzenleyebilir, yazdırabilir, silebilir, öğretmenlere WhatsApp'tan ya da kişi ve kurumlara e-postayla gönderebilirsiniz.
- Bir iş başlattığınızda program hangi şubenin tamamladığını, hangisinin tamamlamadığını takip eder.
- Tamamlamayan öğretmenlere tek tuşla, adlarına ve şubelerine göre hazırlanmış WhatsApp hatırlatması gönderilir.
- Risk haritasında kâğıtla gelen bilgileri programa girersiniz; program hataları giriş sırasında yakalar ve RAM'e gönderilecek okul risk haritası dosyasını hazırlar.
- Bütün bilgiler kendiliğinden yedeklenir.

Bilgileriniz yalnızca bu bilgisayarda (ve seçtiğiniz yedek yerinde) saklanır, internete gönderilmez.

Program Mustafa Buzluk (rehber öğretmen) tarafından kişisel olarak geliştirilmektedir ve test aşamasındadır. Görüş, öneri ve sorunları Yardım > "Hata ya da eksik bildir" ile iletebilirsiniz.
"""),
    ("2. İlk kurulum (bir kez yapılır)", """\
PROGRAMI BİLGİSAYARA KURMAK
Program Windows 10 ya da Windows 11 gerektirir. Windows 7 ve 8'de açılmaz (WhatsApp'ın bilgisayar uygulaması da bu sürümlerde çalışmaz); kurulum dosyası eski Windows'ta bunu söyleyip kurulum yapmadan kapanır.
Programın sürümler sayfasından (https://github.com/buzluk28-dev/okul-form-toplama/releases) "RehberlikIsTakip_Kurulum.exe" dosyasını indirip çalıştırın. Kurulum yönetici izni istemez; "İleri" ve "Kur" düğmeleriyle biter. Program masaüstüne ve Başlat menüsüne kısayol koyar. Bilgileriniz Belgeler\\Rehberlik İş Takip klasöründe tutulur; programı kaldırsanız bile bu klasör silinmez.
Kurulum istemeyenler için tek dosyalık "RehberlikIsTakip.exe" de vardır; o sürümde bilgiler exe'nin bulunduğu klasörde tutulur. Tek dosyalık sürümü kullanıyorsanız Yardım menüsündeki "Kurulumlu sürüme geç" ile kurulumlu sürüme geçebilirsiniz; bilgileriniz taşınır.
Kurulum dosyası indirilirken ya da açılırken Windows "bilgisayarınızı korudu" derse "Ek bilgi" ve "Yine de çalıştır"ı seçin. Program kişisel olarak geliştirildiği için henüz dijital imzası yoktur.

PROGRAMIN İLK AYARLARI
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
- E-postayla gönder: Form, seçtiğiniz kişi ya da kurumlara (RAM, İlçe Milli Eğitim Müdürlüğü, başka bir okul, bir öğretmen...) Outlook'ta dosya ekli e-posta olarak hazırlanır. Alıcıları bir kez eklersiniz, program hatırlar. Bilgisayarınızdaki herhangi bir dosyayı da Dosya menüsündeki "Bir dosyayı e-postayla gönder" ile aynı şekilde gönderebilirsiniz.
- Dosyasını değiştir: Formun yeni sürümü elinizdeyse (ör. WhatsApp grubundan gelen güncel form) eski dosyanın yerine koyar. Eski dosya silinmez, "Silinen Formlar" klasöründe saklanır.
- Sil: Form kütüphaneden kaldırılır ama hemen yok edilmez. Göster kutusundan "Silinen formlar" seçilerek geri alınabilir.
- Yeni form yükle: Bilgisayarınızdaki herhangi bir Word, Excel ya da PDF dosyasını kütüphaneye ekler.
- ÖRGM formlarını indir: Programdaki form haritası listesinden yeni ya da değişmiş formları gösterir; seçtiklerinizi indirir.
- Formlar güncel mi?: Program ÖRGM sitesindeki güncel form haritasını ve kütüphanenizdeki her ÖRGM formunun dosyasını denetler. Form haritası yenilenmişse, bir formun yeni hâli yayımlanmışsa ya da bir form kaldırılmışsa listeler ve tek tıkla günceller. Bu denetimi program her gün kendiliğinden de yapar ve yalnızca bir değişiklik olduğunda haber verir. Değişen formla süren bir işiniz varsa onu da söyler.
- Form haritasından güncelle: Elinizde ÖRGM'nin form haritası PDF'i varsa bu düğmeyle programa gösterebilirsiniz (internet yoksa işe yarar).

Kodu b ile biten formlar yalnızca RAM'larda kullanıldığı için listede gösterilmez.
"""),
    ("4. İş takibi: form, plan, rapor ve etkinlik", """\
1) İş Takibi sayfasında "Yeni iş" düğmesine basın.
   - Hazır iş: Sınıf Rehberlik Planı, 1. Dönem Sonu ve Yıl Sonu Sınıf Rehberlik Faaliyet Raporu, Sınıf Risk Haritası ya da Sınıf Rehberlik Etkinliği seçerseniz türü, formu ve adı program doldurur. İsterseniz değiştirirsiniz.
   - İşin türü:
     Form toplama: öğretmenlere bir form verilir, doldurulmuş hâli toplanır (RİBA, risk haritası vb.).
     Plan / rapor toplama: sınıf öğretmenlerinin hazırladığı plan ya da raporlar toplanır.
     Etkinlik uygulama takibi: bir rehberlik etkinliğinin şubelerde uygulanıp uygulanmadığı izlenir. İşin adına etkinliğin adını yazın.
     Diğer iş: sınıf öğretmenlerinden beklenen başka bir iş (bilgi, liste, belge vb.).
   - Form isteğe bağlıdır (form toplama dışında). Formu olmayan işler yalnızca mesajla istenir.
   - Son tarihi, isterseniz mesaja eklenecek bir açıklamayı ve işin istendiği şubeleri seçin.
2) İşi öğretmenlere ulaştırın:
   - Kâğıtla: "Şube formlarını yazdır" her şube için ayrı çıktı alır (formu olan işlerde).
   - WhatsApp ile: "Formu WhatsApp'tan gönder" formu dosya olarak gönderir. Formu olmayan işlerde düğmenin adı "İşi WhatsApp'tan duyur" olur ve yalnızca mesaj gider.
   - Risk haritasında bilgisayar kullanan öğretmenler için "Excel şablonlarını oluştur" her şubeye kilitli, yalnızca sayı kabul eden bir Excel dosyası hazırlar.
3) İş tamamlandıkça:
   - Şubeyi seçip "Teslim alındı" düğmesine (ya da Boşluk tuşuna) basın. Etkinlik takibinde düğmenin adı "Uygulandı olarak işaretle", diğer işlerde "Tamamlandı olarak işaretle" olur.
   - WhatsApp ya da e-postayla gelen dosyaları bilgisayarınıza indirin ve "Gelen dosyaları al" düğmesine basın. Program İndirilenler klasörünü tarar. Programın hazırladığı Excel dosyalarını adı değişmiş olsa bile tanır; diğer dosyaların hangi şubeye ait olduğunu siz seçersiniz.
4) Liste renkleri: yeşil tamamlandı, sarı bekliyor, kırmızı son tarihi geçti.
"""),
    ("5. Yaklaşan İşler (takvim)", """\
Program açıldığında ilk bu sayfa görünür. Listede tarih sırasıyla şunlar bulunur:
- RAM'in takvimi: Çubuk RAM'in okullardan beklediği işler programa kendiliğinden gelir (Kaynak sütununda "RAM" yazar). RAM takvimi değiştirirse program güncellemeyle birlikte yeni tarihleri alır.
- Sizin eklediğiniz işler: "Takvime iş ekle" ile veli toplantısı, seminer, komisyon toplantısı gibi kendi işlerinizi ekleyebilirsiniz.
- Yıllık planınız: "Yıllık planı yükle" ile okulunuzun yıllık rehberlik planındaki çalışmalar takvime gelir (Kaynak: "Yıllık plan"). Ayrıntısı aşağıda.
- Süren işler: İş Takibi'nde son tarihi olan ve henüz bütün şubelerin tamamlamadığı işler kendiliğinden listelenir (Kaynak: "İş takibi").

Renkler: kırmızı tarihi geçti, sarı önümüzdeki 14 gün içinde, yeşil tamamlandı. Sayfanın üstünde kaç işin beklediği yazar; program açıldığında aynı bilgi durum çubuğunda da görünür.

Düğmeler:
- Bu iş için takip başlat (Enter): Takvimdeki iş şubelerden istenecek bir işse İş Takibi'nde yeni iş açar; adı ve tarihi takvimden gelir. Takibi başlamış işlerde düğmenin adı "İşe git" olur ve İş Takibi sayfasında o işi açar. Durum sütununda kaç şubenin tamamladığı yazar.
- Tamamlandı / tamamlanmadı: Takvim kaydını tamamlandı olarak işaretler. Tamamlananlar listeden çıkar; "Tamamlananları da göster" kutusuyla yeniden görebilirsiniz.
- Takvime iş ekle, Düzenle / tarihi değiştir, Takvimden kaldır: Her kaydın adını, tarihini ve açıklamasını değiştirebilirsiniz; RAM'den ve yıllık plandan gelenler de dahil. Değiştirdiğiniz tarih korunur: RAM takvimi güncellense ya da planı yeniden yükleseniz de sizin tarihiniz kalır. RAM kaydında Durum sütununda RAM'in tarihi de yazar; düzenleme penceresindeki "RAM'in tarihine dön" ile kayıt yeniden RAM takvimini izler. RAM'den gelen bir kaydı kaldırırsanız yalnızca sizin listenizden gizlenir, bir daha gelmez.
- Göster: Bekleyen bütün işler, önümüzdeki 30 gün ve tarihi geçenler, yalnızca tarihi geçenler, şubelerden istenebilecek işler ya da tamamlananlar dahil hepsi.

YILLIK PLANI YÜKLEME
"Yıllık planı yükle" düğmesi (Dosya menüsünde de var) okulunuzun yıllık rehberlik planını okur. İki biçim okunur:
- e-Rehberlik'ten indirilen Excel plan: tarihler ve sınıflar plandan olduğu gibi alınır.
- Yıllık Çerçeve Plan şablonuyla elle hazırlanan Excel plan (rehber öğretmeni olmayan okullar ya da e-Rehberlik'te plan işleyemeyen okullar): her ayın sayfasındaki "Tarih" sütunu okunur ("02-06.11.2026", "2-13/11/2026", "1 - 11 Ekim 2026" gibi yazımlar tanınır). Tarihi okunamayan çalışma için ayın son günü önerilir.
Taranmış PDF ya da fotoğraf planlar okunamaz; planın Excel hâlini yükleyin.
Yıllık Çerçeve Plan şablonunun dört kademe için (okul öncesi, ilkokul, ortaokul, lise) Çubuk RAM örnekleri Form Kütüphanesi'nde "Yıllık Çerçeve Plan Şablonu" adıyla hazır durur: açıp okulunuza göre düzenleyerek kaydedebilir, sonra bu düğmeyle yükleyebilirsiniz.

PLAN KONTROLÜ
e-Rehberlik'ten indirilen plan yüklenirken önce kontrol edilir. Kontrol, Çubuk RAM'in okul planlarını değerlendirirken kullandığı ölçütlere göre yapılır ve "Yıllık plan kontrolü" penceresinde önce kaç ölçütün karşılandığı, sonra eksikler ve hatalar yazar:
- Hedefler: genel, yerel ve en az iki özel hedef; özel hedeflerin RİBA sonucuna uygunluğu, genel ve yerel hedeflerden farklı olması ve hedef listesinden seçilmesi.
- Her hedef için yeterli öğrenci, öğretmen ve veli çalışması.
- Çalışmaların okul kademesine uygunluğu, bütün öğrencilere ulaşması ve RİBA'nın Mayıs ayında planlanması.
- Zorunlu çalışmalar: RPD Hizmetleri Yürütme Komisyonu, BEP Geliştirme Birimi ve Psikososyal Destek toplantıları, risk haritası, akademik başarı, şiddetin önlenmesi ve bağımlılıkla mücadele çalışmaları.
- Aylık sayfalardaki hedef türünün HEDEFLER sayfasıyla uyuşmaması.
Özel hedeflerin RİBA'ya uygunluğu, RİBA okul sonuç çizelgesini bu programla hazırladıysanız orada seçtiğiniz özel hedeflerle karşılaştırılır; hazırlamadıysanız bu karşılaştırma yapılmaz.
Eksik varsa planı e-Rehberlik'te düzeltip yeniden indirebilir ya da "Takvime aktarmaya devam et" ile sürdürebilirsiniz. "Ayrıntılı raporu aç" bütün ölçütleri gösteren raporu açar; rapor Çıktılar klasörüne kaydedilir. Planı takvime aktarmadan yalnızca kontrol etmek için "Yıllık planı kontrol et" düğmesini (Dosya menüsünde de var) kullanın. Elle hazırlanan çerçeve planlar kontrol edilmez, yalnızca takvime aktarılır. Ölçütler değiştiğinde RAM bunları programın günlük veri güncellemesiyle gönderir; yeni sürüm kurmanız gerekmez. Raporda hangi yılın ölçütlerinin kullanıldığı yazar.

Plan okununca bir önizleme açılır. Her çalışmanın son tarihi, sınıfları ve sınıf öğretmenlerinden istenebilecek bir iş olup olmadığı yazar (örneğin sınıf rehberliği etkinliği, risk haritası, RİBA ya da bir formun uygulanması). Tarihi geçmiş çalışmalar işaretsiz gelir. İstemediklerinizin işaretini kaldırın, gerekirse Enter ile tarihini değiştirin ve "İşaretlileri takvime aktar"a basın. Takvimde tarih olarak çalışmanın son günü yazılır.

Planınız değişirse yeni hâlini yine yükleyin: program aynı çalışmaları ikinci kez eklemez, yalnızca yenileri ve tarihi değişenleri işaretli getirir; eski planda olup yenisinde olmayan çalışmaları takvimden kaldırmayı önerir.

Şubelerden istenebilecek bir çalışmada Enter'a basınca İş Takibi'nde yeni iş açılır: türü, plandaki sınıflara uyan şubeler ve (form kodu yazıyorsa) kütüphanedeki form hazır gelir. Öğretmenlere mesaj ancak siz gönderdiğinizde gider.
"""),
    ("6. Randevular (öğrenci, veli ve öğretmen görüşmeleri)", """\
Randevular sayfasında rehberlik servisinde yapacağınız görüşmelerin randevularını tutarsınız.

Önce öğrenci listesi: "Öğrenci listesi" düğmesinden okulunuzun öğrenci listesini Excel olarak yükleyin (e-Okul çıktısı ya da kendi listeniz). Okul numarası, ad soyad, sınıf, veli adı ve veli telefonu, öğrenci telefonu sütunları okunur; başlıkların yazımı farklı olabilir ("Veli Cep Telefonu" gibi). "Örnek Excel" düğmesi doldurabileceğiniz örnek listeyi verir. Listeyi bütün okul için tek dosyayla ya da sınıf sınıf yükleyebilirsiniz; aynı öğrenci ikinci kez eklenmez. Öğrencileri tek tek de ekleyebilirsiniz. Öğrenci listesi penceresinde de "Sınıf" kutusu vardır: bir sınıf seçince yalnızca o sınıfın öğrencileri ve veli bilgileri görünür, "Ekle" o sınıfa öğrenci ekler. Öğretmenler Okul Bilgileri sayfasındaki öğretmen listesinden gelir.

"Yeni randevu": önce kiminle görüşüleceğini seçin (Öğrenci, Veli, Öğretmen ya da Diğer). Öğrenci ve veli için önce "Sınıf" kutusundan sınıfı seçin (her sınıfın yanında öğrenci sayısı yazar); liste o sınıfın öğrencilerine iner. İsterseniz arama kutusuna adın ya da numaranın bir kısmını yazarak listeyi daraltın ("Bütün sınıflar" seçiliyken sınıf da yazılabilir) ve listeden öğrenciyi seçin. Gün ve saat de listeden seçilir: gün listesinde bugün, yarın ve sonraki hafta içi günler vardır (o gün randevu varsa sayısı yazar; geçmiş bir görüşmeyi kaydetmek için listenin sonunda son iki haftanın günleri bulunur). Saat listesi 10 dakika arayla 08:00-17:30 arasıdır; dolu saatlerin yanında kiminle randevu olduğu yazar. Listede olmayan bir saati kutuya yazabilirsiniz; veli adı ve telefonu kendiliğinden gelir. Listede olmayan öğrenciyi aynı pencereden ekleyebilirsiniz. Tarih, saat, süre, yer ve konuyu girin. Aynı saatte başka randevu varsa program uyarır. "Kaydedince randevu bilgisini WhatsApp ile gönder" işaretliyse mesaj penceresi açılır:
- Öğrenci randevusunda mesaj veliye ve (sınıfın öğretmeni Okul Bilgileri'nde kayıtlıysa) öğrencinin gelmesi için sınıf öğretmenine gider; öğrencinin telefonu varsa ona da gönderebilirsiniz.
- Veli, öğretmen ve diğer randevularda mesaj görüşülecek kişiye gider.
Mesajlara yalnızca tarih, saat ve yer yazılır; konu ve notlar yazılmaz.

Düğmeler:
- "Yarınki randevuları hatırlat": yarın randevusu olan herkese hatırlatma mesajı.
- "Bugün gelmedi: yeniden hatırlat": randevu günü kişi gelmezse yeniden hatırlatır; öğrenci randevusunda öğrenciyi göndermesi için sınıf öğretmenine de yazılır.
- "Ertele": yeni tarih ve saat verir, isterseniz yeni tarihi ilgili kişilere bildirir. Eski tarih notlara yazılır.
- "İptal et": randevuyu iptal eder, isterseniz iptal bilgisini gönderir.
- "Görüşme yapıldı" (isteğe bağlı görüşme notuyla), "Gelmedi" ve "Gelmedi: yeni randevu ver".
- "e-Rehberlik'e işlendi": yapılan görüşmeyi e-Rehberlik'e işleyince basın. "Yapılan görüşmeleri e-Rehberlik'e işleyene kadar hatırlat" işaretliyse işlenmeyen görüşmeler her gün hatırlatılır.
- "Excel'e aktar": bütün randevuları ve görüşme kayıtlarını (randevu defteri) Excel'e yazar.
"Göster" kutusundan bugünkü, bu haftaki, yaklaşan, durumu işaretlenmeyen ya da geçmiş randevuları seçebilirsiniz.

Randevular Yaklaşan İşler'de "Randevu" kaynağıyla görünür; bir gün önce ve randevu günü hatırlatılır. Tarihi geçip durumu işaretlenmeyen randevular da hatırlatılır.

Kişisel veriler: öğrenci, veli bilgileri ve görüşme notları yalnızca bu bilgisayarda ve yedeklerinizde saklanır.
"""),
    ("7. Özel eğitim öğrencileri ve Eğitsel Değerlendirme İsteği Formu", """\
Özel Eğitim sayfası, özel eğitim öğrencilerinizin RAM randevularını ve her randevu için e-Rehberlik'ten RAM'e gönderilmesi gereken Eğitsel Değerlendirme İsteği Formunu takip eder.

Öğrencileri iki yolla ekleyebilirsiniz:
- "RAM listesini yükle (Excel)": RAM'in okulunuza gönderdiği öğrenci listesini seçin. Listedeki bütün bilgiler (okul numarası, ad soyad, sınıf, eğitsel tanı, önerilen özel eğitim, ilçe karar tarihi ve numarası, son inceleme tarihi, tıbbi tanılama, rapor bitiş tarihleri, randevu tarihi ve saati) programa alınır ve listede görünür. Yeni liste geldiğinde yine yükleyin: öğrenciler okul numarasından tanınır, randevusu değişenler güncellenir, aynı öğrenci iki kez eklenmez.
- "Öğrenci ekle": öğrenciyi ve varsa randevusunu elle yazın; diğer bilgileri de girebilirsiniz.

RAM'in listesinde yalnızca Çubuk RAM'de değerlendirmesi yapılan öğrenciler bulunur; nakil gelen ya da başka bir RAM'de değerlendirilen öğrenciler bu listede yoktur. Bunları bulmak için e-Okul'dan okulunuzun özel gereksinimli öğrenci listesini Excel olarak alın ve "Okul listesini yükle ve RAM listesiyle karşılaştır" düğmesine basın (önce RAM listesini yüklemiş olmalısınız). Program iki listeyi okul numarasından ya da ad soyaddan eşleştirir:
- RAM'in listesinde olmayanlar programa eklenir ve "RAM kaydı" sütununda "RAM listesinde yok; RAM'e bildirilmeli" yazar.
- RAM'in listesinde olup okul listesinde olmayanlar için "okul listesinde yok" yazar; okuldan ayrılmış olabilirler, kontrol edip ayrılanları silin.
"RAM'e bildirim listesi" düğmesi RAM listesinde olmayan öğrencilerin listesini Excel olarak hazırlar ve RAM seçili olarak e-posta penceresini açar. Gönderince "bildirildi" işaretlenir. RAM bu öğrencileri sonraki listesine eklerse, liste yüklenince işaret kendiliğinden kalkar. Okul listesindeki T.C. kimlik numarası programa alınmaz.

Süreler sayfanın üstünde ayarlanır: formun RAM'e randevudan kaç gün önce ulaşması gerektiği (varsayılan 2 gün) ve formu hazırlamanız için gereken süre (varsayılan 5 gün). Buna göre randevudan 7 gün önce hatırlatma başlar; formun son günü randevudan 2 gün öncesidir. Bu iş Yaklaşan İşler'de "RAM randevusu" kaynağıyla görünür ve form gönderildi işaretlenene kadar her gün hatırlatılır; randevu günü geçince hatırlatma biter.

Program her öğrenci için randevu dışında üç takip daha yapar (Diğer takipler sütunu):
- Destek eğitimi raporu: rapor bitmeden yeniden inceleme için Eğitsel Değerlendirme İsteği Formunun RAM'e gönderilmesi. Form, rapor bitişinden varsayılan olarak 30 gün önce RAM'de olmalıdır; hatırlatma bundan 5 gün (hazırlık süresi) önce başlar.
- Hastane (sağlık kurulu) raporu: rapor yaklaşık bir ayda çıktığı için bitişten 45 gün önce uyarılırsınız; veliyi en geç bitişten bir ay önce hastaneye başvurması için bilgilendirmeniz hatırlatılır.
- Kademe geçişi: resmi tedbir kararı her kademenin başında alındığı için anasınıfı, 4. ve 8. sınıf öğrencileri için formun gönderilmesi; uyarılar Mayıs ayının başından itibaren gelir, son gün varsayılan olarak 31 Mayıs'tır. (12. sınıfta kademe geçişi yoktur.)
Bu süreler sayfanın üstünden değiştirilebilir.

Formu e-Rehberlik'ten gönderince (ya da veliyi bilgilendirince) öğrenciyi seçip "Form gönderildi / takip tamamlandı" düğmesine basın; öğrencinin birden çok takibi varsa hangisinin tamamlandığını seçersiniz (hatırlatmada "Tamamlandı olarak işaretle" de olur). "Formu aç" düğmeleri form kütüphanesindeki Eğitsel Değerlendirme İsteği Formlarını (yeniden inceleme ve ilk inceleme) açar.

Liste renkleri: sarı form bekleniyor, kırmızı son gün geldi ya da geçti, yeşil form gönderildi.

Kişisel verilerin korunması: Bu liste öğrencilerin tanı ve sağlık bilgilerini içerir; bunlar KVKK'ya göre özel nitelikli kişisel veridir. Program bilgileri yalnızca bu bilgisayarda ve yedeklerinizde saklar, internete göndermez. Bilgileri yalnızca görevinizle ilgili amaçla kullanın; bilgisayarı başkalarıyla paylaşıyorsanız Windows oturumunuzu parolayla koruyun ve Yedekleme sayfasından yedek şifrelemeyi açın. Okuldan ayrılan öğrencileri listeden silin.
"""),
    ("8. Kurul toplantıları ve tutanaklar", """\
Toplantılar sayfası rehber öğretmenin yürüttüğü üç kurulun toplantılarını izler: Rehberlik ve Psikolojik Danışma Hizmetleri Yürütme Komisyonu, BEP Geliştirme Birimi ve Okul Psikososyal Destek Ekibi. Okulunuzda bulunmayan kurulun işaretini sayfanın üstünden kaldırın.

Her kurul yılda üç kez toplanır: birinci dönemin ilk ayı (en geç 30 Eylül), ikinci dönemin ilk ayı (en geç Şubat sonu) ve ders yılının son ayı (en geç 20 Haziran). Program her eğitim yılının toplantılarını kendiliğinden oluşturur; programı kullanmaya başladığınızda süresi geçmiş olan toplantılar takvime girmez ("Dönemi geçti"), yaptıysanız tutanağını yine girebilirsiniz.

Bir kez yapılacak iş: "Kurul üyeleri" düğmesiyle her kurulun üyelerini girin. Öğretmenleri Okul Bilgileri'ndeki öğretmen listesinden seçersiniz; veli, okul-aile birliği temsilcisi gibi üyeleri elle eklersiniz. Görevler yönetmeliğe göre hazır gelir. "Başka kurulun üyelerini kopyala" ile ortak üyeleri tek seferde aktarabilirsiniz. Tutanaktaki imza sırası görev sırasıdır (başkan en üstte).

Her toplantı için:
1. "Toplantıyı planla" (Enter): tarih, saat ve yeri girin. Gündem maddeleri hazır gelir; her satıra bir madde olacak biçimde değiştirebilirsiniz. "Hazır gündemi geri yükle" ilk hali getirir.
2. "Üyelere WhatsApp daveti gönder": her üyeye adıyla tarih, saat, yer ve gündemi içeren mesaj gider (telefonu kayıtlı olanlara). "Davet metnini kopyala" metni öğretmenler grubuna yapıştırmanız için panoya alır. "Çağrı yazısı oluştur (Word)" üyelerin imzalayacağı tebliğ tablolu çağrı yazısını hazırlar.
3. Toplantıdan sonra "Katılanlar, kararlar ve tutanak": katılan üyeleri işaretleyin, her gündem maddesi için görüşülenleri ve kararı yazın. "Bir önceki toplantıda alınan kararlar" maddesi, önceki toplantının kararlarıyla kendiliğinden dolar. Program imza tablolu Word tutanağını hazırlar ve toplantıyı tamamlandı işaretlemeyi önerir.

Belgeler programın Çıktılar > Toplantılar klasörüne kaydedilir ("Belge klasörünü aç"). Okul ve ilçe adı Okul Bilgileri sayfasından alınır.

Toplantılar Yaklaşan İşler'de "Toplantı" kaynağıyla görünür ve bir hafta önce, bir gün önce ve toplantı günü hatırlatılır; tarih belirlenmediyse yapılması gereken son güne göre hatırlatılır. Toplantı tarihi geçip tamamlandı işaretlenmediyse tutanağı yazmanız her gün hatırlatılır. Bu hatırlatmalar Hatırlatma ayarlarından kapatılabilir. "Ek toplantı ekle" olağanüstü toplantılar içindir.

Programda olmayan bir kurul, komisyon ya da ekip için "Kurul ekle" düğmesine basın: kurulun adını, üyelerin görevlerini (her satıra bir görev), yıl içinde hangi dönemlerde toplanacağını ve varsayılan gündemini yazın. Eklediğiniz kurul hazır kurullar gibi çalışır: üyeleri, davetleri, tutanakları ve hatırlatmaları vardır. "Kurulu düzenle" ve "Kurulu sil" yalnızca sizin eklediğiniz kurullar içindir; önce üstteki kurullar listesinden kurulu seçin.
"""),
    ("9. RAM okul ziyaret formu", """\
RAM, okul rehberlik servislerini ziyaret ederken "Okul Rehberlik Servisi Ziyaret Formu"nu (S.İ.6.b) kullanır. Formu ziyaretten önce ya da ziyaret sırasında programla hazırlayabilirsiniz: Okul Bilgileri sayfasındaki "RAM okul ziyaret formu" düğmesi ya da Dosya menüsü.

Form dört sekmedir: Ziyaret ve okul, Rehber öğretmenler, Rehberlik servisi (evet/hayır soruları) ve Sorunlar ve beklentiler.
- "Programdan doldur": okul adını, şube, öğrenci ve öğretmen sayısını Okul Bilgileri'nden; RPD Hizmetleri Yürütme Komisyonu sorusunu Toplantılar sayfasından; plan sorusunu yüklediğiniz yıllık plandan getirir. "Planlanan çalışmalar uygulanabiliyor mu?" sorusu için tarihi gelen plan çalışmalarından kaçının tamamlandığını sayar ve tamamlanmayanları neden olarak önerir. Programın dayanağı her sorunun altında yazar; cevapları değiştirebilirsiniz.
- Sık karşılaşılan sorunlar ve yapılan çalışmalar için "Programın önerilerinden seç": randevulardaki görüşme konuları, RİBA özel hedefleriniz, özel gereksinimli öğrenci sayısı ve tamamlanan plan çalışmaları önerilir.
- Ziyaret tarihini girerseniz ve tarih ileride ise Yaklaşan İşler'e "ziyaret formunu hazırlayın" kaydı eklenir.

"Word belgesi oluştur" formu imza yerleri boş olarak hazırlar. "RAM'a e-postayla gönder" Word belgesini ve RAM'ın kendi programına aktarabileceği veri dosyasını (.json) birlikte gönderir. Dosyalar Çıktılar klasörüne kaydedilir.

Bilgiler kaydedilir. Gelecek yıl yeni form açtığınızda rehber öğretmen bilgileri, oda ve donanım durumu, ihtiyaçlar ve beklentiler hazır gelir; yalnızca değişenleri düzeltirsiniz.
"""),
    ("10. Hatırlatmalar (size yaklaşan işler)", """\
Program yaklaşan işlerinizi size Windows bildirimiyle hatırlatır. Ayarlar: Dosya > Hatırlatma ayarları (ya da bildirim alanındaki simgeye sağ tıklayıp "Hatırlatma ayarları").
- Ne zaman: 2 hafta, 1 hafta, 3 gün, 2 gün, 1 gün önce ve işin günü seçeneklerinden istediklerinizi işaretleyin; günün hangi saatinde hatırlatılacağını seçin. Varsayılan: 3 gün önce ve işin günü, saat 08:30.
- Tarihi geçen işler: isterseniz tamamlandı işaretleyene kadar her gün hatırlatılır (yıllık plandan gelenler bir kez).
- Hangi işler: RAM takvimi, kendi eklediğiniz işler, İş Takibi'ndeki işler, yıllık plandan şubelerden istenebilecek çalışmalar ya da plandaki bütün çalışmalar.

Program Windows açılınca kendiliğinden, pencere açmadan saatin yanındaki bildirim alanında başlar. Pencerenin kapatma düğmesi programı kapatmaz, bildirim alanına gönderir; hatırlatmalar sürer. Programı tamamen kapatmak için simgeye sağ tıklayıp "Çıkış"ı (ya da Dosya > Çıkış) seçin; o zaman hatırlatma yapılamaz. Klavyeyle bildirim alanına Windows+B tuşlarıyla ulaşabilirsiniz.

Bildirim ekranda siz kapatana kadar kalır. "Gördüm" düğmesi hatırlatmayı kapatır; "Hatırlatmaları aç" listeyi açar. Görmediğiniz hatırlatma kaybolmaz: birkaç saatte bir yeniden gösterilir ve program her açıldığında "Hatırlatmalar" penceresi çıkar. Bilgisayar hatırlatma saatinde kapalıysa hatırlatma bilgisayar açılınca gelir. Hatırlatmalar penceresinde "Gördüm", "Hepsini gördüm", "Tamamlandı olarak işaretle" ve "İşe git" düğmeleri vardır.

Bildirim gelmiyorsa: Ayarlar penceresindeki "Deneme bildirimi göster" ile deneyin; Windows'un "Rahatsız etmeyin" (Odak yardımı) modunun kapalı olduğunu ve Windows Ayarlar > Sistem > Bildirimler bölümünde "Rehberlik İş Takip"in açık olduğunu kontrol edin. Program bildirim gösteremezse bildirim alanı balonuyla ve pencereyle haber verir.

İsterseniz hatırlatma kendi telefonunuza WhatsApp mesajı olarak da gelir (bilgisayar başında değilken işe yarar). Bunun için bilgisayarda WhatsApp masaüstü uygulaması açık olmalıdır. Program gönderim sırasında fareyi ve klavyeyi kullandığı için mesaj yalnızca bilgisayarı birkaç dakikadır kullanmıyorsanız gönderilir; gönderim, Gönderim Geçmişi'ne de yazılır.
"""),
    ("11. Öğretmenlere hatırlatma ve WhatsApp", """\
Bilgisayarınızda WhatsApp masaüstü uygulaması kurulu ve oturumu açık olmalıdır. (Microsoft Store'dan "WhatsApp" uygulamasını kurup telefonunuzdaki WhatsApp ile QR kodunu okutarak oturum açabilirsiniz.)

"Hatırlatma gönder" düğmesi işi tamamlamayan şubelerin öğretmenlerini seçili olarak getirir. İsterseniz kişileri değiştirebilir, mesaj metnini düzenleyebilirsiniz. Mesajda şu ifadeler kendiliğinden doldurulur:
  {ad} öğretmenin adı, {sube} şube, {form} formun ya da işin adı, {son_tarih} son tarih, {okul} okulun adı, {rehber} sizin adınız, {aciklama} işe yazdığınız açıklama.

Gönderim sırasında:
- Fareye ve klavyeye dokunmayın; program WhatsApp penceresini kendisi kullanır.
- Durdurmak için "Durdur" düğmesine basın ya da fareyi ekranın sol üst köşesine götürün.
- Mesajlar arasında birkaç saniye beklenir. Çok sayıda mesajı art arda göndermek WhatsApp hesabının kısıtlanmasına yol açabileceği için bekleme süresini çok kısaltmayın.
"""),
    ("12. Gönderim raporu", """\
Her gönderimin sonucu kaydedilir. Gönderim bitince kaç mesajın gittiği ve kimlere gidemediği bir özet penceresinde gösterilir.

Gönderim Geçmişi sayfasında bütün gönderimleri alıcıya (öğretmen, veli, öğrenci), mesaj türüne ve sonuca göre süzebilir, bir satırı seçerek gönderilen mesajın tam metnini görebilirsiniz.

"Raporu Excel'de aç" düğmesi bütün gönderimleri içeren Excel raporunu açar. Raporda tarih ve saat, alıcı (öğretmen, veli ya da öğrenci), telefon, şube ya da görev (ör. Veli, Sınıf öğretmeni), form, mesaj türü, mesaj metni, dosya, durum, sonuç ve açıklama sütunları bulunur. Eski kayıtlar silinmez.

Sonuç türleri:
- Gönderildi ve doğrulandı
- Gönderildi ama doğrulanamadı: WhatsApp'ta kontrol edin
- Mesaj gitti, dosya gönderilemedi
- Gönderilemedi: açıklamada nedeni yazar (ör. numara WhatsApp'ta kayıtlı değil)
- Atlandı: öğretmenin telefonu yok ya da hatalı
Not: WhatsApp'ta dosyanın gittiği program tarafından doğrulanamaz.
"""),
    ("13. Risk haritası", """\
1) İş Takibi sayfasında "Yeni iş" ile hazır işlerden "Sınıf Risk Haritası"nı seçin.
2) "Şube formlarını yazdır" ile her şube için numaralı risk haritası formu yazdırın ve sınıf öğretmenlerine verin.
3) Kâğıtlar geldikçe "Veri gir" düğmesine basın:
   - Alanlar kâğıttaki sırayla ve aynı numaralarla gelir.
   - Sayıyı yazıp Enter'a basınca sonraki alana geçilir. Boş bırakılan alan 0 sayılır.
   - Harf yazılırsa ya da sayı şube mevcudundan büyükse program hemen uyarır ve imleç o alanda kalır.
   - Son alanda Enter'a basınca girilen değerlerin özeti gösterilir; kâğıtla karşılaştırıp onaylayın. Şube kaydedilir ve sıradaki şube açılır.
   - Girişi yarıda bırakabilirsiniz; kaydedilen şubeler kaybolmaz.
4) Bütün şubeler girilince "RAM'e gönderilecek dosyayı oluştur" düğmesine basın. Program dosyayı nereye kaydedeceğinizi sorar (varsayılan Masaüstü) ve ÖRGM okul risk haritası düzeninde Excel dosyası hazırlar: üstte okul adı, ilçe, toplam öğrenci ve öğretmen sayısı; altında her şube bir satır; en altta toplamlar. Bilgileri girilmemiş şube varsa program uyarır.
5) Açılan pencerede "E-postayla gönder (RAM ya da başka yere)" düğmesine basın. Alıcı listesinde Çubuk RAM hazır işaretli gelir; RAM'in e-posta adresi programda kayıtlıdır, sizin bir şey yazmanız gerekmez. E-posta kendi e-posta hesabınızdan gider; okul idaresi üzerinden göndermeniz gerekmez. Dosyayı başka bir yere de (İlçe Milli Eğitim Müdürlüğü, başka bir okul, bir kişi) göndermek isterseniz onu da işaretleyin; listede yoksa "Yeni kişi ya da kurum ekle" düğmesiyle bir kez ekleyin, program hatırlar. Konuyu ve metni pencerede değiştirebilirsiniz. Pencerede "E-postanızı nereden gönderiyorsunuz?" sorusu vardır; seçiminizi program hatırlar:
   - Outlook: E-posta alıcı, konu, metin ve dosya ekli olarak hazırlanır; kontrol edip Gönder'e basmanız yeterlidir. Outlook'ta birden çok hesabınız varsa "Kimden" alanından seçersiniz.
   - Gmail, Yahoo Mail ya da Hotmail/Outlook.com: Tarayıcıda yeni bir e-posta açılır; alıcı, konu ve metin hazır yazılıdır. Dosyanın tam yolu panoya kopyalanır: e-postada "Dosya ekle" (ataç) düğmesine basın, "Dosya adı" kutusuna yapıştırıp (Ctrl+V) Enter'a basın, sonra Gönder'e basın. Bu siteler, güvenlik gereği dosyanın kendiliğinden eklenmesine izin vermez.
   - Diğer: Bilgisayarınızdaki e-posta programı (ör. Thunderbird) alıcı, konu ve metin hazır açılır. Böyle bir program yoksa program adresi panoya kopyalar ve adım adım ne yapacağınızı gösterir; adresi, konuyu, metni ve dosya yolunu düğmelerle kopyalayıp hangi e-postayı kullanıyorsanız oraya yapıştırırsınız.
"""),
    ("14. RİBA (Rehberlik İhtiyacı Belirleme Anketi)", """\
RİBA'da ÖRGM'nin resmi Excel çizelgeleri kullanılır. Form Kütüphanesi'ne dört kademenin "RİBA ... Sınıf Sonuç Çizelgesi" ve "RİBA ... Okul Sonuç Çizelgesi" dosyalarını ÖRGM form haritasından indirebilirsiniz. Kütüphanede ayrıca "Örnek (dolu)" adıyla her kademe için doldurulmuş birer örnek bulunur; uydurma isimler içerir, öğretmenlere nasıl doldurulacağını göstermek için kullanabilirsiniz.

Yönergeye göre kim neyi girer:
- Öğrenci yanıtlarını sınıf rehber öğretmeni, veli ve öğretmen yanıtlarını okulun rehber öğretmeni çizelgeye girer. Okul öncesinde bütün yanıtları rehber öğretmen girer.
- Anketler öğrenci, veli ve öğretmenlerin yüzde 30'una uygulanır. İlkokulda öğrenci anketi yalnız 3. ve 4. sınıflara uygulanır.
- Her madde için yalnızca bir seçeneğe 1 verilir; A ve B'nin ikisine birden 1 vermek hatalıdır.

Programda adımlar:
1) İş Takibi sayfasında "Yeni iş" ile kademenize uygun "RİBA ... Sınıf Sonuç Çizelgesi" formunu seçin ve şubeleri işaretleyin.
2) "Formu WhatsApp'tan gönder" ile çizelgeyi sınıf rehber öğretmenlerine gönderin. Dosya adını şube adıyla kaydetmelerini isteyin (ör. 4-A RİBA.xlsx); program şubeyi dosya adından tanır.
3) Gelen dosyaları "Gelen dosyaları al" ile alın. Veli ve öğretmen yanıtlarını siz girdikten sonra dosyayı kaydedin.
4) "RAM'e gönderilecek dosyayı oluştur" düğmesine basın. Program her sınıf çizelgesini okur ve denetler: boş sayfa, hatalı giriş, hesaplanamayan ASP gibi sorunları tek tek söyler. Sorunlu sınıflar okul sonucuna katılmaz.
5) Program en yüksek puanlı hedefleri gösterir ve okulun özel hedeflerini sorar. Yönergeye göre özel hedefleri siz belirlersiniz: en yüksek puanı alan hedefler ile yıl içindeki gözlem ve görüşme sonuçlarını birlikte değerlendirin. Yazdıklarınız çizelgenin Yönerge sayfasındaki "OKULUN ÖZEL HEDEFLERİ" tablosuna işlenir.
6) Program resmi Okul Sonuç Çizelgesi'ni doldurur: her sınıfın ASP değerleri SINIFLAR başlığı altına sırayla, değer olarak yazılır; sütun başlığında şube adı görünür. Ortalama ve sıra çizelgenin kendi formülleriyle hesaplanır.
7) "E-postayla gönder (RAM ya da başka yere)" düğmesi Outlook'ta dosya ekli bir e-posta hazırlar. RAM hazır işaretli gelir; başka kişi ya da kurumları da işaretleyebilirsiniz. Kontrol edip Gönder'e basarsınız. Gönderim, gönderim raporuna yazılır.

Google Forms ile toplamak isterseniz (ayrıntılı açıklama Dosya menüsündeki "RİBA Google Form şablonları" penceresinde de var):
1) Dosya menüsündeki "RİBA Google Form şablonları" penceresinden kademenize uygun öğrenci, veli ve öğretmen şablonlarını seçip "Kopyasını oluştur" deyin. Şablonlar resmi RİBA formlarıyla birebir aynıdır; her formun başında sınıf/şube sorusu vardır. Kopyanın başlığına okul adını ekleyebilirsiniz ama soru başlıklarını ve seçenekleri değiştirmeyin.
2) Form bağlantılarını öğrencilere, velilere ve öğretmenlere gönderin. Herkes kendi telefonundan ya da bilgisayarından, Google hesabı olmadan doldurabilir. Öğretmen formu her sınıf için ayrı doldurulur.
3) Yanıtlar toplanınca Google Formlar'da her formun Yanıtlar sekmesinden yanıtları CSV olarak indirin.
4) Dosya menüsündeki "RİBA: Google Forms yanıtlarını al" ile indirdiğiniz dosyaların hepsini birlikte seçin. Program hangi formun hangi kademe ve gruba ait olduğunu kendisi anlar; şube yazımlarını (9a, 9/A, 9.sınıf A şubesi) tek biçime getirir; çift gönderimleri ayıklar; her şubede kaç yanıt geldiğini ve öğrenci ile velide yüzde 30'a ulaşılıp ulaşılmadığını gösterir.
5) Program her şube için resmi RİBA sınıf sonuç çizelgesini doldurur (Çıktılar klasöründe) ve isterseniz hemen okul sonuç çizelgesini hazırlar.

Toplama yapmadan da kullanabilirsiniz: Dosya menüsündeki "RİBA okul sonuç çizelgesi oluştur (dosyaları seçerek)" ile sınıf çizelgelerini kendiniz seçersiniz. Farklı kademelerin dosyalarını birlikte seçerseniz her kademe için ayrı okul çizelgesi hazırlanır."""),
    ("15. Yedekleme", """\
Program kendiliğinden yedek alır: her kapatıldığında, açık kaldığı her gün bir kez ve geri yükleme gibi büyük işlemlerden önce.

Yedekler iki yerde tutulur: programın klasöründeki "Yedekler" klasörü ve sizin seçtiğiniz ikinci yer (flash bellek, başka disk ya da OneDrive / Google Drive klasörü). İkinci yere birkaç gündür yedek yazılamazsa program açılışta uyarır.

Son 30 günün yedekleri ve daha eski her ayın bir yedeği saklanır.

Yedekleme sayfasındaki düğmeler:
- Şimdi yedekle
- İkinci yedek yerini seç
- Şifre koy / kaldır: Yedekler isterseniz şifrelenir. Şifre zorunlu değildir. Şifreyi unutursanız şifreli yedek açılamaz; şifreyi güvenli bir yere not edin.
- Yedekten geri yükle: Yedekler tarihleriyle listelenir. Geri yüklemeden önce mevcut durumun da yedeği alınır.

BAŞKA BİR BİLGİSAYARDA ÇALIŞMAK (ör. evde)
Programı okuldaki ve evdeki bilgisayarınızda kullanabilirsiniz. Bilgiler internete gönderilmez, şifreli bir taşıma dosyasıyla elden taşınır:
1. Okuldan çıkarken Yedekleme sayfasında (ya da Dosya menüsünde) "Taşıma dosyası oluştur"a basın. İlk seferde bir taşıma şifresi belirlersiniz. Dosyayı flash belleğe ya da kendi e-postanıza kaydedin.
2. Evdeki bilgisayara aynı programı kurun, "Taşıma dosyasını yükle" ile dosyayı seçip şifreyi yazın.
3. Evde çalıştıktan sonra yine "Taşıma dosyası oluştur"; ertesi gün okulda "Taşıma dosyasını yükle".
Program hangi bilgisayarda en son değişiklik yapıldığını izler. Bu bilgisayarda taşınmamış değişiklikler varsa ya da eski bir dosyayı yüklemeye çalışırsanız sizi uyarır; aynı dosyayı ikinci kez yüklemenize gerek olmadığını söyler. Her yüklemeden önce şu anki bilgilerin yedeği alınır. Bu bilgisayara özgü ayarlar (ikinci yedek yeri, Windows açılınca başlama, kendinize WhatsApp hatırlatması) dosyayla değişmez. Taşıma dosyası kullanıyorsanız, program kapatılırken değişiklik varsa taşıma dosyası oluşturmanız hatırlatılır (Yedekleme sayfasından kapatılabilir).
Aynı gün iki bilgisayarda da değişiklik yapmamaya dikkat edin: dosyayı yüklediğiniz bilgisayardaki taşınmamış değişiklikler kaybolur (program yüklemeden önce bunu söyler).

Öğrenci bilgilerinin korunması rehber öğretmenin sorumluluğundadır.
"""),
    ("16. Sık sorulan sorular", """\
Dosyalarım nerede?
  Kurulumlu sürümde Belgeler\\Rehberlik İş Takip klasöründe; tek dosyalık sürümde programın (RehberlikIsTakip.exe) bulunduğu klasörde:
  - Çıktılar: RAM'e gönderilecek dosyalar, yazdırılan şube formları, Excel şablonları
  - Gönderim Raporları: kime, ne zaman, hangi mesajın gönderildiğini gösteren Excel raporu
  - Veriler: programın bilgileri, form kütüphanesi ve öğretmenlerden gelen dosyalar
  - Yedekler: otomatik yedekler
  Yardım menüsündeki "Programın klasörünü aç" bu klasörü açar.

Exe dosyasını başka bir yere taşıdım (tek dosyalık sürüm).
  Program açılışta bilgilerinizin eski klasörde olduğunu fark eder ve sorar: bilgileri yeni yere taşıyabilir, eski klasörle devam edebilir ya da boş başlayabilirsiniz.

Program açılmıyor ya da hata veriyor.
  Bilgilerin tutulduğu klasördeki "Veriler\\log.txt" dosyası hatanın ayrıntısını içerir. Yardım menüsünden "Hata kayıtlarını aç" ile açabilirsiniz.

WhatsApp mesajı gitmedi.
  WhatsApp masaüstü uygulamasının açık ve oturumunun açık olduğunu, öğretmenin numarasının doğru yazıldığını kontrol edin. Gönderim Geçmişi'nde açıklama sütunu nedeni gösterir.

Yazdır düğmesi yazıcıya göndermedi.
  Bazı bilgisayarlarda dosyalar doğrudan yazıcıya gönderilemez. Bu durumda dosya açılır; açılan pencerede yazdırma komutunu kullanın.

Programı nasıl kaldırırım?
  Windows Ayarları > Uygulamalar listesinden "Rehberlik İş Takip"i kaldırın. Belgeler\\Rehberlik İş Takip klasöründeki bilgileriniz ve yedekleriniz silinmez.

Bilgisayarım değişti.
  Eski bilgisayarda "Başka bilgisayara taşı" ile dosya oluşturun ya da ikinci yedek yerindeki son yedeği kullanın. Yeni bilgisayarda programı açıp "Yedekten geri yükle" ile bu dosyayı seçin.

Klavye kısayolları
  F1 Kullanım kılavuzu, F5 Sayfayı yenile, Boşluk (iş listesinde) Tamamlandı / geri al, Enter (Yaklaşan İşler'de) Takip başlat ya da işe git, Enter (form listesinde) Formu aç, Delete (form listesinde) Formu sil.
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
Program ardından RİBA Okul Sonuç Çizelgesini hazırlar. En yüksek puanlı hedefleri görüp okulunuzun özel hedeflerini yazarsınız. "E-postayla gönder (RAM ya da başka yere)" düğmesi dosya ekli e-postayı hazırlar; kontrol edip gönderirsiniz.

Kâğıtla uygulayanlar da sınıf çizelgelerini teslim aldıktan sonra İş Takibi sayfasından ya da Dosya menüsündeki "RİBA okul sonuç çizelgesi oluştur (dosyaları seçerek)" ile okul sonuç çizelgesini aynı şekilde hazırlayabilir."""


# Sürüm notları: en yeni en üstte. Program yeni bir sürümle ilk kez açıldığında, kullanıcının
# önceki sürümünden sonraki bütün notlar gösterilir. GitHub'daki sürüm açıklaması da buradan üretilir.
YENILIKLER = [
    ("1.8.2", "15.12.2026", [
        "Kurulumlu sürümde program içinden güncelleme düzeltildi: güncelleme indirildikten sonra bekleyip "
        "kurulmuyordu. Artık program kapanır, yeni sürüm kurulur ve program kendiliğinden yeniden açılır.",
        "Güncelleme sırasında 'Yeni sürüm indiriliyor' penceresinin ekranda kalması düzeltildi.",
    ]),
    ("1.8.1", "15.12.2026", [
        "Kurulum dosyası Windows 7 ve 8 kurulu bilgisayarlarda kurulum yapmaz; programın Windows 10 ya da 11 "
        "gerektirdiğini açıklayan bir uyarı gösterip kapanır. (Bu bilgisayarlarda program açılmıyor ve "
        "'api-ms-win-core-path-l1-1-0.dll eksik' hatası veriyordu.)",
    ]),
    ("1.8.0", "10.12.2026", [
        "Programın kurulumlu sürümü: RehberlikIsTakip_Kurulum.exe programı bilgisayara kurar, masaüstüne ve Başlat "
        "menüsüne kısayol koyar. Yönetici izni gerekmez. Kurulumlu sürümün virüs programlarınca yanlışlıkla 'zararlı' "
        "sanılması tek dosyalık exe'ye göre çok daha azdır.",
        "Kurulumlu sürümde bilgiler Belgeler\\Rehberlik İş Takip klasöründe tutulur; program kaldırılsa da silinmez. "
        "Güncellemeler yine program içinden gelir.",
        "Tek dosyalık exe'yi kullananlar Yardım > 'Kurulumlu sürüme geç' ile geçebilir; bilgiler kendiliğinden taşınır. "
        "Tek dosyalık sürüm de yayımlanmaya devam eder.",
    ]),
    ("1.7.4", "10.12.2026", [
        "Bazı bilgisayarlarda virüs programının exe dosyasını yanlışlıkla 'zararlı' sayması için önlem: program artık "
        "kendine özgü bir başlatıcıyla derleniyor ve dosya özelliklerinde ürün adı, sürüm ve geliştirici bilgisi bulunuyor.",
    ]),
    ("1.7.3", "09.12.2026", [
        "Gönderim raporunda ve Gönderim Geçmişi'nde 'Öğretmen' sütununun adı 'Alıcı', 'Şube' sütununun adı 'Şube / görev' "
        "oldu; randevu mesajları veli ve öğrencilere de gittiği için. Gönderim Geçmişi'ndeki 'Mesaj türü' süzgecinde "
        "randevu, toplantı daveti gibi bütün mesaj türleri görünür.",
    ]),
    ("1.7.2", "09.12.2026", [
        "Güncelleme sonrası program yeniden açılırken çıkan 'Failed to load Python DLL' hatası düzeltildi "
        "(bu düzeltme bir sonraki güncellemeden itibaren geçerlidir).",
        "Program açık kalsa da güncellemeler 4 saatte bir denetlenir. Pencere açıksa yeni sürüm hemen sorulur; program "
        "bildirim alanında çalışıyorsa Windows bildirimi gelir, 'Şimdi güncelle'ye basınca güncelleme başlar. Aynı sürüm "
        "için günde bir kez haber verilir.",
    ]),
    ("1.7.1", "09.12.2026", [
        "Randevular: öğrenci seçerken önce sınıf seçilebilir (her sınıfın öğrenci sayısıyla); liste o sınıfın "
        "öğrencilerine iner, arama o sınıfın içinde yapılır. Öğrenci listesi penceresinde de sınıf seçimi var.",
        "Randevu günü ve saati listeden seçilir: günlerin yanında o günkü randevu sayısı, saatlerin yanında dolu olup "
        "olmadığı ve kiminle olduğu yazar. Erteleme penceresi de aynı biçimdedir.",
    ]),
    ("1.7.0", "08.12.2026", [
        "RAM okul ziyaret formu (S.İ.6.b): Okul Bilgileri sayfasındaki düğmeyle ya da Dosya menüsünden açılır. Program "
        "okul bilgilerini, RPD komisyonu ve yıllık plan durumunu, plan çalışmalarının gerçekleşme oranını kendisi "
        "doldurur; sık karşılaşılan sorunlar için randevu konuları ve RİBA hedeflerinden öneri getirir.",
        "Form, imza yerleri boş Word belgesi olarak hazırlanır ve RAM'ın programına aktarılabilecek veri dosyasıyla "
        "birlikte RAM'a e-postayla gönderilebilir. Bilgiler gelecek yıl hazır gelir.",
    ]),
    ("1.6.0", "07.12.2026", [
        "Yeni 'Randevular' sayfası: öğrenci, veli ve öğretmenlerle görüşme randevusu verin. Öğrenci ve veli listesini "
        "Excel'den yükleyin ya da elle ekleyin. Randevu bilgisi WhatsApp ile veliye, öğrenciye, sınıf öğretmenine ya da "
        "görüşülecek kişiye gönderilir.",
        "Randevular bir gün önce ve randevu günü hatırlatılır. Yarınki randevuları tek düğmeyle hatırlatabilir, "
        "randevu günü gelmeyen kişiye yeniden hatırlatma gönderebilirsiniz. Randevular ertelenebilir ve iptal "
        "edilebilir; değişiklik ilgili kişilere bildirilir.",
        "Aynı saatte iki randevu verilince uyarı; yapılan görüşmelerin e-Rehberlik'e işlenmesi takibi; randevu defterini "
        "Excel'e aktarma.",
        "Başka bilgisayarda çalışma: Yedekleme sayfasındaki 'Taşıma dosyası oluştur' ve 'Taşıma dosyasını yükle' ile "
        "program okulda ve evde aynı bilgilerle kullanılabilir. Dosya şifrelidir; program eski bir dosyanın yeni bilgilerin "
        "üzerine yüklenmesine ve taşınmamış değişikliklerin kaybolmasına karşı uyarır.",
    ]),
    ("1.5.0", "07.12.2026", [
        "Yeni 'Özel Eğitim' sayfası: RAM'in gönderdiği öğrenci listesini (Excel) yükleyin ya da öğrencileri elle ekleyin. "
        "Her RAM randevusu için Eğitsel Değerlendirme İsteği Formu hatırlatılır: randevudan 7 gün önce başlar, form "
        "randevudan 2 gün önce RAM'e ulaşmalıdır (süreler ayarlanabilir). Form gönderildi işaretlenince hatırlatma durur.",
        "Özel Eğitim sayfası destek eğitimi raporu bitişi (yeniden inceleme formu), hastane raporu yenileme ve kademe "
        "geçişi (anasınıfı, 4. ve 8. sınıf) için de hatırlatma yapar; süreler sayfadan ayarlanır.",
        "RAM listesindeki bütün bilgiler sayfada görünür; liste yüklenirken kişisel verilerin korunmasıyla ilgili "
        "bilgilendirme gösterilir.",
        "Yeni 'Toplantılar' sayfası: RPD Hizmetleri Yürütme Komisyonu, BEP Geliştirme Birimi ve Psikososyal Destek "
        "Ekibinin yılda üç toplantısı hazır gündemleriyle gelir. Kurul üyelerini bir kez girin; toplantıyı planlayın, "
        "üyelere WhatsApp daveti ya da Word çağrı yazısı gönderin, toplantıdan sonra katılanları ve kararları yazın; "
        "program imza tablolu Word tutanağını hazırlar. Toplantılar Yaklaşan İşler'e girer ve hatırlatılır. "
        "Programda olmayan kurulları 'Kurul ekle' ile kendiniz ekleyebilirsiniz.",
        "Yıllık plan kontrolü: e-Rehberlik planı yüklenirken Çubuk RAM'in plan değerlendirme ölçütlerine göre kontrol "
        "edilir; eksikler ve hatalar (hedefler, paydaş çalışmaları, zorunlu toplantı ve çalışmalar, RİBA takvimi) "
        "yükleme sırasında gösterilir. 'Yıllık planı kontrol et' düğmesiyle plan takvime aktarılmadan da kontrol edilebilir.",
        "Özel Eğitim sayfasında okul listesi karşılaştırması: e-Okul'dan alınan özel gereksinimli öğrenci listesi RAM'in "
        "listesiyle karşılaştırılır; RAM listesinde olmayan (nakil gelen) öğrenciler bulunur ve RAM'e gönderilecek liste "
        "Excel olarak hazırlanır. Okuldan ayrılmış olabilecek öğrenciler de gösterilir.",
    ]),
    ("1.4.1", "05.12.2026", [
        "Hakkında penceresinde ve kılavuzda geliştirici bilgisi güncellendi: program Mustafa Buzluk tarafından kişisel "
        "olarak geliştirilmektedir ve test aşamasındadır.",
    ]),
    ("1.4.0", "05.12.2026", [
        "Programın adı 'Rehberlik İş Takip' oldu. Program artık yalnız form toplamak için değil, rehber öğretmenin "
        "diğer işleri için de kullanılıyor. Bilgileriniz, formlarınız ve yedekleriniz olduğu gibi duruyor.",
        "Yeni 'Yaklaşan İşler' sayfası: RAM'in takvimi, sizin eklediğiniz işler ve süren işlerin son tarihleri tek "
        "listede, tarih sırasıyla. Tarihi geçenler kırmızı, 14 gün içinde olanlar sarı görünür. Takvimdeki bir iş "
        "için tek tuşla şubelerden takip başlatabilirsiniz.",
        "'Form Toplama' sayfasının adı 'İş Takibi' oldu. Yeni iş açarken türünü seçiyorsunuz: form toplama, "
        "plan / rapor toplama (sınıf rehberlik planı, dönem sonu ve yıl sonu faaliyet raporu), etkinlik uygulama "
        "takibi ya da diğer işler. Formu olmayan işler de takip edilebiliyor; öğretmenlere yalnızca mesaj gider.",
        "Hazır işler: Sınıf Rehberlik Planı, 1. Dönem Sonu ve Yıl Sonu Sınıf Rehberlik Faaliyet Raporu, Sınıf Risk "
        "Haritası ve Sınıf Rehberlik Etkinliği seçildiğinde türü, formu ve adı program dolduruyor.",
        "İşe bir açıklama yazarsanız WhatsApp mesajlarına ve hatırlatmalara kendiliğinden ekleniyor.",
        "Yıllık planı yükle: okulunuzun e-Rehberlik'ten indirdiğiniz ya da Yıllık Çerçeve Plan şablonuyla "
        "hazırladığınız Excel planındaki çalışmalar tarihleriyle takvime gelir. Önizlemede istediklerinizi seçersiniz; "
        "sınıf öğretmenlerinden istenebilecek çalışmalar (etkinlik, risk haritası, RİBA, form uygulamaları) belirtilir "
        "ve tek tuşla şubeleri hazır bir iş olarak takibe alınır. Plan değişince yeniden yükleyebilirsiniz.",
        "Hatırlatmalar: yaklaşan işler size Windows bildirimiyle hatırlatılır. Ne zaman (kaç gün önce, hangi saatte) "
        "ve hangi işlerin hatırlatılacağını siz seçersiniz. Program Windows açılınca bildirim alanında başlar; pencereyi "
        "kapatınca orada çalışmayı sürdürür. Görmediğiniz hatırlatma kaybolmaz; isterseniz telefonunuza WhatsApp "
        "mesajı olarak da gelir.",
                "Takvimdeki her işin tarihini değiştirebilirsiniz (RAM'den ve yıllık plandan gelenler dahil); değiştirdiğiniz "
        "tarih RAM takvimi güncellense de korunur.",
        "Form Kütüphanesi'ne dört kademe için Yıllık Çerçeve Plan şablonları eklendi (rehber öğretmeni olmayan ya da "
        "planını e-Rehberlik'e işleyemeyen okullar için).",
    ]),
    ("1.3.3", "05.12.2026", [
        "E-postayla gönderme artık yalnız RAM'e değil: dosyayı istediğiniz kişi ya da kuruma (İlçe Milli Eğitim "
        "Müdürlüğü, başka bir okul, bir öğretmen...) gönderebilirsiniz. Alıcılar bir kez eklenir, program hatırlar; "
        "birden çok alıcı seçilebilir, konu ve metin gönderilmeden önce değiştirilebilir.",
        "Çubuk RAM'in e-posta adresi programda kayıtlı geliyor: risk haritası ve RİBA sonuç dosyalarını hiçbir adres "
        "yazmadan, okul idaresine gerek kalmadan kendi e-postanızdan RAM'e gönderebilirsiniz. RAM hazır işaretli gelir; "
        "isterseniz başka alıcılar da eklersiniz.",
        "Hangi e-postayı kullanırsanız kullanın gönderebilirsiniz: Outlook'ta dosya kendiliğinden eklenir; Gmail, "
        "Yahoo Mail ve Hotmail/Outlook.com tarayıcıda alıcı, konu ve metin hazır açılır, dosyanın yolu panoya kopyalanır; "
        "başka bir e-posta programı ya da site için adım adım yol gösterilir. Seçiminizi program hatırlar.",
        "Form Kütüphanesi'ne 'E-postayla gönder' düğmesi eklendi: seçili formu kişi ya da kuruma e-postayla gönderir.",
        "Yardım menüsüne 'Hata ya da eksik bildir' eklendi: program yöneticisinin iletişim bilgileri burada yazar; "
        "ne olduğunu kısaca yazıp hata kaydıyla birlikte e-postayla ya da WhatsApp'tan gönderebilirsiniz. Program "
        "beklenmedik bir hata verdiğinde de bildirmek isteyip istemediğinizi sorar.",
        "Dosya menüsüne 'Bir dosyayı e-postayla gönder' eklendi: bilgisayarınızdaki herhangi bir dosyayı gönderebilirsiniz.",
    ]),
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
