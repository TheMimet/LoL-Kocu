"""Eşleşme bilgisi: elle yazılmış genel oyun bilgisi, istatistik DEĞİL. Yama değiştikçe gözden geçir.

Etiketler: erken = erken dövüşü/istilası güçlü, gec = geç oyuna oynar, dalis = üstüne atlayıp patlatır,
tank, cc = kalabalık kontrolü, iyilesme, menzil, mobil, tankkiran = tanklara karşı güçlü, kanca = yakalayıp dövüş başlatır, koruyucu, atak = düz vuruşa dayanır, buyu / fiziksel = hasar türü
"""

ETIKET = {"erken": "erken oyunu güçlü", "gec": "geç oyuna oynuyor", "dalis": "üstüne atlayıp patlatıyor",
          "tank": "dayanıklı", "cc": "kontrolü bol", "iyilesme": "çok iyileşiyor", "menzil": "menzilli",
          "mobil": "çok hareketli", "atak": "düz vuruşa dayanıyor", "buyu": "büyü hasarı",
          "fiziksel": "fiziksel hasar", "tankkiran": "tanklara karşı güçlü",
          "kanca": "yakalayıp dövüş başlatıyor", "koruyucu": "takım arkadaşını koruyor"}

# rol -> rakip -> (etiketler, dikkat edilecek şey)
RAKIP = {
    "JUNGLE": {
        "Amumu": ("tank cc buyu", "Sargısını minyon ya da kamp arkasında durarak engelle; 6. seviyeden sonra toplu durmayın."),
        "Belveth": ("tankkiran gec atak mobil fiziksel", "Hedef aldıkça büyür; ejder ve Boşluk hedeflerini bedava verme."),
        "Briar": ("erken iyilesme atak fiziksel", "Bire birde iyileşir. Çılgınlığa girince kontrolü yok: geri çekil, bitince dön."),
        "Diana": ("dalis buyu gec", "6. seviyeden önce zayıf; ilk iki kampında baskı kur."),
        "Ekko": ("dalis mobil buyu", "Sersemletme alanı gecikmeli açılır, içinde kalma. Ultisi canını geri verir."),
        "Elise": ("erken dalis buyu", "3. seviyede çok güçlü, sonra düşer. Kozasını minyonla kes, ilk 10 dakika bire bir dövüşme."),
        "Evelynn": ("gec dalis buyu", "6. seviyeden sonra görünmez. O ana kadar ormanına gir; kontrol totemi şart."),
        "Fiddlesticks": ("gec cc buyu iyilesme", "Ultisi görüşsüz yerden gelir; hedeflerin çevresine totem koy."),
        "Gragas": ("cc buyu tank", "Göbek darbesini minyonla kes; hedeflerde fıçısı takımı ayırır."),
        "Graves": ("erken menzil fiziksel", "Kamp başında istila eder. Yakınına yapışırsan hasarı artar, uzun süre önünde durma."),
        "Gwen": ("tankkiran gec buyu iyilesme", "İki eşyadan önce zayıf; erken baskı kur."),
        "Hecarim": ("mobil iyilesme fiziksel", "Hızlanınca itme gücü artar; koridoru boyunca totemle geldiğini gör."),
        "Ivern": ("gec", "Kamp dövüşü yapamaz; ormanına girip kamplarını al."),
        "JarvanIV": ("erken cc fiziksel", "Bayrak-mızrak kombosunu yana adımla boşa çıkar; ultisine sıçramanı sakla."),
        "Jax": ("gec atak fiziksel", "E'si açıkken düz vuruş yapma; geç oyunda bire bir dövüşme."),
        "Karthus": ("gec buyu menzil", "Erken çok kırılgan; istila et. Ultisinden önce düşük canla gezme."),
        "Kayn": ("gec mobil iyilesme fiziksel", "Formunu almadan önce zayıf; form orbu için bedava takas verme."),
        "Khazix": ("dalis fiziksel mobil", "Yalnız hedefe fazladan vurur; takımından ayrı gezme."),
        "Kindred": ("menzil atak fiziksel gec", "İşaretlediği kampı takip et, orada pusuya düşür; işaretler bedavaya gitmesin."),
        "LeeSin": ("erken mobil fiziksel", "İlk 10 dakika bire birde çok güçlü. Q'sunu minyonla kes, istilasına karşı giriş totemi koy."),
        "Lillia": ("mobil buyu gec", "Dönerek kaçar; kontrolünü saklayıp yakaladığında kullan."),
        "Malphite": ("tank cc buyu", "Ultisi gelene kadar etkisiz; 6. seviyeden önce hedef al."),
        "Maokai": ("tank cc buyu", "Fidanları çalılarda bekler; çalıya körlemesine girme."),
        "MasterYi": ("gec atak dalis iyilesme fiziksel", "Kontrol etkilerini Q'sundan sonraya sakla; erken istila et."),
        "MonkeyKing": ("dalis cc fiziksel", "Ultisi iki kez savurur; dar alanda toplu durmayın."),
        "Naafiri": ("dalis fiziksel erken", "Düz çizgide atılır; aranıza minyon ya da takım arkadaşı al."),
        "Nidalee": ("erken menzil buyu mobil", "Mızrağı uzaktan vurunca tehlikeli; minyon arkasında dur. Geç oyunda etkisi azalır."),
        "Nocturne": ("dalis atak fiziksel", "6. seviyeden sonra uzaktan atlar; ultisi hazırken koridorlar geride dursun."),
        "Nunu": ("tank cc buyu iyilesme", "Hedef yarışında Çarp + ısırık çok yüksek; ejderi onunla yarışa sokma, önce onu uzaklaştır."),
        "Olaf": ("erken atak iyilesme fiziksel", "Ultisinde kontrol işlemez; kaçarak oyna, erken bire bir dövüşme."),
        "Pantheon": ("erken dalis fiziksel cc", "Erken çok güçlü, geç oyunda düşer. Takas etmeden kamp topla."),
        "Poppy": ("tank cc fiziksel", "Atılmalarını W'si keser; duvar kenarında durma."),
        "Qiyana": ("dalis mobil fiziksel", "Ultisi duvar ve nehirde patlar; dar geçitte dövüşme."),
        "Rammus": ("tank cc atak", "Düz vuruşa zırh yansıtır; büyü hasarı getirin."),
        "RekSai": ("erken fiziksel mobil", "Erken kovalar; tünellerini boz."),
        "Rengar": ("dalis fiziksel erken", "Çalıdan atlar; çalı kenarından yürüme, totemle aç."),
        "Sejuani": ("tank cc buyu", "Yakın dövüşçü takım arkadaşlarıyla güçlü; ultisini yana kaçarak boşa çıkar."),
        "Shaco": ("erken dalis fiziksel", "2. seviyede istila eder; ilk kampından sonra koridorlarını uyar, kontrol totemi al."),
        "Shyvana": ("gec buyu", "Ultisi yokken baskın yapamaz; 6. seviyeden önce haritayı sen yönet."),
        "Sion": ("tank cc fiziksel", "Q'sunu yarıda kontrolle kes; ultisini yana kaçarak boşa çıkar."),
        "Skarner": ("tank cc fiziksel", "Ultisi birden fazla kişiyi sürükler; toplu durmayın."),
        "Sylas": ("dalis buyu iyilesme", "Ultini çalar; büyük ultini ona karşı düşünerek kullan."),
        "Taliyah": ("menzil buyu", "Duvarıyla kaçışını keser; yürürken yana kay."),
        "Talon": ("dalis mobil fiziksel", "Haritayı duvar atlayarak gezer; koridorları erken uyar."),
        "Trundle": ("tankkiran erken atak fiziksel iyilesme", "Bire birde güçlü, tanklardan özellik çalar. Alanında dövüşme, baskını koridordan yap."),
        "Udyr": ("erken tank mobil", "Erken takasta güçlü ama düz koşar; kontrol ve menzille yavaşlat."),
        "Vi": ("dalis cc fiziksel", "Q'su doldururken görünür, yana kaç. Ultisi tek hedefe kilitlenir; taşıyıcının yanında dur."),
        "Viego": ("atak iyilesme fiziksel gec", "Düşen takım arkadaşının bedenini alır; önce onu hedefleyin."),
        "Volibear": ("erken tank cc", "Erken bire birde güçlü; ikinci W ısırığından önce çekil."),
        "Warwick": ("erken iyilesme atak", "Canı azalınca güçlenir; düşük canla ormanında gezme."),
        "XinZhao": ("erken fiziksel cc", "3. seviyede en güçlü bire birlerden; dövüşü reddet, karşı tarafta kamp topla."),
        "Zac": ("tank cc buyu iyilesme", "Uzaktan atlar; sıçrama noktalarına totem koy, parçalarına bas."),
        "Zed": ("dalis mobil fiziksel", "Gölgesinin yerini izle; W'si yokken kaçamaz."),
    },
    "TOP": {
        "Aatrox": ("erken iyilesme fiziksel", "Q'larının uç kısmı acıtır; içine ya da yana gir. İyileşmesine karşı eşya al."),
        "Akali": ("dalis mobil buyu", "Dumanı içindeyken vurma, dışarıda bekle; 6. seviyede dikkat."),
        "Ambessa": ("erken mobil fiziksel iyilesme", "Her yetenekten sonra atılır; enerjisi bitince takas et."),
        "Camille": ("dalis mobil fiziksel", "Duvar kancasını yana kaçarak boşa çıkar; duvar kenarında durma."),
        "Chogath": ("tank cc buyu", "Q'su gecikmeli; sürekli yön değiştir. Canın azalınca ultisi öldürür."),
        "Darius": ("erken fiziksel iyilesme", "Q'sunun dış halkasında kalma, içine gir. 5 kanama yükü olmadan uzaklaş; hayaleti varken uzun dövüşme."),
        "DrMundo": ("tank gec iyilesme", "Erken zayıf, geç oyunda ölmez. Baltasını minyonla kes; iyileşme azaltma al."),
        "Fiora": ("tankkiran gec atak iyilesme fiziksel", "Kontrolünü savuşturmasından (W) sonraya sakla; işaretli tarafını duvara ver."),
        "Gangplank": ("gec menzil fiziksel", "Varillerini vurup boz; erken üstüne git."),
        "Garen": ("erken tank fiziksel", "Q'suyla susturur, E'siyle döner: sessizken geri çekil. Canın azken ultisi öldürür."),
        "Gnar": ("menzil atak fiziksel", "Öfke çubuğu dolmak üzereyken duvardan uzak dur; küçükken üstüne git."),
        "Gragas": ("cc buyu", "Göbek darbesini minyonla kes; sarhoşluk azaltması varken takas etme."),
        "Gwen": ("tankkiran gec buyu iyilesme", "4 yük toplamadan güçlü değil; kısa takaslarla erken bastır."),
        "Heimerdinger": ("menzil buyu", "Kuleleri dizdiği yerde dövüşme; ormancını çağır, dalgayı kulende tut."),
        "Illaoi": ("fiziksel iyilesme", "E'sini minyon arkasında boşa çıkar. Ulti atınca dövüşme, uzaklaş."),
        "Irelia": ("erken atak mobil iyilesme fiziksel", "Canı az minyonlar üzerinden atılır; 4 yük varken dövüşme."),
        "Jax": ("gec atak fiziksel", "E'si açıkken düz vuruş yapma, uzaklaş; sonra takas et."),
        "Jayce": ("erken menzil fiziksel", "Minyon arkasında dur; erken baskısını kule altında karşıla."),
        "Kayle": ("gec menzil atak", "6. seviyeye kadar çok zayıf; dalgayı dondurup minyona yaklaştırma."),
        "Kennen": ("menzil buyu cc", "3 işarette sersemletir; ikinci işaretten sonra çekil."),
        "Kled": ("erken fiziksel dalis", "Binekten düşünce hemen bitirmeye çalışma, geri binmesini engelle."),
        "KSante": ("tank cc mobil", "3. Q'su havaya savurur; yana kaç. Ultisinde dayanıklılığı düşer."),
        "Malphite": ("tank cc buyu", "Q'suyla yıpratır; büyü direnci al, ultisi varken toplu durmayın."),
        "Mordekaiser": ("buyu iyilesme erken", "E'sini yana kaçarak boşa çıkar; ultisinde kaç, dövüşme."),
        "Nasus": ("gec atak iyilesme", "Erken Q biriktirtme: dalgayı dondur, minyona yaklaşınca vur."),
        "Olaf": ("erken atak iyilesme fiziksel", "Yere düşen baltasını almasını engelle; canı azken daha tehlikeli."),
        "Ornn": ("tank cc buyu", "Kırılgan yapan W'sinden sonra kontrol yeme; dalgayı itip takımına git."),
        "Pantheon": ("erken dalis fiziksel cc", "Kalkanına önden vurma; geç oyunda etkisi azalır, erken ölme yeter."),
        "Poppy": ("tank cc fiziksel", "Duvar kenarında durma; kalkanını yerden almasına izin verme."),
        "Quinn": ("menzil atak fiziksel", "Üstüne atlayınca iter; çalıdan yaklaş ve ormancını çağır."),
        "Renekton": ("erken fiziksel cc", "Öfkesi 50'yi geçince takas etme; geç oyunda etkisi azalır."),
        "Riven": ("erken mobil fiziksel cc", "3. Q'sundan sonra yetenekleri dolana kadar takas et."),
        "Rumble": ("erken buyu menzil", "Alevinin menzilinden çık; aşırı ısınınca yetenek kullanamaz, o an gir."),
        "Sett": ("erken atak fiziksel", "W'sinin orta çizgisinden yana kaç; dolu çubukla uzun dövüşme."),
        "Shen": ("tank cc", "Kılıcının alanında düz vuruşun boşa gider; ultisiyle ayrılınca kuleye baskı kur."),
        "Singed": ("tank buyu mobil", "Peşinden koşma; dalgayı temizle ve hedeflere git."),
        "Sion": ("tank cc fiziksel", "Q'sunu kontrolle kes ya da yana kaç; dalgayı kulene yakın tut."),
        "TahmKench": ("tank cc iyilesme buyu", "Diliyle 3 yük olunca sersemletir; kısa takas yap ve geri çekil."),
        "Teemo": ("menzil buyu atak", "Körleyince düz vuruş yapma; Tarayıcı ile mantarları aç."),
        "Trundle": ("tankkiran erken atak fiziksel iyilesme", "Alanından çık, uzun dövüşme; tanksan ultisi direncini çalar."),
        "Tryndamere": ("gec atak fiziksel mobil", "Ultisi 5 saniye ölmesini engeller; kontrolünü o an için sakla."),
        "Udyr": ("erken tank mobil", "Kısa takaslarda güçlü; menzil ve yavaşlatma ile karşıla."),
        "Urgot": ("menzil fiziksel tank", "E'sini yana kaçarak boşa çıkar; canın %25 altına inerse ultisi bitirir."),
        "Vayne": ("tankkiran menzil atak mobil fiziksel", "Duvar kenarında durma; çalıdan yaklaş, tek kombo için bekle."),
        "Vladimir": ("gec buyu iyilesme menzil", "Erken zayıf; havuzu yokken üstüne git."),
        "Volibear": ("erken tank cc", "Aynı hedefe ikinci ısırığı iyileştirir; ilk ısırıktan sonra çekil."),
        "Warwick": ("erken iyilesme atak", "Canı azalınca daha çok iyileşir; düşük canına aldanma."),
        "Yasuo": ("atak mobil fiziksel", "Dalgan büyükken etrafında rahat atılır; minyonların arasında dövüşme."),
        "Yone": ("atak mobil fiziksel gec", "E'si bitince başladığı yere döner; orada bekle."),
        "Yorick": ("fiziksel iyilesme gec", "Gulyabanileri temizle; duvarını içeriden vurup kır."),
    },
    "MIDDLE": {
        "Ahri": ("mobil buyu", "Cazibesini minyon arkasında durarak engelle; ultisi varken onu kovalama."),
        "Akali": ("dalis mobil buyu", "Dumanının içinde görünmez, dışarıda bekle. Halkanın dışına çıkınca güçlenen vuruşu gelir."),
        "Akshan": ("menzil atak fiziksel mobil", "Görünmez gezer; koridordan kaybolunca hemen uyar. Sallanırken kontrol et."),
        "Anivia": ("gec buyu cc menzil", "Q'su yavaş gelir, yana kaç. Yumurtası varken bitirmek için hasarını sakla."),
        "Annie": ("dalis buyu cc", "4 yük topladığında sersemletir; çubuğu doluyken menziline girme."),
        "AurelionSol": ("gec buyu menzil", "Erken zayıf ve yavaş; ilk seviyelerde üstüne git, geç oyuna bırakma."),
        "Aurora": ("mobil buyu", "Q'su geri dönerken de vurur; dönüş çizgisinden çık."),
        "Azir": ("gec menzil buyu", "Askerlerinin yanında durma; erken zayıf olduğu dönemde takas et."),
        "Cassiopeia": ("erken buyu", "Zehirlenmişken yakınında kalma. Ultisi gelirken sırtını dön."),
        "Corki": ("menzil gec", "Uzaktan yıpratır; roketlerini minyon arkasında karşıla."),
        "Diana": ("dalis buyu", "Q'su isabet etmezse atlaması boşa gider; önce onu yana kaçarak kaçır."),
        "Ekko": ("dalis mobil buyu", "Q'su dönerken de vurur. Ultisi eski yerine döndürür, gölgesinin yanında durma."),
        "Ezreal": ("menzil mobil fiziksel", "Q'su minyonda durur; arkasında kal, atlaması yokken üstüne git."),
        "Fizz": ("dalis mobil buyu", "E'si yokken takas et. Köpek balığı ultisini yana ya da sıçrayarak boşa çıkar."),
        "Galio": ("tank cc buyu", "Koridorda öldürmesi zor; ultiyle başka koridora gidince hemen uyar."),
        "Hwei": ("menzil buyu cc", "Yetenekleri tahmin ister; sürekli yön değiştir, yakınına girince zorlanır."),
        "Irelia": ("erken mobil atak iyilesme fiziksel", "Canı az minyonlar üzerinden atılır; pasifi doluyken dövüşme."),
        "Kassadin": ("gec mobil buyu dalis", "6. seviyeden önce çok zayıf: o dönemde CS'ini boz. Sonrasında onu takip etme, takımla oyna."),
        "Katarina": ("dalis mobil buyu", "Hançerlerinin düştüğü yerde durma; kontrolünü ultisine sakla."),
        "Leblanc": ("erken dalis mobil buyu", "Atıldığı yere geri döner; dönüş noktasına yetenek at. Zinciri uzaklaşınca kopar."),
        "Lissandra": ("cc buyu", "E'siyle nereye geleceğini görürsün, oradan uzaklaş. Yakınında durursan köklenirsin."),
        "Lux": ("menzil buyu cc", "Q'su en fazla iki kişiyi tutar; iki minyonun arkasında dur."),
        "Malzahar": ("cc buyu gec", "Kalkanını küçük bir vuruşla kırıp sonra gir. Ultisini kesecek kontrol için takımına yakın dur."),
        "Mel": ("menzil buyu", "Mermi yeteneklerini geri yansıtır; onu bitirene kadar büyük yeteneğini sakla."),
        "Naafiri": ("dalis fiziksel erken", "Düz çizgide atılır; aranıza minyon al."),
        "Neeko": ("cc buyu", "Kılık değiştirir; koridorda tek başına gelen 'dostuna' dikkat. E'si minyonlardan geçince güçlenir."),
        "Orianna": ("menzil buyu", "Onu değil topunu izle; topun üstünde ve yanında durma."),
        "Pantheon": ("erken dalis fiziksel cc", "Erken çok güçlü; ilk seviyelerde CS bırakmak ölmekten iyidir."),
        "Qiyana": ("dalis mobil fiziksel", "Duvar ve nehir kenarında dövüşme, ultisi orada patlar."),
        "Ryze": ("gec buyu", "Kökü tek hedefe kilitlenir; kısa menziline girmeden vur."),
        "Smolder": ("gec menzil fiziksel", "Yük topladıkça güçlenir; erken baskı kur, bedava CS verme."),
        "Swain": ("buyu iyilesme cc", "Ultisi açıkken yanında kalma. Kökü dönüş yolunda da tutar."),
        "Sylas": ("dalis buyu iyilesme", "Canı azken iyileşmesi artar; E zincirini minyon arkasında karşıla. Ultini çalar."),
        "Syndra": ("menzil buyu cc", "Yerdeki kürelerle aynı çizgide durma; sersemletme oradan gelir."),
        "Taliyah": ("menzil buyu", "Koridoru itip gezer; kaybolunca uyar. Taş tarlasında atılma."),
        "Talon": ("dalis mobil fiziksel", "Üç yükten sonra kanatır; duvar atlayarak gezer, kaybolunca hemen uyar."),
        "Tristana": ("erken menzil atak fiziksel", "Bombası üstündeyken uzaklaş; atlaması yenilenmeden takas et."),
        "TwistedFate": ("menzil buyu cc", "Sarı kart sersemletir. 6'dan sonra ultiyle gezer; kaybolunca yan koridorları uyar."),
        "Veigar": ("gec buyu cc", "Kafesinin kenarına dokunma, içinde bekle ya da çıkmasını bekle. Canı azaltmadan ultisi yeter."),
        "Velkoz": ("menzil buyu", "Hareketsiz; yakınına girince kaçamaz. Q'su dik açıyla ikiye ayrılır."),
        "Vex": ("buyu cc", "Atıldığında seni korkutur; pasifi doluyken atlama."),
        "Viktor": ("gec buyu menzil", "Lazer çizgisinden yana kaç; yerçekimi alanında kalma."),
        "Vladimir": ("gec buyu iyilesme", "Erken zayıf; havuzu yokken üstüne git, iyileşme azaltma al."),
        "Xerath": ("menzil buyu", "Hareketsiz; yana yürüyerek kaç, sersemletmesi boşa gidince üstüne git."),
        "Yasuo": ("mobil atak fiziksel", "Duvarı mermileri durdurur; önce onu harcat. Minyon dalgası büyükken dövüşme."),
        "Yone": ("mobil atak fiziksel gec", "E'si bitince başladığı yere döner; hasarını o noktaya sakla."),
        "Zed": ("dalis mobil fiziksel", "W gölgesi yokken kaçamaz, o an takas et. Ultisinden sonra arkanda belirir."),
        "Ziggs": ("menzil buyu", "Uzaktan iter; bombaları yavaştır, yana kaç ve ormancını çağır."),
        "Zoe": ("menzil buyu dalis", "Uyku balonunu minyon arkasında karşıla; uyursan büyük hasar gelir."),
    },
    "BOTTOM": {
        "Aphelios": ("gec atak fiziksel", "Silahına bak: mor silahla köklüyor, kırmızıyla iyileşiyor. Kaçışı yok, yakalandığında ölür."),
        "Ashe": ("menzil atak fiziksel cc", "Kaçışı yok ama sürekli yavaşlatır; ultisinin geldiği yönü izle."),
        "Caitlyn": ("erken menzil atak fiziksel", "Menzili en uzunlardan; tuzağa basma, ağı yokken üstüne git."),
        "Corki": ("menzil fiziksel gec", "Uzaktan yıpratır; roketlerini minyon arkasında karşıla."),
        "Draven": ("erken atak fiziksel", "Baltalarının düştüğü yere yetenek at. Erken takas etme; öldürürse fark hızla açılır."),
        "Ezreal": ("menzil mobil fiziksel", "Q'su minyonda durur; minyon arkasında kal. Atlaması yokken üstüne git."),
        "Jhin": ("menzil fiziksel cc", "Dördüncü mermisinde geri çekil, doldururken takas et. İşaretliysen kökünden kaç."),
        "Jinx": ("gec menzil atak fiziksel", "Kaçışı yok; erken baskı kur. Öldürme alınca hızlanır, dövüşü o an bırak."),
        "Kaisa": ("gec dalis atak", "5 yükte patlatır; tek hedefe yakınken güçlü. Minyonların yanında durarak Q hasarını dağıt."),
        "Kalista": ("erken atak mobil fiziksel", "Mızrak biriktirip koparır; uzun takas yapma. Her vuruşta zıplar, yavaşlat."),
        "KogMaw": ("gec atak menzil", "Hiç kaçışı yok; W'si bitince üstüne git."),
        "Lucian": ("erken atak mobil fiziksel", "Kısa menzilli ve erken güçlü; atılması yokken takas et."),
        "MissFortune": ("erken menzil fiziksel", "Q'su minyondan seker; canı az minyonun arkasında durma. Ultisini kontrolle kes."),
        "Nilah": ("dalis atak fiziksel iyilesme", "Yakın dövüşçü: seviye 6'dan önce uzaktan yıprat. W'sindeyken düz vuruşun boşa gider."),
        "Samira": ("dalis atak mobil fiziksel iyilesme", "S rütbesine ulaşmadan kontrol et; ultisine kontrolünü sakla. W'si mermileri keser."),
        "Sivir": ("gec atak fiziksel", "Kalkanı tek yeteneği siler; önce küçük yeteneğinle harcat."),
        "Smolder": ("gec menzil fiziksel", "Yük topladıkça güçlenir; ilk 15 dakikada baskı kur, bedava CS verme."),
        "Tristana": ("erken atak mobil fiziksel dalis", "2-3. seviyede üstüne atlar; bombası üstündeyken geri çekil."),
        "Twitch": ("gec dalis atak fiziksel", "Kaybolduysa görünmez gelebilir: kontrol totemi al, tek başına durma."),
        "Varus": ("menzil atak fiziksel cc", "Kaçışı yok; oku doldururken yana kaç, ultisinden sonra toplu durmayın."),
        "Vayne": ("gec atak mobil fiziksel tankkiran", "Kısa menzilli; erken uzaktan yıprat, duvar kenarında durma."),
        "Xayah": ("atak fiziksel cc", "Yerdeki tüylerle aranda çizgi bırakma; geri çağırınca kökler."),
        "Yunara": ("gec atak fiziksel", "Ultisi açıkken yetenekleri güçlenir; o sürede geri çekil, bitince dövüş."),
        "Zeri": ("gec mobil atak", "Ultisi uzun dövüşte hızlandırır; kısa takas yap, uzatma."),
        "Ziggs": ("menzil buyu", "Kuleleri hızlı yıkar; bombalarından yana kaç, üstüne git."),
    },
    "UTILITY": {
        "Alistar": ("kanca tank cc", "Önce üstüne atlayıp havaya kaldırır; kombosu yokken takas et."),
        "Bard": ("cc iyilesme", "Q'su ikinci hedefe ya da duvara çarparsa sersemletir; duvar ve minyonla hizalanma."),
        "Blitzcrank": ("kanca cc tank", "Hep minyon arkasında dur. Kancası boşa gittiyse takas zamanı."),
        "Brand": ("menzil buyu", "Yanarken sersemletir; iki kişi yan yana durmayın, ultisi seker."),
        "Braum": ("koruyucu tank cc", "4 vuruşta sersemletir; ilk vuruştan sonra uzaklaş. Kalkanı mermileri keser."),
        "Janna": ("koruyucu cc", "Kasırgasını doldururken yana kaç; atlayanı ultisiyle iter."),
        "Karma": ("menzil koruyucu buyu", "Erken çok yıpratır; Q'su ilk hedefte patlar, minyondan uzakta ya da arkasında dur."),
        "Leona": ("kanca cc tank", "E'si minyonlardan geçer, yana kaç. Girdiyse geri çıkamaz; onu değil taşıyıcısını vur."),
        "Lulu": ("koruyucu cc", "Dönüştürmesi atlayanı durdurur; önce onu harcat ya da onu hedef al."),
        "Lux": ("menzil buyu cc", "Q'su iki hedefe kadar gider; iki minyonun arkasında dur, kaçışı yok."),
        "Maokai": ("kanca cc tank", "Çalılardaki fidanlara dikkat; ultisinde yana kaç."),
        "Milio": ("koruyucu iyilesme menzil", "Ultisi kontrolleri siler; önemli kontrolünü ondan sonra kullan."),
        "Morgana": ("cc buyu koruyucu", "Kara kalkanı kontrolünü engeller; önce harcat. Q'sunu minyon arkasında karşıla."),
        "Nami": ("koruyucu iyilesme cc", "Baloncuğu yavaş düşer, yana kaç. Sonra kısa süre savunmasız."),
        "Nautilus": ("kanca cc tank", "Kancası duvara takılınca yaklaşır; minyon arkasında dur, ultisi tek hedefi kovalar."),
        "Neeko": ("cc buyu", "Kılık değiştirir; ultisi gizlice dolabilir, garip hareket eden dosttan uzaklaş."),
        "Pantheon": ("kanca erken fiziksel cc", "2-3. seviyede çok güçlü; bu dönemde geride dur."),
        "Poppy": ("tank cc", "Atılmaları W'siyle keser; duvar kenarında durma."),
        "Pyke": ("kanca dalis fiziksel mobil", "Canını yarının altına düşürme, ultisi bitirir. Kaybolduğunda diğer koridorları uyar."),
        "Rakan": ("kanca cc mobil", "Sıçradığı yerden çık; girişten sonra geri dönmesini beklemeden vur."),
        "Rell": ("kanca cc tank", "Atından inince yavaş ve savunmasız; girişi boşa giderse cezalandır."),
        "Renata": ("koruyucu cc", "Düşen taşıyıcısını kısa süre ayakta tutar; ultisinde birbirinizden uzak durun."),
        "Senna": ("menzil gec iyilesme fiziksel", "Çok kırılgan; ruh toplamasına izin verme, üstüne git."),
        "Seraphine": ("koruyucu menzil buyu cc", "Hareketsiz; çizgi halinde durmayın, ultisi uzar."),
        "Sona": ("koruyucu iyilesme gec", "Çok kırılgan ve erken zayıf; ilk seviyelerde baskı kur."),
        "Soraka": ("koruyucu iyilesme menzil", "İyileşme azaltma al ve önce onu hedefle; Q isabeti olmadan canı biter."),
        "Swain": ("buyu cc iyilesme", "Kökü dönüş yolunda tutar; yana kaç, ultisinin içinde kalma."),
        "TahmKench": ("tank cc koruyucu", "Taşıyıcısını yutup kurtarır; dilini minyon arkasında karşıla."),
        "Taric": ("koruyucu tank cc iyilesme", "Ultisi gecikmeli ölümsüzlük verir: o süre geri çekil, bitince dön."),
        "Thresh": ("kanca cc", "Kancayı minyon arkasında karşıla. Fenerine totem ya da kendin basarak ormancısını engelle."),
        "Velkoz": ("menzil buyu", "Hareketsiz; yakınına girince kaçamaz. Çapraz gelen Q'suna dikkat."),
        "Xerath": ("menzil buyu", "Hareketsiz; yana yürü, sersemletmesi boşa gidince üstüne git."),
        "Yuumi": ("koruyucu iyilesme gec", "Erken çok zayıf; bağlı olduğu taşıyıcıya baskı kur."),
        "Zilean": ("koruyucu menzil buyu", "Çift bombası sersemletir; ilk bomba üstündeyken uzaklaş. Diriltmesi varken hedefi değiştir."),
        "Zyra": ("menzil buyu cc", "Tohumlarının üstüne basarak yok et; kökünden yana kaç."),
    },
}

# Rol geneli ipuçları: rakip etiketi -> ne yapmalı
IPUCU = {
    "JUNGLE": {
        "erken": "İlk iki turda bire birden kaçın: ormanının girişine totem koy, onun göründüğü yerin tersinde kamp ya da baskın al.",
        "gec": "Zamanı senin lehine kullan: ilk 10 dakikada baskın, ejder ve ormanına girme fırsatlarını değerlendir.",
        "dalis": "Taşıyıcının yanında dur; kontrolünü saldırıya değil, onun atlayışına sakla.",
        "iyilesme": "İkinci eşyana kadar iyileşme azaltan bir parça al.",
        "tank": "Onu değil arkasındaki taşıyıcıyı hedefle; hedef yarışında Çarp'ını sakla.",
        "cc": "Dar geçitlerde toplu durmayın; dayanıklılık veren ayakkabıyı düşün.",
    },
    "TOP": {
        "erken": "İlk 6 seviyede hedefin öldürmek değil CS: dalgayı kulene yakın tut, önce o yeteneğini harcasın.",
        "gec": "Erken baskı kur ama ormancısını totemle görmeden itme.",
        "menzil": "Minyon için can verme; dalga sana gelsin, ormancına baskın için uygun koridor hazırla.",
        "iyilesme": "Uzun takas yapma; iyileşme azaltan parçayı erken al.",
        "dalis": "6. seviyeden sonra canın yarının altındayken koridorda kalma.",
        "tank": "Öldürmeye çalışma: dalgayı it, hedefler için takımına katıl.",
    },
    "MIDDLE": {
        "dalis": "Canını yarının üstünde tut, minyonlarının gerisinde kal; 6. seviyeden sonra kaçışını hücum için harcama.",
        "mobil": "Koridordan kaybolunca hemen uyar; peşinden körlemesine gitme, dalgayı itip kuleye baskı kur.",
        "menzil": "Düz çizgide yürüme. Ormancına uygun koridor bırak: hareketsiz büyücüler baskına dayanamaz.",
        "erken": "İlk 6 seviyede CS yeter; takası onun yeteneği boşa gidince yap.",
        "gec": "Erken baskı kur ve gezerek diğer koridorları öne geçir.",
        "iyilesme": "Uzun takas yapma; iyileşme azaltan parçayı erken al.",
    },
    "BOTTOM": {
        "erken": "İlk 3 seviyede geride dur; 2. seviyeye önce onlar gelecekse çekil. CS kaybetmek ölmekten iyidir.",
        "menzil": "Uzaktan yıpranıyorsan kule yakınında topla; ormancını çağırıp üstüne gidin.",
        "dalis": "Kaçışını ve sıçramanı onun atlayışına sakla; destekçinin yanından ayrılma.",
        "kanca": "Sürekli minyonların arkasında dur; çalıya totem koymadan öne çıkma.",
        "gec": "İlk iki eşyasına kadar öne geç: ejder ve kule için dövüş ara.",
        "koruyucu": "Kalkan ve iyileşmesi harcandıktan sonra takas et.",
        "iyilesme": "İyileşme azaltan parçayı erken al.",
    },
    "UTILITY": {
        "kanca": "Nehir ve koridor çalılarını totemle açık tut; taşıyıcının önünde, minyonların arkasında dur.",
        "menzil": "Uzun süre bakışma: ya çalıdan üstüne gidin ya da menzilinden çıkın.",
        "koruyucu": "Uzun dövüşte onlar kazanır; ani ve kısa giriş yapın, ya da önce desteği hedefleyin.",
        "erken": "İlk 3 seviyede öne çıkma; 2. seviye yarışında geride kaldıysanız geri çekilin.",
        "gec": "Erken oyunda baskı kur ve ejderleri al.",
        "iyilesme": "Taşıyıcına iyileşme azaltan parça almasını hatırlat ya da sen al.",
    },
}

# Rakip belli değilken seçilebilecek, kötü eşleşmede bile takıma yarayan şampiyonlar
GUVENLI = {"Amumu", "JarvanIV", "Shen", "Malphite", "Ahri", "Malzahar", "Ashe", "Tristana", "Leona", "Braum"}

# {K}: menzilli rakibe karşı SecondWind, diğerlerine karşı BonePlating
# iyi / kotu: rakip etiketleri; rün sayfası: (ad, ne zaman, ana ağaç, 4 rün, yan ağaç, 2 rün)
HAVUZ = {
    "JUNGLE": {
        "Ivern": {
            "iyi": {"gec": "Baskı kuramayan rakibe karşı rahat kamp toplarsın",
                    "tank": "Kalkanların taşıyıcını uzun dövüşte ayakta tutar"},
            "kotu": {"erken": "Kampta yakalanırsan bire birde kaybedersin"},
            "plan": "Kalkanı hasarı yiyecek kişiye, kökü ise ancak garantiyken kullan. Çalını hedefin girişine koy. Yalnız gezme: gücün takım arkadaşından gelir.",
            "sayfa": [("Koruyucu", "Takımında iyi bir taşıyıcı varsa", "Sorcery", "SummonAery ManaflowBand Transcendence Waterwalking", "Resolve", "FontOfLife Revitalize"),
                      ("Hızlı", "Rakip ormanına giriyorsa, kaçabilmek için", "Sorcery", "PhaseRush NimbusCloak Celerity Waterwalking", "Inspiration", "MagicalFootwear CosmicInsight")]},
        "Amumu": {
            "iyi": {"atak": "E'n düz vuruşları azaltır", "dalis": "Üstüne gelen hedefi kontrolde tutarsın",
                    "fiziksel": "Pasif fiziksel hasar azaltman var"},
            "kotu": {"erken": "6. seviyeden önce zayıfsın", "mobil": "Sargını kaçırması kolay",
                     "tankkiran": "Dayanıklılığın ona karşı işe yaramaz"},
            "plan": "6'ya kadar tam temizlik yap, sonra ultiyle iki kişiyi yakala. İlk sargıyı yaklaşmak, ikinciyi kaçışı kesmek için kullan; ikisini birden harcama.",
            "sayfa": [("Dayanıklı", "Takımın önünde duracaksan", "Resolve", "Aftershock FontOfLife Conditioning Unflinching", "Inspiration", "MagicalFootwear CosmicInsight"),
                      ("Hasar", "Takımda büyü hasarı eksikse", "Precision", "Conqueror Triumph LegendHaste LastStand", "Resolve", "Conditioning Overgrowth")]},
        "JarvanIV": {
            "iyi": {"gec": "3. seviyede baskına çıkıp erken fark açabilirsin", "menzil": "Bayrak-mızrakla mesafeyi kapatırsın"},
            "kotu": {"tank": "Dayanıklı ön safı delmekte zorlanırsın", "mobil": "Ultinden atlayıp çıkabilir"},
            "plan": "3 kampla erken baskın ara. Önce yürüyerek yaklaş, bayrağı kaçışını kesecek yere at; ultini kaçış yeteneği harcandıktan sonra kullan.",
            "sayfa": [("Dayanıklı", "Uzun dövüş ve güçlü erken rakip", "Precision", "Conqueror Triumph LegendAlacrity LastStand", "Resolve", "Conditioning Unflinching"),
                      ("Baskın", "Rakip takım kırılgansa", "Domination", "Electrocute SuddenImpact GrislyMementos RelentlessHunter", "Inspiration", "MagicalFootwear CosmicInsight")]},
        "Diana": {
            "iyi": {"gec": "Hızlı temizliğinle deneyim farkı açarsın", "menzil": "6'dan sonra arka safa atlarsın"},
            "kotu": {"erken": "6. seviyeden önce bire birde zayıfsın", "cc": "Atladıktan sonra kontrol yersen çıkamazsın"},
            "plan": "6'ya kadar temizlik önceliğin; riskli dövüşü reddet. Q isabet etmeden E ile atlama. Takım savaşına ilk giren değil, kontrol harcandıktan sonra giren ol.",
            "sayfa": [("Uzun dövüş", "Rakipte dayanıklı şampiyon varsa", "Precision", "Conqueror Triumph LegendAlacrity LastStand", "Resolve", "Conditioning Overgrowth"),
                      ("Patlama", "Rakip takım kırılgansa", "Domination", "Electrocute SuddenImpact GrislyMementos TreasureHunter", "Precision", "Triumph LegendAlacrity")]},
    },
    "TOP": {
        "Malphite": {
            "iyi": {"atak": "E'n saldırı hızını düşürür", "fiziksel": "Zırhın yüksek"},
            "kotu": {"buyu": "Zırhın büyü hasarına işlemez", "iyilesme": "Yıpratman boşa gider",
                     "tankkiran": "Dayanıklılığın ona karşı işe yaramaz"},
            "plan": "Q ile uzaktan yıprat, manan bitmesin. 6'dan sonra tek başına öldürmeye değil, ultiyle takım savaşı başlatmaya oyna.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Resolve", "GraspOfTheUndying ShieldBash {K} Overgrowth", "Sorcery", "ManaflowBand Transcendence"),
                      ("Yıpratma", "Rakip sana yaklaşamıyorsa", "Sorcery", "ArcaneComet ManaflowBand Transcendence Scorch", "Resolve", "{K} Overgrowth")]},
        "Shen": {
            "iyi": {"atak": "W'n düz vuruşları tamamen engeller", "dalis": "Kontrolün ve kalkanınla karşılarsın"},
            "kotu": {"buyu": "W'n büyüleri engellemez", "menzil": "Yaklaşmadan can kaybedersin",
                     "tankkiran": "Dayanıklılığın ona karşı işe yaramaz"},
            "plan": "Q'yu rakibin içinden çekip kısa takas yap. 6'dan sonra haritayı izle: ultin, koridorda öldürmekten daha değerli.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Resolve", "GraspOfTheUndying ShieldBash {K} Overgrowth", "Inspiration", "BiscuitDelivery CosmicInsight"),
                      ("Baskı", "Koridoru kazanabiliyorsan", "Resolve", "GraspOfTheUndying Demolish {K} Overgrowth", "Precision", "Triumph LegendAlacrity")]},
        "Volibear": {
            "iyi": {"atak": "Yakın dövüşe girene karşı güçlüsün", "dalis": "Üstüne atlayanı sersemletip döversin"},
            "kotu": {"menzil": "Yaklaşmadan yıpranırsın", "tank": "Uzun dövüşte öldüremezsin"},
            "plan": "W ile işaretle, ikinci W için bekle: iyileşmen oradan gelir. Q hazır değilken dövüş başlatma. Bire birde ölmemek için ilk ısırıktan sonra canları kıyasla.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Resolve", "GraspOfTheUndying ShieldBash {K} Overgrowth", "Precision", "Triumph LegendAlacrity"),
                      ("Saldırgan", "Rakip yakın dövüşçü ve kırılgansa", "Precision", "PressTheAttack Triumph LegendAlacrity LastStand", "Resolve", "{K} Overgrowth")]},
        "Gwen": {
            "iyi": {"tank": "Can yüzdesine göre hasar verirsin", "menzil": "W'n alan dışından gelen saldırıları engeller"},
            "kotu": {"erken": "İki eşyadan önce zayıfsın"},
            "plan": "4 yük toplamadan Q kullanma. İlk iki eşyaya kadar CS öncelikli; o ana kadar öldürme arama.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Precision", "Conqueror PresenceOfMind LegendAlacrity LastStand", "Resolve", "{K} Overgrowth"),
                      ("Büyüme", "Koridor kolaysa", "Precision", "Conqueror Triumph LegendAlacrity LastStand", "Inspiration", "MagicalFootwear BiscuitDelivery")]},
        "Teemo": {
            "iyi": {"atak": "Q'n düz vuruşu boşa çıkarır", "tank": "Yavaş rakibi zehirle yıpratırsın"},
            "kotu": {"dalis": "Üstüne atlayana karşı çok kırılgansın", "mobil": "Mesafeni kolay kapatır", "menzil": "Menzil üstünlüğün kaybolur"},
            "plan": "Körlemeyi rakibin düz vuruş anına sakla. İtmeden önce nehri mantarla ya da totemle kapat; ormancı baskını en büyük tehlikendir.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Sorcery", "SummonAery ManaflowBand Transcendence Scorch", "Resolve", "{K} Overgrowth"),
                      ("Saldırgan", "Rakip yavaş ve yakın dövüşçüyse", "Precision", "PressTheAttack PresenceOfMind LegendAlacrity CutDown", "Resolve", "{K} Overgrowth")]},
    },
    "MIDDLE": {
        "Ahri": {
            "iyi": {"menzil": "Ultinle hareketsiz rakibin üstüne gidebilirsin", "gec": "6'dan sonra gezip fark açarsın",
                    "dalis": "Cazibe ve ultinle atlayandan kaçarsın"},
            "kotu": {"tank": "Dayanıklı hedefi tek başına indiremezsin"},
            "plan": "Q'yu geri dönerken de isabet ettirecek açıda at. Cazibeyi (E) minyon yokken kullan. Dalgayı itip 6'dan sonra yan koridorlara git; ultini sadece girmek için değil çıkmak için de sakla.",
            "sayfa": [("Güvenli", "Rakip atlıyor ya da çok yıpratıyorsa", "Sorcery", "SummonAery ManaflowBand Transcendence Scorch", "Resolve", "{K} Overgrowth"),
                      ("Patlama", "Rakip kırılgansa", "Domination", "Electrocute TasteOfBlood GrislyMementos UltimateHunter", "Sorcery", "ManaflowBand Transcendence")]},
        "Galio": {
            "iyi": {"buyu": "Büyü hasarına karşı kalkanın var", "dalis": "Üstüne gelen hedefi kontrolde tutarsın"},
            "kotu": {"fiziksel": "Kalkanın fiziksel hasara karşı zayıf kalır", "tankkiran": "Dayanıklılığın ona karşı işe yaramaz"},
            "plan": "Dalgayı temizleyip haritayı izle: ultin, dövüşe giren takım arkadaşın için. Bire birde öldürme arama, girişi takımınla yap.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Resolve", "Aftershock ShieldBash {K} Overgrowth", "Inspiration", "BiscuitDelivery CosmicInsight"),
                      ("Hasar", "Takımda büyü hasarı eksikse", "Domination", "Electrocute CheapShot GrislyMementos UltimateHunter", "Resolve", "{K} Overgrowth")]},
        "Diana": {
            "iyi": {"menzil": "6'dan sonra hareketsiz rakibin üstüne atlarsın", "gec": "Erken seviye farkıyla bastırırsın"},
            "kotu": {"erken": "6. seviyeden önce menzilin kısa", "cc": "Atladıktan sonra kontrol yersen çıkamazsın"},
            "plan": "İlk seviyelerde Q ile CS topla. Q isabet edince E ile gir, W kalkanı açıkken takas et. Ormancın yoksa 6'dan önce zorlama.",
            "sayfa": [("Uzun dövüş", "Rakip dayanıklıysa ya da koridor zorsa", "Precision", "Conqueror PresenceOfMind LegendAlacrity LastStand", "Resolve", "{K} Overgrowth"),
                      ("Patlama", "Rakip kırılgansa", "Domination", "Electrocute SuddenImpact GrislyMementos TreasureHunter", "Precision", "PresenceOfMind LegendAlacrity")]},
        "Malzahar": {
            "iyi": {"mobil": "Ultin hareketli rakibi olduğu yerde tutar", "dalis": "Pasif kalkanın ilk girişi karşılar",
                    "gec": "Dalgayı sürekli iterek rahat bırakmazsın"},
            "kotu": {"menzil": "Uzaktan kalkanını kırıp yıpratır"},
            "plan": "E'yi ölmek üzere olan minyona at, yayılsın. Dalgayı it, kalkanın yenilenince öne çık. Ultini ormancın geldiğinde ya da en tehlikeli rakip için kullan.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Sorcery", "SummonAery ManaflowBand Transcendence Scorch", "Resolve", "{K} Overgrowth"),
                      ("Yıpratma", "Koridor kolaysa", "Sorcery", "ArcaneComet ManaflowBand Transcendence GatheringStorm", "Inspiration", "BiscuitDelivery CosmicInsight")]},
        "Lissandra": {
            "iyi": {"dalis": "Kökün ve ultin atlayanı durdurur", "atak": "Yakına gelen dövüşçüyü tutarsın"},
            "kotu": {"menzil": "Menzilin kısa, uzaktan yıpranırsın", "tank": "Dayanıklı hedefi indiremezsin"},
            "plan": "Q'yu minyonun içinden geçirerek vur. E'yi kaçış için sakla. Ultini tehlikede kendine, avantajlıyken rakibin taşıyıcısına kullan.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Sorcery", "SummonAery ManaflowBand Transcendence Scorch", "Resolve", "{K} Overgrowth"),
                      ("Patlama", "Rakip kırılgansa", "Domination", "Electrocute CheapShot GrislyMementos UltimateHunter", "Inspiration", "BiscuitDelivery CosmicInsight")]},
    },
    "BOTTOM": {
        "Ashe": {
            "iyi": {"gec": "Yavaşlatma ve menzilinle erken baskı kurarsın", "atak": "Yavaşlatarak düz vuruşçudan uzak durursun"},
            "kotu": {"dalis": "Hiç kaçışın yok", "kanca": "Yakalanırsan kurtulamazsın", "mobil": "Mesafeni kolay kapatır"},
            "plan": "Her vuruşta geri adım at, mesafe tek savunman. W ile yıprat, E ile ormancının yerini gör. Ultini uzaktan baskın başlatmak ya da üstüne geleni durdurmak için kullan.",
            "sayfa": [("Güvenli", "Rakip üstüne geliyorsa", "Precision", "LethalTempo PresenceOfMind LegendAlacrity CutDown", "Resolve", "{K} Overgrowth"),
                      ("Baskı", "Koridoru kazanabiliyorsan", "Precision", "PressTheAttack PresenceOfMind LegendAlacrity CoupDeGrace", "Inspiration", "MagicalFootwear BiscuitDelivery")]},
        "Jinx": {
            "iyi": {"tank": "Uzun dövüşte dayanıklı hedefi eritirsin", "koruyucu": "Roketlerin geniş alana vurur"},
            "kotu": {"dalis": "Kaçışın yok", "erken": "İki eşyadan önce zayıfsın", "kanca": "Yakalanırsan kurtulamazsın"},
            "plan": "Yakında makineli, uzakta roket kullan. İki eşyaya kadar CS öncelikli. Tuzakları (E) kendi önüne koy. Takım savaşında öne çıkma; ilk öldürmeden sonra hızlanıp bitir.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Precision", "LethalTempo Triumph LegendBloodline CutDown", "Resolve", "{K} Overgrowth"),
                      ("Büyüme", "Koridor sakinse", "Precision", "LethalTempo PresenceOfMind LegendBloodline CoupDeGrace", "Sorcery", "AbsoluteFocus GatheringStorm")]},
        "Jhin": {
            "iyi": {"gec": "Erken yetenek hasarınla öne geçersin", "menzil": "Kökün ve ultinle uzaktan karşılık verirsin"},
            "kotu": {"dalis": "Yakın dövüşte dört mermin yetmez", "tank": "Dayanıklı hedefe hasarın düşük", "mobil": "Yavaş vuruşun hareketliyi yakalayamaz"},
            "plan": "Dördüncü mermini şampiyona sakla. Takım arkadaşın vurduktan sonra W ile kökle. Mermi doldururken geri çekil; ultini dövüş başlatmak ya da kaçanı bitirmek için kullan.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Precision", "FleetFootwork PresenceOfMind LegendBloodline CoupDeGrace", "Resolve", "{K} Overgrowth"),
                      ("Patlama", "Rakipler kırılgansa", "Domination", "DarkHarvest SuddenImpact GrislyMementos TreasureHunter", "Sorcery", "Celerity GatheringStorm")]},
        "Tristana": {
            "iyi": {"kanca": "Atlayışın ve ultinle yakalanmaktan kurtulursun", "dalis": "Ultin atlayanı iter",
                    "gec": "Erken dövüşte güçlüsün"},
            "kotu": {"menzil": "Başta menzilin kısa"},
            "plan": "E'yi koyup üstüne vurarak patlat. Atlayışını (W) kaçış için say; öldürme garanti değilse öne atlama. 2-3. seviyede destekçinle birlikte dövüş ara.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Precision", "PressTheAttack Triumph LegendBloodline CutDown", "Resolve", "{K} Overgrowth"),
                      ("Saldırgan", "Destekçin dövüş başlatıyorsa", "Domination", "HailOfBlades SuddenImpact GrislyMementos TreasureHunter", "Precision", "Triumph LegendAlacrity")]},
        "Kaisa": {
            "iyi": {"tank": "Hasarın karışık, dayanıklı hedefe de işler", "menzil": "Ultinle uzaktaki kırılgana ulaşırsın"},
            "kotu": {"erken": "Eşya gelişimlerinden önce zayıfsın", "kanca": "Kısa menzilin seni yakalanma mesafesine sokar"},
            "plan": "Tek kalmış hedefe Q at, minyonların arasında hasar dağılır. Kontrol etkisi yükünü doldurur: destekçin tuttuktan sonra gir. Ultiyle atlamadan önce çıkış yolunu düşün.",
            "sayfa": [("Güvenli", "Koridor zorsa", "Precision", "PressTheAttack PresenceOfMind LegendAlacrity CutDown", "Resolve", "{K} Overgrowth"),
                      ("Saldırgan", "Destekçin kontrollüyse", "Domination", "HailOfBlades TasteOfBlood GrislyMementos TreasureHunter", "Precision", "PresenceOfMind LegendAlacrity")]},
    },
    "UTILITY": {
        "Blitzcrank": {
            "iyi": {"menzil": "Tek kanca kırılgan rakibi bitirir", "koruyucu": "Korunan hedefi takımından ayırırsın",
                    "gec": "Erken öldürmelerle oyunu hızlandırırsın"},
            "kotu": {"kanca": "Dayanıklı desteği çekmek takımına zarar verir", "tank": "Yanlış hedefi çekme riski yüksek"},
            "plan": "Kancayı hemen atma: durduğun yer bile baskı kurar. Çalıdan ya da rakip yetenek kullanırken at. Dayanıklı desteği çekme; kancan boşa gittiyse geri çekil.",
            "sayfa": [("Dayanıklı", "Rakip de dövüş başlatıyorsa", "Resolve", "Aftershock FontOfLife {K} Unflinching", "Inspiration", "HextechFlashtraption CosmicInsight"),
                      ("Yakalama", "Rakip kırılgansa", "Inspiration", "GlacialAugment HextechFlashtraption BiscuitDelivery CosmicInsight", "Resolve", "{K} Unflinching")]},
        "Leona": {
            "iyi": {"menzil": "Kırılgan rakibin üstüne kilitlenirsin", "gec": "Erken dövüşte öne geçirirsin",
                    "dalis": "Atlayanı üst üste kontrol edersin"},
            "kotu": {"koruyucu": "Girişini itip kalkanla boşa çıkarır"},
            "plan": "Önce W'yi aç, sonra E ile gir; girince çıkamazsın, taşıyıcının yetişebileceğinden emin ol. 2. seviyeye önce gelirseniz hemen dövüş.",
            "sayfa": [("Dayanıklı", "Çoğu koridorda", "Resolve", "Aftershock FontOfLife {K} Unflinching", "Inspiration", "HextechFlashtraption CosmicInsight"),
                      ("Takım", "Taşıyıcını korumak öncelikliyse", "Resolve", "Guardian FontOfLife {K} Overgrowth", "Precision", "Triumph LegendHaste")]},
        "Braum": {
            "iyi": {"kanca": "Kalkanın ve kontrolünle girişi karşılarsın", "dalis": "Taşıyıcına atlayanı durdurursun",
                    "fiziksel": "Mermileri kalkanınla kesersin"},
            "kotu": {"menzil": "Uzaktan yıpratana karşılık veremezsin"},
            "plan": "Q isabet edince taşıyıcın hemen vursun, 4 vuruşta sersemler. W ile taşıyıcının yanına atla, E'yi tehlikeli mermiye sakla. İlk giren değil, karşılayan ol.",
            "sayfa": [("Koruma", "Taşıyıcını korumak için", "Resolve", "Guardian ShieldBash {K} Unflinching", "Inspiration", "BiscuitDelivery CosmicInsight"),
                      ("Buzul", "Kaçan rakibi yakalamak için", "Inspiration", "GlacialAugment HextechFlashtraption BiscuitDelivery CosmicInsight", "Resolve", "{K} Unflinching")]},
        "Neeko": {
            "iyi": {"koruyucu": "Ani kontrolünle kalkan gelmeden vurursun", "tank": "Kökün dayanıklı girişi uzaktan durdurur"},
            "kotu": {"kanca": "Kırılgansın, yakalanırsan ölürsün", "dalis": "Üstüne atlayana dayanamazsın"},
            "plan": "E'yi minyonların içinden geçir, daha uzun kökler. Ultini kılık değiştirmişken ya da çalıda başlat, sıçrayarak gir. Koridorda uzaktan yıprat, önde durma.",
            "sayfa": [("Güvenli", "Rakip üstüne geliyorsa", "Sorcery", "SummonAery ManaflowBand Transcendence Scorch", "Resolve", "{K} Overgrowth"),
                      ("Patlama", "Rakip kırılgansa", "Domination", "Electrocute CheapShot DeepWard UltimateHunter", "Inspiration", "HextechFlashtraption CosmicInsight")]},
    },
}

# rol -> rakip -> koridorda ona karşı genelde iyi sayılan şampiyonlar (havuz dışı da olabilir); istatistik DEĞİL
KARSI = {rol: {r: k.split() for r, k in (s.split(":") for s in liste.strip().splitlines())} for rol, liste in {
    "TOP": """
Aatrox:Fiora Kled Jax Irelia Riven
Akali:Garen Malphite Kled Olaf Renekton
Ambessa:Poppy Jax Malphite Kennen Renekton
Camille:Jax Poppy Renekton Darius Malphite
Chogath:Fiora Gwen Vayne Trundle Darius
Darius:Quinn Vayne Kennen Kayle Teemo
DrMundo:Fiora Gwen Vayne Trundle Darius
Fiora:Malphite Kennen Quinn Poppy Pantheon
Gangplank:Irelia Camille Riven Kled MonkeyKing
Garen:Vayne Quinn Teemo Kayle Kennen
Gnar:Irelia Malphite Camille Yorick Kled
Gragas:Fiora Gwen Olaf Trundle Mordekaiser
Gwen:Kennen Quinn Tryndamere Riven Warwick
Heimerdinger:Yorick Irelia Olaf Sion Ornn
Illaoi:Mordekaiser Vayne Gwen Yorick Kennen
Irelia:Jax Volibear Sett Warwick Poppy
Jax:Malphite Kennen Garen Poppy Singed
Jayce:Irelia Malphite MonkeyKing Camille Kled
Kayle:Irelia Jayce Pantheon Riven MonkeyKing
Kennen:DrMundo Ornn Yasuo Irelia Chogath
Kled:Renekton Poppy Quinn Kennen Garen
KSante:Fiora Gwen Vayne Mordekaiser Aatrox
Malphite:Sylas Mordekaiser DrMundo Ornn Gwen
Mordekaiser:Fiora Olaf Vayne Gwen Yorick
Nasus:Darius Vayne Quinn Kled Teemo
Olaf:Vayne Quinn Jax Kennen Teemo
Ornn:Fiora Gwen Vayne Mordekaiser Yorick
Pantheon:Malphite Poppy Ornn Garen Illaoi
Poppy:Mordekaiser Darius Gwen Yorick Olaf
Quinn:Malphite Irelia MonkeyKing Pantheon Kled
Renekton:Vayne Quinn Kennen Illaoi Garen
Riven:Renekton Poppy Malphite Kennen Quinn
Rumble:Mordekaiser Olaf Irelia Yorick Jayce
Sett:Vayne Quinn Kennen Gwen Fiora
Shen:Mordekaiser Gwen Illaoi Darius Trundle
Singed:Teemo Vayne Kled Cassiopeia Kennen
Sion:Fiora Gwen Vayne Mordekaiser Yorick
TahmKench:Fiora Gwen Vayne Trundle Olaf
Teemo:Olaf Yorick Irelia Pantheon Jayce
Trundle:Vayne Quinn Kennen Teemo Jax
Tryndamere:Malphite Poppy Jax Quinn Teemo
Udyr:Vayne Quinn Fiora Kennen Gwen
Urgot:Fiora Mordekaiser Olaf Vayne Yorick
Vayne:Malphite Irelia MonkeyKing Jayce Pantheon
Vladimir:Irelia Kled Olaf Yasuo Pantheon
Volibear:Vayne Quinn Kennen Fiora Gwen
Warwick:Vayne Quinn Kennen Jax Darius
Yasuo:Renekton Malphite Pantheon Sett Volibear
Yone:Renekton Malphite Volibear Sett Pantheon
Yorick:Irelia Tryndamere Kled Trundle Sett
""",
    "MIDDLE": """
Ahri:Kassadin Fizz Vex Yasuo Malzahar
Akali:Galio Malzahar Vex Annie Diana
Akshan:Malphite Irelia Akali Vex Pantheon
Anivia:Kassadin Fizz Xerath Yasuo Talon
Annie:Xerath Syndra Orianna Anivia Ziggs
AurelionSol:Fizz Zed Talon Yasuo Irelia
Aurora:Malzahar Vex Kassadin Galio Annie
Azir:Irelia Kassadin Fizz Xerath Yasuo
Cassiopeia:Xerath Fizz Syndra Anivia Viktor
Corki:Irelia Akali Yasuo Pantheon Fizz
Diana:Vex Galio Malzahar Pantheon Annie
Ekko:Malzahar Galio Vex Diana Lissandra
Ezreal:Irelia Yasuo Malphite Akali Annie
Fizz:Malzahar Galio Pantheon Lissandra Vex
Galio:Cassiopeia Xerath Anivia Ziggs Azir
Hwei:Fizz Kassadin Yasuo Zed Irelia
Irelia:Vex Annie Lissandra Pantheon Malzahar
Kassadin:Zed Talon Pantheon Naafiri Tristana
Katarina:Galio Diana Lissandra Malzahar Annie
Leblanc:Galio Malzahar Kassadin Lissandra Vex
Lissandra:Xerath Syndra Orianna Ziggs Cassiopeia
Lux:Fizz Yasuo Zed Kassadin Katarina
Malzahar:Kassadin Zed Yasuo Xerath Talon
Mel:Fizz Kassadin Zed Yasuo Talon
Naafiri:Malphite Galio Annie Lissandra Pantheon
Neeko:Yasuo Fizz Kassadin Xerath Syndra
Orianna:Fizz Yasuo Zed Kassadin Irelia
Pantheon:Malphite Lissandra Anivia Vex Cassiopeia
Qiyana:Malphite Lissandra Galio Annie Pantheon
Ryze:Xerath Kassadin Fizz Syndra Cassiopeia
Smolder:Irelia Yasuo Akali Zed Naafiri
Swain:Cassiopeia Xerath Azir Kassadin Anivia
Sylas:Cassiopeia Vex Pantheon Anivia Malzahar
Syndra:Fizz Yasuo Kassadin Zed Irelia
Taliyah:Fizz Zed Yasuo Kassadin Xerath
Talon:Malphite Lissandra Pantheon Galio Annie
Tristana:Malphite Annie Irelia Pantheon Lissandra
TwistedFate:Fizz Kassadin Yasuo Zed Diana
Veigar:Fizz Xerath Yasuo Leblanc Syndra
Velkoz:Fizz Yasuo Zed Kassadin Talon
Vex:Xerath Cassiopeia Orianna Anivia Malzahar
Viktor:Fizz Kassadin Yasuo Zed Xerath
Vladimir:Kassadin Cassiopeia Fizz Yasuo Talon
Xerath:Fizz Yasuo Zed Kassadin Irelia
Yasuo:Pantheon Renekton Vex Annie Malzahar
Yone:Pantheon Vex Renekton Annie Lissandra
Zed:Malphite Lissandra Malzahar Galio Kayle
Ziggs:Fizz Yasuo Zed Kassadin Talon
Zoe:Fizz Yasuo Irelia Kassadin Galio
""",
    "JUNGLE": """
Amumu:Olaf Trundle Lillia Gwen Morgana
Belveth:Rammus Jax Warwick XinZhao Elise
Briar:Jax Rammus Poppy Udyr Trundle
Diana:LeeSin Elise XinZhao RekSai Olaf
Ekko:Poppy XinZhao LeeSin Olaf Elise
Elise:Olaf LeeSin Udyr Trundle Hecarim
Evelynn:LeeSin RekSai Nidalee Graves Elise
Fiddlesticks:LeeSin Nidalee Graves Shaco Elise
Gragas:Olaf Trundle Lillia Udyr Belveth
Graves:Rammus Jax LeeSin RekSai Malphite
Gwen:Elise LeeSin Graves RekSai Nidalee
Hecarim:Poppy Trundle Olaf Udyr Jax
Ivern:Shaco LeeSin Graves Kindred Nidalee
JarvanIV:Trundle Olaf Poppy Udyr Lillia
Jax:Elise LeeSin Volibear Trundle Udyr
Karthus:LeeSin Nocturne Graves Shaco Nidalee
Kayn:LeeSin Elise Graves XinZhao RekSai
Khazix:Rammus LeeSin RekSai Jax Trundle
Kindred:Rammus XinZhao Nocturne LeeSin JarvanIV
LeeSin:Udyr Trundle Poppy Olaf Rammus
Lillia:LeeSin XinZhao Nocturne Elise Kindred
Malphite:Lillia Gwen Amumu Trundle Diana
Maokai:Lillia Trundle Belveth Gwen Olaf
MasterYi:Rammus Jax Poppy Elise LeeSin
MonkeyKing:Trundle Olaf Poppy Udyr Lillia
Naafiri:Rammus Poppy Malphite JarvanIV Jax
Nidalee:Rammus Zac LeeSin Vi Olaf
Nocturne:Rammus Jax LeeSin Poppy Udyr
Nunu:Trundle Olaf Lillia Kindred Belveth
Olaf:Kindred Lillia Trundle Graves Jax
Pantheon:Trundle Poppy Udyr Rammus Malphite
Poppy:Lillia Trundle Karthus Gwen Udyr
Qiyana:Rammus Malphite LeeSin Poppy XinZhao
Rammus:Lillia Karthus Amumu Gwen Elise
RekSai:Rammus Trundle Udyr Poppy Jax
Rengar:Rammus LeeSin Poppy Jax Trundle
Sejuani:Trundle Olaf Lillia Belveth Gwen
Shaco:LeeSin Rammus Warwick Udyr RekSai
Shyvana:LeeSin Elise Trundle Olaf XinZhao
Sion:Trundle Lillia Belveth Gwen Olaf
Skarner:Olaf Trundle Lillia Belveth Gwen
Sylas:LeeSin Trundle Olaf XinZhao Elise
Taliyah:LeeSin Nocturne XinZhao Rengar Khazix
Talon:Rammus LeeSin Poppy Trundle Malphite
Trundle:Lillia Kindred Graves Jax Elise
Udyr:Lillia Kindred Graves Trundle Olaf
Vi:Poppy Trundle Rammus Udyr Jax
Viego:Rammus LeeSin Elise Jax Trundle
Volibear:Lillia Kindred Graves Trundle Olaf
Warwick:Trundle Kindred Graves Jax Olaf
XinZhao:Trundle Udyr Poppy Olaf Rammus
Zac:Trundle Olaf Lillia Kindred Belveth
Zed:Rammus LeeSin Poppy Malphite JarvanIV
""",
    "BOTTOM": """
Aphelios:Draven Lucian Samira Tristana Kalista
Ashe:Tristana Draven Lucian Samira Sivir
Caitlyn:Sivir Ashe Jhin Ziggs Lucian
Corki:Caitlyn Draven Lucian Ashe Kalista
Draven:Ashe Caitlyn Ziggs Varus MissFortune
Ezreal:Draven Sivir Caitlyn Kalista Ashe
Jhin:Draven Lucian Samira Tristana Sivir
Jinx:Draven Lucian Tristana Samira Kalista
Kaisa:Caitlyn Draven Ashe Varus Kalista
Kalista:Caitlyn Ashe Varus Ziggs MissFortune
KogMaw:Draven Tristana Lucian Samira Nilah
Lucian:Caitlyn Ashe Varus Ziggs Vayne
MissFortune:Sivir Samira Draven Ezreal Tristana
Nilah:Caitlyn Draven Ashe Ziggs Varus
Samira:Caitlyn Ashe Draven Ziggs Varus
Sivir:Draven Caitlyn Ashe Tristana Vayne
Smolder:Draven Lucian Caitlyn Samira Tristana
Tristana:Caitlyn Ashe Varus Draven Ziggs
Twitch:Draven Lucian Caitlyn Tristana MissFortune
Varus:Sivir Tristana Samira Draven Ezreal
Vayne:Caitlyn Draven Ashe Varus Ziggs
Xayah:Caitlyn Ashe Varus Ziggs Draven
Yunara:Draven Caitlyn Lucian Tristana Samira
Zeri:Draven Caitlyn Ashe Varus Lucian
Ziggs:Sivir Samira Tristana Draven Ezreal
""",
    "UTILITY": """
Alistar:Janna Morgana Braum Poppy Taric
Bard:Leona Nautilus Blitzcrank Pyke Rell
Blitzcrank:Morgana Leona Braum Alistar Taric
Brand:Pyke Nautilus Leona Blitzcrank Soraka
Braum:Brand Zyra Karma Morgana Velkoz
Janna:Lux Karma Xerath Brand Zyra
Karma:Blitzcrank Nautilus Soraka Sona Pyke
Leona:Morgana Janna Braum Alistar Taric
Lulu:Brand Zyra Xerath Karma Blitzcrank
Lux:Blitzcrank Pyke Nautilus Leona Rakan
Maokai:Morgana Janna Zyra Karma Braum
Milio:Blitzcrank Nautilus Pyke Brand Xerath
Morgana:Karma Zyra Xerath Lulu Brand
Nami:Blitzcrank Leona Nautilus Zyra Pyke
Nautilus:Morgana Braum Janna Alistar Taric
Neeko:Nautilus Pyke Morgana Soraka Blitzcrank
Pantheon:Janna Braum Morgana Lulu Taric
Poppy:Zyra Karma Brand Lux Morgana
Pyke:Leona Nautilus Alistar Braum Taric
Rakan:Poppy Morgana Janna Braum Zyra
Rell:Poppy Janna Morgana Braum Alistar
Renata:Karma Lux Zyra Xerath Brand
Senna:Pyke Nautilus Leona Blitzcrank Rakan
Seraphine:Blitzcrank Pyke Nautilus Leona Rakan
Sona:Blitzcrank Leona Nautilus Pyke Rakan
Soraka:Blitzcrank Nautilus Pyke Leona Brand
Swain:Soraka Morgana Xerath Janna Zyra
TahmKench:Janna Morgana Zyra Brand Velkoz
Taric:Zyra Brand Karma Xerath Lux
Thresh:Morgana Leona Braum Alistar Nautilus
Velkoz:Pyke Blitzcrank Nautilus Leona Rakan
Xerath:Pyke Blitzcrank Nautilus Leona Rakan
Yuumi:Blitzcrank Nautilus Leona Pyke Zyra
Zilean:Blitzcrank Pyke Nautilus Xerath Brand
Zyra:Pyke Blitzcrank Nautilus Leona Soraka
""",
}.items()}

# Havuzda ayrıntılı sayfası olmayan şampiyonlar için genel rün sayfaları (HAVUZ ile aynı biçim)
KALIP = {
    "fetih": ("Uzun dövüş", "Genel sayfa: uzun takaslara giren dövüşçüler için", "Precision", "Conqueror Triumph LegendAlacrity LastStand", "Resolve", "{K} Overgrowth"),
    "buyufetih": ("Uzun dövüş", "Genel sayfa: dövüşün içinde kalan büyücüler için", "Precision", "Conqueror PresenceOfMind LegendHaste LastStand", "Resolve", "{K} Overgrowth"),
    "kavrama": ("Kısa takas", "Genel sayfa: dayanıklı koridor şampiyonları için", "Resolve", "GraspOfTheUndying ShieldBash {K} Overgrowth", "Precision", "Triumph LegendAlacrity"),
    "artci": ("Dövüş başlatan", "Genel sayfa: kontrolle dövüş başlatanlar için", "Resolve", "Aftershock FontOfLife {K} Unflinching", "Inspiration", "BiscuitDelivery CosmicInsight"),
    "muhafiz": ("Koruyan", "Genel sayfa: takım arkadaşını koruyanlar için", "Resolve", "Guardian FontOfLife {K} Revitalize", "Inspiration", "BiscuitDelivery CosmicInsight"),
    "suikast": ("Patlama", "Genel sayfa: fiziksel hasarlı suikastçılar için", "Domination", "Electrocute SuddenImpact GrislyMementos TreasureHunter", "Precision", "Triumph CoupDeGrace"),
    "buyusuikast": ("Patlama", "Genel sayfa: büyü hasarlı suikastçılar için", "Domination", "Electrocute SuddenImpact GrislyMementos TreasureHunter", "Sorcery", "Transcendence Scorch"),
    "hasat": ("Toplayan", "Genel sayfa: düşük canlıyı bitirenler için", "Domination", "DarkHarvest SuddenImpact GrislyMementos TreasureHunter", "Sorcery", "AbsoluteFocus GatheringStorm"),
    "bicak": ("Hızlı başlangıç", "Genel sayfa: ilk vuruşlarıyla kazananlar için", "Domination", "HailOfBlades SuddenImpact GrislyMementos TreasureHunter", "Precision", "Triumph LegendAlacrity"),
    "yildiz": ("Uzaktan yıpratma", "Genel sayfa: uzun menzilli büyücüler için", "Sorcery", "ArcaneComet ManaflowBand Transcendence Scorch", "Inspiration", "BiscuitDelivery CosmicInsight"),
    "peri": ("Sık yıpratma", "Genel sayfa: sık vuran ve kalkan verenler için", "Sorcery", "SummonAery ManaflowBand Transcendence Scorch", "Inspiration", "BiscuitDelivery CosmicInsight"),
    "faz": ("Gir ve çık", "Genel sayfa: hızla mesafe ayarlayanlar için", "Sorcery", "PhaseRush ManaflowBand Celerity GatheringStorm", "Resolve", "{K} Overgrowth"),
    "israr": ("Kısa takas", "Genel sayfa: üç hızlı vuruş yapanlar için", "Precision", "PressTheAttack Triumph LegendAlacrity CoupDeGrace", "Resolve", "{K} Overgrowth"),
    "tempo": ("Sürekli vuruş", "Genel sayfa: saldırı hızına oynayanlar için", "Precision", "LethalTempo Triumph LegendAlacrity CutDown", "Resolve", "{K} Overgrowth"),
    "adim": ("Güvenli koridor", "Genel sayfa: koridorda ayakta kalmak isteyen nişancılar için", "Precision", "FleetFootwork PresenceOfMind LegendBloodline CoupDeGrace", "Sorcery", "AbsoluteFocus GatheringStorm"),
    "ilk": ("Altın toplama", "Genel sayfa: uzaktan ilk vuruşu yapanlar için", "Inspiration", "FirstStrike MagicalFootwear BiscuitDelivery CosmicInsight", "Sorcery", "ManaflowBand Transcendence"),
}
KALIP_SAMPIYON = {s: k for k, liste in {
    "fetih": "Aatrox Ambessa Belveth Briar Darius Fiora Garen Hecarim Irelia Jax JarvanIV Kled LeeSin Locke MasterYi MonkeyKing Mordekaiser Naafiri Nilah Olaf Pantheon Renekton Riven Sett Tryndamere Udyr Vi Viego Volibear XinZhao Yorick Zaahen",
    "buyufetih": "Cassiopeia Gwen Lillia Rumble Ryze Singed Swain Sylas Azir",
    "kavrama": "Camille Chogath DrMundo Gangplank Gnar Illaoi KSante Nasus Ornn Poppy Shen Sion TahmKench Trundle Urgot",
    "artci": "Alistar Amumu Galio Leona Malphite Maokai Nautilus Nunu Rammus Rell Sejuani Skarner Zac",
    "muhafiz": "Braum Rakan Renata Taric Thresh",
    "suikast": "Khazix Qiyana RekSai Talon Zed",
    "buyusuikast": "Ahri Akali Annie Aurora Diana Ekko Elise Evelynn Fizz Gragas Kassadin Katarina Leblanc Neeko Taliyah TwistedFate Zoe",
    "hasat": "Fiddlesticks Karthus Nidalee Shaco Shyvana",
    "bicak": "Pyke Rengar Tristana",
    "yildiz": "Anivia AurelionSol Bard Blitzcrank Brand Heimerdinger Hwei Lissandra Lux Malzahar Mel Morgana Orianna Seraphine Syndra Veigar Velkoz Vex Viktor Xerath Ziggs Zilean Zyra",
    "peri": "Ivern Janna Karma Lulu Milio Nami Sona Soraka Teemo Yuumi",
    "faz": "Vladimir",
    "israr": "Akshan Draven Kaisa Kalista Lucian MissFortune Quinn Samira Senna Vayne",
    "tempo": "Aphelios Ashe Jinx Kayle KogMaw Kindred Nocturne Twitch Varus Warwick Yasuo Yone Yunara Zeri Xayah",
    "adim": "Caitlyn Corki Graves Jhin Sivir",
    "ilk": "Ezreal Jayce Kayn Kennen Smolder",
}.items() for s in liste.split()}
KALIP_SINIF = {"Fighter": "fetih", "Tank": "artci", "Mage": "yildiz", "Assassin": "suikast", "Marksman": "israr", "Support": "peri"}  # yeni çıkan şampiyonlar
