<div align="center">

# LoL Koçu

**Maçı neyin kaybettirdiğini kendi maçlarından gösteren League of Legends koçu.**

[**Son sürümü indir**](https://github.com/TheMimet/LoL-Kocu/releases/latest) · [Neler yapıyor?](#neler-yapıyor) · [Kurulum](#kurulum) · [Sık sorulanlar](#sık-sorulanlar)

[![Son sürüm](https://img.shields.io/github/v/release/TheMimet/LoL-Kocu?label=s%C3%BCr%C3%BCm&color=3145f2)](https://github.com/TheMimet/LoL-Kocu/releases/latest)
![Windows](https://img.shields.io/badge/Windows-64%20bit-15140f)
![Davetli](https://img.shields.io/badge/kullan%C4%B1m-davet%20koduyla-ff4d27)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/ekran/genel-gece.jpg">
  <img src="docs/ekran/genel.jpg" alt="Genel bakış: kazanma oranı, KDA, maç başına ölüm, maç notu ve son 20 maçın form grafiği">
</picture>

</div>

İstatistik siteleri KDA'nı ve kazanma oranını söyler. LoL Koçu bir adım ileri gider: hangi hatayı tekrar ettiğini, o hata varken ne sıklıkla kaybettiğini ve bir sonraki maçta neye dikkat etmen gerektiğini gösterir. Bunu genel tavsiyelerle değil, **senin maçlarını dakika dakika inceleyerek** yapar.

Windows'ta çalışan Türkçe bir programdır. Küçük bir arkadaş grubu için yazıldı, bu yüzden kullanmak için davet kodu gerekir.

## Neler yapıyor?

### Maçtan önce: karşında kim var, ne oynamalısın?

Şampiyon seçimi açılınca program kendiliğinden bu sayfaya geçer. Koridor rakibini tahmin eder, ona karşı ipuçlarını gösterir, iki takımın hasar dengesini çıkarır ve en çok tekrarladığın hatayı hatırlatır.

![Maç öncesi: Vi karşısında ipuçları, takımların hasarı ve bu maçta dikkat edilecek hata](docs/ekran/once.jpg)

Ban sırası sana gelince LoL istemcisinin hemen yanında, tek bakışta okunacak büyüklükte **en uygun ban adayı** ve yedekleri belirir. Oynamak istediğin şampiyona, kendi kayıplarına ve yamaya göre seçilir. Aynı küçük pencere sonra sana uygun şampiyonları, kilitleyince rakibine dair kısa notu gösterir; Çarp'ı unuttuysan ya da takım arkadaşının istediği şampiyonu banlamak üzereysen uyarır. Ban ve seçim hep sende.

Önerilen her şampiyonun kartında rünler, yetenek sırası, eşyalar ve **hangi seviyelerde güçlü ya da zayıf olduğu** var. Yeterli maç olan şampiyonlarda eşyaların rakibin hasar türüne göre nasıl değiştiği de görünür. Rün sayfasını tek tıkla istemciye aktarabilirsin.

<details>
<summary><b>Şampiyon kartını gör</b></summary>
<br>

![Ivern kartı: seviye avantajı, yetenek önceliği, eşyalar ve rün sayfaları](docs/ekran/oneri.jpg)

</details>

### Maç yüklenirken: iki takım yan yana

On oyuncunun ligi, ustalığı, büyüleri ve temel rünü tek sayfada. Daha önce birlikte ya da karşı karşıya oynadıysan sonuçları da yazar. Adını gizleyen oyuncular gizli kalır.

<details>
<summary><b>Canlı maç sayfasını gör</b></summary>
<br>

![Canlı maç: iki takımın oyuncuları, ligleri ve ustalıkları](docs/ekran/canli.jpg)

</details>

İstersen bu bilgiler yükleme ekranında kartların üstünde de görünür. Oyun içindeyken köşede küçük bir panel hedefini, CS hızını, ölüm sayını, öldürmelere katılımını ve şampiyonunun o seviyede güçlü mü zayıf mı olduğunu gösterir. Sayıların yanında, kazandığın maçların aynı dakikasındaki ortalaman yazar.

### ARAM ve ARAM: Kargaşa

ARAM'ın kendi sayfası var; oradaki maçlar Sihirdar Vadisi analizine karışmaz. Koridor ve rol olmadığı için hasarın, **oynadığın şampiyondan o maçta beklenenle** kıyaslanır: tank oynarken az vurmak hata sayılmaz. Dövüşte ilk ölen olmak, takım eksikken ölmek ve ölümün ardından kule kaybetmek gibi ARAM'a özgü hataların kaç maçında olduğu da burada.

ARAM seçiminde elindeki ve alabileceğin şampiyonlar, ARAM kazanma oranına, kendi sonuçlarına ve takımının eksiğine göre sıralanır; ARAM'daki rünler ve eşyalar da yanındadır. Kargaşa maçlarını Riot yayımlamadığı için program onları bilgisayarındaki LoL istemcisinin maç geçmişinden okur. Riot kuralı gereği augmentlerin kazanma oranı gösterilmez.

### Maçtan sonra: bu maçın dersi

Her maç rakibine göre 0 ile 10 arasında bir not alır.

![Maç sayfası: Teemo – Yasuo, maç notu ve temel sayılar](docs/ekran/mac.jpg)

Ardından maçın kısa hikâyesi ve en pahalı hataların gelir. Her birinde ne zaman olduğu ve yerine ne yapabileceğin yazar.

![Bu maçın dersi: harcanmayan altın, ölümlerin ardından giden hedefler ve en çok öldüren rakip](docs/ekran/ders.jpg)

### Kayıpların: maç nerede koptu?

Kaybettiğin maçlarda kazanma şansının en sert düştüğü dakikaları bulur, o sırada ne olduğunu ve senin ölüp ölmediğini yan yana koyar.

![Maçların koptuğu anlar: dakikalar, kazanma şansındaki düşüş ve o sırada olanlar](docs/ekran/kayip.jpg)

### Ligin: seninle aynı ligdekiler neden kaybediyor?

Demir'den Elmas'a her ligde hangi hataların kaybettirdiğini gösterir ve seni lig ortalamasıyla karşılaştırır.

![Altın liginde maçı kaybettiren hatalar ve aşama aşama karşılaştırma](docs/ekran/lig.jpg)

### Meta: şu an ne güçlü?

Üst lig maçlarından hesaplanan güncel kazanma oranları. Ban adayları ve havuzuna ekleyebileceğin şampiyonlar senin oynadıklarına göre seçilir. Maç sayısı azsa bunu saklamaz, oranın hangi aralıkta olabileceğini çizer.

![Meta: ban adayları, havuz önerileri ve kazanma oranı sıralaması](docs/ekran/meta.jpg)

**Dahası:** ölümlerinin haritası, şampiyon havuzu değerlendirmesi, haftalık özet, arkadaşlarınla sonuçların, rakiplere özel notlar, birden çok hesap ve gece görünümü.

## Kurulum

1. [Son sürüm sayfasından](https://github.com/TheMimet/LoL-Kocu/releases/latest) `LoL-Kocu-Kurulum-….exe` dosyasını indir ve çalıştır. Yönetici izni istemez. Dosya imzalı olmadığı için Windows bir uyarı gösterebilir.
2. Riot adını (`Ad#Etiket`) ve davet kodunu gir.
3. Program son maçlarını indirir. Hepsi bu.

Sonrasında LoL istemcisini açman yeter: LoL Koçu kendiliğinden açılır, maç bitince yeni maçını indirir ve sen oynamıyorken kendini günceller.

## Sık sorulanlar

**Davet kodunu nereden alırım?**
Program küçük bir arkadaş grubu içindir. Kodu, programı sana öneren kişiden isteyebilirsin.

**Oyuna müdahale ediyor mu?**
Hayır. Oyunun belleğine dokunmaz, dosyalarını değiştirmez. İstemcide yalnızca sen düğmeye basınca rün sayfası ekler ya da şampiyonu seçili hale getirir; kilitlemek sende. Rakiplerin bekleme sürelerini göstermez ve gizli oyuncuların adını açmaz.

**Verilerim nerede duruyor?**
Maç kayıtların ve notların kendi bilgisayarında. Riot'un verileri, API anahtarını koruyan küçük bir ortak sunucu üzerinden istenir.

**Oyunun üstündeki bilgiler neden görünmüyor?**
Oyun Tam Ekran modundaysa üstünde pencere gösterilemez. Oyunda Ayarlar › Görüntü › Pencere Modu'nu Kenarlıksız yap.

**Sayılara ne kadar güvenmeliyim?**
Bir hatayla kaybetmenin birlikte görülmesi, tek sebebin o olduğunu göstermez. Program az maça dayanan sonuçlarda bunu ayrıca belirtir.

<details>
<summary><b>Geliştirenler için</b></summary>
<br>

Python 3.12, yalnızca standart kütüphane. Arayüz tek dosyadır (`arayuz.html`), ortak sunucu bir Cloudflare Worker'dır (`araci/`).

```
python uygulama.py
python -m unittest
```

Yeni sürüm yayınlamak için `guncelleme.py` içindeki `SURUM` artırılıp `main` dalına gönderilir. Kurulu programlar kendiliğinden güncellenir.

Tanıtım sitesi `docs/` klasöründedir ve ortak sunucuyla birlikte yayınlanır: `cd araci && npx wrangler deploy`. Riot herkese açık kullanıma izin verince `araci/wrangler.toml` içindeki `HERKESE_ACIK` değeri `"1"` yapılıp yeniden yayınlanır; kurulu programlar davet kodunu sormayı kendiliğinden bırakır.

</details>

---

<sub>Ekran görüntülerinde oyuncu adları ve lig bilgileri örnektir.</sub>

<sub>LoL Koçu isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.</sub>
