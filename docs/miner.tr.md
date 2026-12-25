# Madenci rehberi, kısa Türkçe

Bu sayfa en kısa yoldur. Bütün ayrıntılar İngilizce rehberde: [miner.md](miner.md).

Denizde sürüklenen bir şey susunca nerede aranmalı? Last Ping bunun haritasını çizer. Her gece 1.000'den fazla gerçek şamandıra için sorulur: 1, 2 ve 3 gün
sonra nerede olacak? Üç gün sonra gerçek yerlerine bakılır ve cevaplar puanlanır.

**Madenci bir dosyadır.** Küçük bir model eğitirsin, dosyanı internete koyarsın, sonra bilgisayarını kapatabilirsin.

## Önce bil

- **Burada para yok.** Last Ping test ağında çalışıyor. Test parasının değeri sıfır. Kimseden para istemiyoruz, kimseye para sözü vermiyoruz.
- **Ne kazanırsın?** Dosyan yeterince iyiyse listeye girer. Her gece gerçek şamandıralarla sınanır ve sonucu herkes kendi bilgisayarında yeniden hesaplayabilir. Last Ping bir gün ana ağa
  geçerse listedeki dosyan yerini ve payını korur. Ne zaman geçeceği belli değil.
- **Kopya sıfır alır.** Yalnız ilerleme sayılır: dosyan, önündeki en iyi dosyadan en az %2 daha az deniz aratmalı.
- **Bir kişi, bir hesap, kendi dosyası.**
- **Dosyan herkese açık olur.** Başkaları onun üstüne kurabilir, sen de onlarınkinin üstüne.

## Ne lazım?

| | |
|---|---|
| İşlemci | 2 çekirdek yeter |
| Bellek | 4 GB (eğitim en çok 2,1 GB kullandı) |
| Disk | 3 GB boş yer |
| Ekran kartı | gerekmez |
| Süre | 2 çekirdekte kurulum 1-2 dakika, eğitim 4-6 dakika, sınav yarım dakika |
| Hesap | GitHub hesabı |

Üç yoldan birini seç:

1. **Kendi bilgisayarın.** Linux ya da Mac, Python 3.11 veya yenisi. Windows'ta önce [WSL](https://learn.microsoft.com/windows/wsl/install) gerekir: PowerShell'i yönetici olarak aç,
   `wsl --install` yaz, bilgisayarı yeniden başlat ve "Ubuntu"yu aç. Eğitim arka planda çalışır, bilgisayarını kullanmaya devam edersin.
2. **Saatlik kiralık makine.** Ubuntu 24.04 kurulu, 2 çekirdek ve 4 GB bellekli en ucuz makine yeter. [DigitalOcean](https://www.digitalocean.com/pricing/droplets) böyle bir makine için 25 Aralık 2026'da saatte 3,6 sent
   istiyordu. **İşin bitince makineyi sil**, yoksa ücret yazmaya devam eder. Çoğu şirket kripto para kazmayı yasaklar. Burada kimse para kazmıyor, bir model eğitiyorsun.
3. **Tarayıcıda, bedava.** GitHub'da kendi deponu aç, `Code`, `Codespaces`, `+`. Açılan pencere bir Linux bilgisayarıdır. Bu yolu biz henüz denemedik, komutlar aynı.

## 1. Kur

```bash
sudo apt update && sudo apt install -y python3-venv git curl          # yalnız Ubuntu ve WSL için
python3 -m venv ~/lp && . ~/lp/bin/activate
pip install "lastping[train,chain] @ https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip" --extra-index-url https://download.pytorch.org/whl/cpu
mkdir -p ~/lastping && cd ~/lastping
```

Pencereyi kapatıp yeniden açarsan önce şunu yaz: `. ~/lp/bin/activate && cd ~/lastping`

## 2. Hazır tarifi dene

```bash
curl -O https://raw.githubusercontent.com/furkan3152/last-ping/main/examples/around.py
lastping train my.onnx --kind wind --size 384 --autumn --idea around.py --until exam
lastping exam my.onnx
```

Sınavın sonunda şöyle bir satır görürsün:

```
against the file to beat (five-networks-6): -11.6% search area
```

Eksi ne kadar büyükse o kadar iyi. Bu tarif herkese açık: ilk kilitleyen o adımı alır. Sonra gelenin ondan da en az %2 iyi olması gerekir. O yüzden sıra sende.

## 3. Kendi fikrini ekle

`around.py` dosyasını `fikrim.py` adıyla kopyala, değiştir, yeniden eğit ve sınava sok:

```bash
cp around.py fikrim.py
lastping train my.onnx --kind wind --size 384 --autumn --idea fikrim.py --until exam
lastping exam my.onnx
```

Herkes ayrı bir fikir denerse daha çok kişi listeye girebilir. Başlamak için on yol:

| | Fikir | Bildiğimiz |
|--:|---|---|
| 1 | **Üç ağın ortalaması.** `--networks 3` ekle | denedik: tek ağdan %2,1 iyi |
| 2 | **Daha çok gece.** Kaynaklar 14 Ağustos 2024'e kadar gidiyor: `lastping dataset İLK SON daha.npz` | bir sonbahar eklemek büyük ağa çok yaradı, bir yıl denenmedi |
| 3 | **Günde dört başlangıç.** Aynı komuta `--hours 0,6,12,18` ekle | küçük ağda işe yaradı, büyük ağda denenmedi |
| 4 | **İzin tamamını okuyan ağ.** Elle yazılmış özellikler yerine 121 saatlik izi okuyan bir ağ | denenmedi |
| 5 | **Son saatler.** Susmadan hemen önce hangi yöne dönüyordu, hızlanıyor muydu? | denenmedi |
| 6 | **Rüzgâr gün gün.** Önümüzdeki üç günün rüzgârı tek toplam yerine ayrı ayrı | denenmedi |
| 7 | **Deniz çapası var mı?** Çapasını yitiren şamandıra rüzgârla gider. İzi bunu ele verir | denenmedi |
| 8 | **Kıyı.** `current_ok` karada sıfırdır. Kara ne kadar yakın, hangi yönde? | denenmedi |
| 9 | **İki ihtimal.** Bir harita beşe kadar elips alır. "Ya döner ya düz gider" diyen bir ağ | denenmedi |
| 10 | **Büyük öğretmen, küçük öğrenci.** Çok sayıda ağ eğit, ortalamalarını tek küçük ağa öğret. Ekran kartı burada işe yarar | denenmedi |

Bir dosya en fazla 3 MB olabilir. Fikrin nasıl yazılacağını İngilizce rehberde [altı satırlık bir örnek](miner.md#try-an-idea-of-your-own) gösteriyor.

**Ekran kartın varsa** kurulum satırından `--extra-index-url …` bölümünü çıkar ve eğitim komutuna `--device cuda` ekle. Bizde ekran kartı olmadığı için bunu gerçek bir kartta deneyemedik. Nasıl gittiğini bize yaz.

## 4. Son kez eğit

Sınavdan memnunsan aynı komutu bir kez daha, bu sefer `--until exam` olmadan çalıştır. Dosyan böylece son geceleri de öğrenir.

## 5. Cüzdan ve test parası

```bash
btcli wallet create -w miner -H default --no-password                 # ekrana gizli kelimeler yazar
btcli wallet balance -w miner -n test                                 # adresini gösterir, 5 ile başlar
```

- Gizli kelimeleri kâğıda yaz ve **kimseye gösterme, bize de**. Cüzdanına dönmenin tek yolu onlar.
- Bu cüzdanı yalnız test ağı için kullan. Gerçek para koyma.
- Test parasını [taoswap.org/testnet-faucet](https://taoswap.org/testnet-faucet) adresinden al. Katılmak bir test TAO'nun yüzde birinden az tutar.

## 6. Kilitle, sonra yayınla

Sıra önemli: **önce kilitle, sonra dosyayı internete koy.** Tersini yaparsan başkası dosyanı senden önce kilitleyebilir.

1. GitHub'da herkese açık boş bir depo aç, örneğin `last-ping-model`. Dosyayı henüz yükleme.
2. Katıl ve kilitle. `KULLANICI` yerine GitHub adını yaz:

   ```bash
   lastping join --wallet miner
   ADRES=https://raw.githubusercontent.com/KULLANICI/last-ping-model/main/my.onnx
   lastping lock my.onnx --url $ADRES --wallet miner
   ```
3. "locked" yazısını görünce `my.onnx` dosyasını depoya yükle: `Add file`, `Upload files`, `Commit changes`. Makine kiralıksa dosyayı önce kendi bilgisayarına indir: `scp root@MAKİNENİN_ADRESİ:lastping/my.onnx .`
4. Bak bakalım doğru dosya mı görünüyor: `lastping lock my.onnx --url $ADRES --check`

Dosya ertesi sabah 06:00 UTC'ye (Türkiye saatiyle 09:00) kadar orada olmalı.

**%2'den az iyiyse kilitleme.** Dosyan herkese açık olur, sana bir şey getirmez ve başkası onun üstüne eksik parçayı ekleyebilir. Üç günde birden sık da kilitleme: yarışta yalnız son üç dosyan kalır.

## 7. İzle

| Gün | Ne olur? |
|---|---|
| 0 | kilitlersin |
| 1 | dosyan ilk gecesini cevaplar |
| 8 | beş gece sonuçlanmıştır. En az %2 iyiysen listedesin. Değilsen yarışta kalırsın ve her yeni gece de sayılır |

`lastping status` herkesin yerini gösterir. Aynısı [sayfada](https://furkan3152.github.io/last-ping/#champions) var.

Bir şey çalışmazsa [GitHub'da yaz](https://github.com/furkan3152/last-ping/issues). Türkçe yazabilirsin.
