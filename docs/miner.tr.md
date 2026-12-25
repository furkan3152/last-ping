# Kısa madenci rehberi

Bu sayfa en kısa yoldur. Bütün ayrıntılar İngilizce rehberde: [miner.md](miner.md).

Denizde sürüklenen bir cihazın sinyali kesilince onu nerede aramalı? Last Ping bunun haritasını çizer. Her gece 1.000'den fazla gerçek şamandıra için sorulur: 1, 2 ve 3 gün
sonra nerede olacak? Üç gün sonra gerçek yerlerine bakılır ve cevaplar puanlanır.

**Madenci bir dosyadır.** Küçük bir model eğitirsin, dosyanı internete koyarsın, sonra bilgisayarını kapatabilirsin.

## En kolayı: tek tuş

**[Sayfayı aç](https://furkan3152.github.io/last-ping/mine.html?lang=tr) ve "Madenciliği başlat"a bas.** Kurulum yok, hesap yok, komut yok. Windows, Mac ve Linux'ta sıradan bir tarayıcı yeter, ekran kartı gerekmez.

1. **Bilgisayarın öğrenir.** İlk açılışta 60 MB iner. İlk dosya iki çekirdekle yaklaşık yarım saatte, dört çekirdekle yaklaşık çeyrek saatte hazır olur. O sırada sekme açık kalsın, bilgisayarını kullanmaya devam edebilirsin.
2. **Test parası alırsın.** Senin yapacağın tek iş bu: sayfadaki adresi kopyala, musluğu aç, yapıştır, "Claim" tuşuna bas. Bedava 2 test parası gelir, 0,02'si yeter.
3. **Gerisi kendi kendine olur.** Sayfa alt ağda yer alır, dosyanın parmak izini zincire yazar ve dosyayı teslim eder. "Teslim edildi" yazınca sayfayı kapatabilirsin.

Sonra bir kez "Anahtarı dosya olarak sakla"ya bas. Anahtar yalnız senin tarayıcında durur, tarayıcının verileri silinirse o da gider.

**Birden çok bilgisayar** aynı madenci için birlikte çalışabilir: sayfadaki "Bağlantıyı kopyala" ile öbür bilgisayarda aç. İyi olan dosya yarışa girer.

**Ekranı olmayan kiralık makinede** tek satır yeter:

```bash
curl -fsSL https://furkan3152.github.io/last-ping/mine.sh | sh -s -- --lang tr
```

**Kim kazanır?** Bu tuşa basan herkesin dosyası birbirine benzer. Önündeki bütün dosyalardan belirgin biçimde iyi olan ilk dosya listeye girer, sonraki onu %2 geçmek zorunda. Bunun için kendi fikrin gerekir.
Aşağısı kendi fikrini denemek isteyenler için.

## Başlamadan önce

- **Burada para yok.** Last Ping, Bittensor'un test ağında çalışıyor (775 numaralı alt ağ). Oradaki paranın değeri sıfır. Kimseden para istemiyoruz, kimseye kazanç sözü vermiyoruz.
- **Ne kazanırsın?** Dosyan yeterince iyiyse listeye girer. Her gece gerçek şamandıralarla sınanır ve sonucu herkes kendi bilgisayarında yeniden hesaplayabilir.
- **Bir gün ana ağa geçersek** listedeki dosyan yerini ve ilerlemesini korur. Bunun için ana ağa kendin kaydolman gerekir, o kayıt gerçek para tutar. Ne zaman geçeceğimiz belli değil, bunun için henüz bir
  şey de yazılmadı.
- **Kopya sıfır alır.** Yalnız ilerleme sayılır: dosyanın çizdiği arama alanı, önündeki en iyi dosyanınkinden en az %2 küçük olmalı.
- **Herkes listeye giremez,** çünkü her adım bir öncekinden iyi olmak zorunda. Giremeyen dosya da her gece sınanır ve [sayfada](https://furkan3152.github.io/last-ping/#champions) adıyla görünür: tuşta seçtiğin adla ya da
  GitHub adınla.
- **Bir kişi, bir hesap, kendi dosyası.**
- **Dosyan herkese açık olur.** Başkaları onu alıp geliştirebilir, sen de onlarınkini.

## Kendi fikrin için ne lazım?

| | |
|---|---|
| İşlemci | 2 çekirdek yeter |
| Bellek | 4 GB (eğitim en çok 2,3 GB kullandı) |
| Disk | 3 GB boş yer |
| Ekran kartı | gerekmez |
| Süre | 2 çekirdekte kurulum 1-2 dakika, eğitim 4-6 dakika, sınav yarım dakika |
| Hesap | GitHub hesabı |

Üç yoldan birini seç:

1. **Kendi bilgisayarın.** Linux ya da Apple işlemcili Mac (M1 ve sonrası), Python 3.11 veya yenisi. Windows'ta önce [WSL](https://learn.microsoft.com/windows/wsl/install) gerekir: PowerShell'i yönetici olarak aç,
   `wsl --install` yaz, bilgisayarı yeniden başlat ve "Ubuntu"yu aç. Eğitim sürerken bilgisayarını kullanmaya devam edebilirsin.
2. **Saatlik kiralık makine.** Ubuntu 24.04 kurulu, 2 çekirdek ve 4 GB bellekli en ucuz makine yeter. [DigitalOcean](https://www.digitalocean.com/pricing/droplets) böyle bir makine için 25 Aralık 2026'da saatte 3,6 sent
   istiyordu. Hazır tarifle bütün yol bir saatten kısa sürer. **İşin bitince makineyi sil**, yoksa ücret işlemeye devam eder. Çoğu şirket kripto para kazmayı yasaklar. Burada para kazılmıyor, bir model eğitiliyor.
3. **Tarayıcıda, bedava.** GitHub'da kendi deponu aç, `Code`, `Codespaces`, `+`. Açılan pencere bir Linux bilgisayarıdır. Bu yolu biz henüz denemedik, komutlar aynı.

## 1. Kur

```bash
sudo apt update && sudo apt install -y python3-venv git curl          # yalnız Ubuntu ve WSL için
python3 -m venv ~/lp && . ~/lp/bin/activate
pip install "lastping[train,chain] @ https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip" --extra-index-url https://download.pytorch.org/whl/cpu
mkdir -p ~/lastping && cd ~/lastping
```

Pencereyi kapatıp yeniden açarsan önce şunu yaz: `. ~/lp/bin/activate && cd ~/lastping`

**Ekran kartını kullanmak istersen** üçüncü satırı `--extra-index-url …` bölümü olmadan yaz ve eğitim komutuna `--device cuda` ekle. 3 GB'tan fazla iner, diskte 10 GB yer ayır. İşlemci sürümünü çoktan kurduysan önce
`pip uninstall -y torch` yaz. Bizde ekran kartı yok, o yüzden bunu gerçek bir kartta deneyemedik. Nasıl gittiğini bize yaz.

## 2. Hazır tarifi dene

```bash
curl -O https://raw.githubusercontent.com/furkan3152/last-ping/main/examples/around.py
lastping train tarif.onnx --kind wind --size 384 --autumn --idea around.py --until exam
lastping exam tarif.onnx
```

Sınavın sonunda şöyle bir satır görürsün:

```
against the file to beat (five-networks-6): -11.6% search area
```

Yani bu dosyanın arama alanı, geçmen gereken dosyanınkinden %11,6 daha küçük. Yeter mi? Bu, senden önce hangi dosyaların kilitlendiğine bağlı:

| Senden önce kilitlenen en iyi dosya | Sınavda hedefin |
|---|---|
| yalnız bizim dosyalarımız | -%5 |
| bu hazır tarif | -%13,5 |
| tarifi %2 geçen bir dosya | -%15,5 |
| tuşun dosyası (bizde -%17,5 çıktı) | -%19 |

`lastping status` bekleyen dosyaları gösterir. Bizim dışımızda biri varsa onu en az hazır tarif kadar iyi say. Bu tarif herkese açık: onu ilk kilitleyen listeye onunla girebilir, sonra gelene kendi fikri gerekir.

31 Aralık dolayında sınav yeni gecelere geçer. O zaman sayılar biraz değişir.

## 3. Kendi fikrini ekle

`around.py` dosyasını `fikrim.py` adıyla kopyala, değiştir, yeniden eğit ve sınava sok:

```bash
cp around.py fikrim.py
lastping train fikrim.onnx --kind wind --size 384 --autumn --idea fikrim.py --until exam
lastping exam fikrim.onnx
```

Herkes ayrı bir fikir denerse daha çok kişi listeye girebilir. Çoğu fikir tutmaz, bu normal. Bazılarını 25 Aralık'ta kendimiz denedik:

| | Fikir | Sınav ne dedi? | Nasıl? |
|--:|---|---|---|
| | hazır tarif | -%11,6 | |
| 1 | **Üç ağın ortalaması** | **-%13,5** | komuta `--networks 3` ekle |
| 2 | **Rüzgâr altı saatte bir.** Tarif önümüzdeki her gün için tek bir ortalama rüzgâra bakıyor | -%12,7 | `fikrim.py` |
| 3 | **Suyun rüzgâra cevabı.** Rüzgâr üstteki suyu iter, Dünya'nın dönüşü bu itişi daireye çevirir, sürtünme bitirir | -%12,6, ikincisiyle birlikte **-%13,7** | `fikrim.py` |
| 4 | **Daha çok gece** | tuşun ağlarına yaklaşık 140 eski gece ekledik: -%17,5 yerine **-%19,6** | aşağıda |
| 5 | **Günde dört başlangıç** | büyük ağda 39 geceyle yetmedi, daha çok geceyle denenmedi | aşağıda |
| 6 | **Yarı boy sayılar.** Ağırlıkları 32 yerine 16 bit sakla, 3 MB'a beş ağ sığsın | **-%13,9** | kendi kodun |
| 7 | **İzin tamamını okuyan ağ.** Elle yazılmış özellikler yerine 121 saatlik izin kendisi | denenmedi | kendi kodun |
| 8 | **Büyük öğretmen, küçük öğrenci.** Çok sayıda ağ eğit, ortalamalarını tek küçük ağa öğret. Ekran kartı burada işe yarar | denenmedi | kendi kodun |
| 9 | **Eğitimin kendisi.** Katman sayısı, öğrenme hızı, süre | **tuşun yolu bu: -%17,5.** Ağırlıkları sıfıra doğru çeker (0,3) ve öğrenirken her yirmi sayıdan birini saklar. [Tarifi](../site/js/mine/plan.js). Yalnız genişletmek yetmiyor: `--size 512` ile -%10,7 | kendi kodun |
| 10 | **Birkaçını birleştir** | 1, 2 ve 3 birlikte **-%15,6**. Bunların hazır kodu [button.py](../examples/button.py), tuş da aynı girdilerle öğrenir | `--networks 3 --size 350 --idea button.py` |

- **Bir puandan küçük farka güvenme.** Aynı tarif başka bir rastgele başlangıçla -%10,9 verdi.
- **Şunlar bize yaramadı:** kıyının yakınlığı, tek ağdan iki alan çizmek, akıntı haritasının tamamı, son günün saatlik yerleri.
- Birinci fikri kendi fikrinle birleştirirsen `--size 350` yaz. Yoksa dosya 3 MB'ı aşar.

**4 ve 5, daha çok gece:** kaynaklar 14 Ağustos 2024'e kadar gidiyor. Önce iki ek paket kur, sonra geceleri indir. Bir gece yaklaşık 100 saniye sürer, yani bu üç ay iki buçuk saat:

```bash
pip install "lastping[data] @ https://github.com/furkan3152/last-ping/archive/refs/heads/main.zip"
lastping dataset 2025-02-01 2025-04-30 daha.npz
lastping train fikrim.onnx --kind wind --size 384 --autumn --more daha.npz --idea fikrim.py --until exam
```

Günde dört başlangıç için `dataset` komutuna `--hours 0,6,12,18` ekle. Bütün bir yıl için tahminimizce 5 GB bellek gerekir.

**2 ve 3, `fikrim.py`:** `Idea` sınıfı yalnız hesap yapar. İki şey döndürür: oklar (doğu ve kuzey) ve düz sayılar. Birim önemli değil, kit her sayıyı kendisi ölçekler. İçine koyduğun katmanlar eğitilmez.
[Altı satırlık bir örnek](miner.md#try-an-idea-of-your-own) ve [girdilerin tablosu](miner.md#what-the-file-must-look-like) İngilizce rehberde. Ağ şunları zaten görüyor, onları yeniden vermek bir şey kazandırmaz:

- son 1, 2, 3, 4, 6, 8 … 120 saatin ortalama sürüklenmesi
- izin 16 ayrı yoldan geleceğe uzatılmış hâli: düz gidiş, eğri, Dünya'nın dönüşünden gelen halkalar, gelgit, geçmiş rüzgâra verdiği cevap
- bulunduğu yerdeki akıntı, modelden ve uydudan. `around.py` ile çevresindeki de
- geçmiş ve önümüzdeki üç günün ortalama rüzgârı, gün gün
- enlem ve izin ne kadarının bilindiği

**6 ile 9 arası, kendi kodun:** [net.py](../src/lastping/kit/net.py) ve [train.py](../src/lastping/kit/train.py) ile başla. Sonunda yalnız dosya sayılır: [nasıl olması gerektiği burada](miner.md#what-the-file-must-look-like).

## 4. Son kez eğit

Sınavdan memnunsan aynı komutu bir kez daha çalıştır, bu sefer `--until exam` olmadan ve `my.onnx` adıyla:

```bash
lastping train my.onnx --kind wind --size 384 --autumn --idea fikrim.py
```

Dosyan böylece son geceleri de öğrenir. Onu yeniden sınava sokma: sınavın gecelerini artık bildiği için sonuç gerçek olmayacak kadar iyi çıkar.

## 5. Cüzdan ve test parası

```bash
btcli wallet create -w miner -H default --no-password                 # iki takım gizli kelime yazar
btcli wallet balance -w miner -n test                                 # para adresini gösterir, 5 ile başlar
```

- **İki takım kelimeyi de** kâğıda yaz ve **kimseye gösterme, bize de**. `coldkey` takımı paranın, `hotkey` takımı yarışmadaki yerinin anahtarıdır. Kaybedersen geri getirmenin başka yolu yok.
- Bu cüzdanı yalnız test ağı için kullan. Gerçek para koyma.
- Test parası için [taoswap.org/testnet-faucet](https://taoswap.org/testnet-faucet) sayfasını aç. En alttaki `Claim Testnet Tokens` bölümüne para adresini yapıştır, `Connect Wallet` gerekmez. Bir seferde 2 test TAO
  verir, aynı internet bağlantısına günde bir kez. Katılmak 25 Aralık'ta 0,004 tutuyordu.

## 6. Kilitle, sonra yayınla

Kilitlemek, dosyanın parmak izini ve koyacağın adresi zincire yazmaktır. Dosyanı kimse göremez, ama o gün sende olduğu belli olur. Sıra önemli: **önce kilitle, sonra dosyayı internete koy.** Tersini yaparsan başkası
dosyanı senden önce kilitleyebilir.

1. GitHub'da herkese açık (`Public`) bir depo aç, örneğin `last-ping-model`. `Add README` seçeneğini işaretle, yoksa yükleme düğmesi çıkmaz. Dosyanı henüz yükleme.
2. Adresi dene: tarayıcıda `https://raw.githubusercontent.com/KULLANICI/last-ping-model/main/README.md` açılmalı. `KULLANICI` yerine GitHub adını yaz.
3. Katıl ve kilitle:

   ```bash
   lastping join --wallet miner
   lastping lock my.onnx --url https://raw.githubusercontent.com/KULLANICI/last-ping-model/main/my.onnx --wallet miner
   ```
4. `locked` yazısını görünce `my.onnx` dosyasını hemen depoya yükle: `Add file`, `Upload files`, `Commit changes`. Dosya nerede?
   - Windows: Ubuntu penceresine `explorer.exe .` yaz, klasör açılır.
   - Kiralık makine: dosyayı önce kendi bilgisayarına indir, `scp root@MAKİNENİN_ADRESİ:lastping/my.onnx .`
   - Codespaces: `cp my.onnx /workspaces/last-ping-model/`, sonra o klasörde `git add my.onnx && git commit -m model && git push`
5. Doğru dosya mı görünüyor? `lock` komutu sonunda sana bir komut yazar, `Look with:` sözünden sonra. Onu kopyala ve çalıştır. `the address serves this very file` yazmalı. Yazmazsa beş dakika sonra yeniden dene, GitHub
   yeni dosyayı geç gösterebilir.

**Son saat:** kilitledikten sonra gelen ilk 09:00 (Türkiye saati). Dosyan o saatte adreste değilse kilit geçersiz olur ve yeniden kilitlemen gerekir. `lastping status` dosyanı gösterene kadar da orada bırak.

**Sınavda hedefini tutturmadan kilitleme.** Dosyan herkese açık olur, sana bir şey getirmez ve başkası eksik parçayı ekleyip senin yerine listeye girebilir. Üç günde birden sık da kilitleme: yarışta yalnız son üç dosyan
kalır. Kilitledikten sonra `my.onnx` dosyasını değiştirme, yeni denemelere başka ad ver.

## 7. İzle

| Gün | Ne olur? |
|---|---|
| 0 | kilitlersin |
| 1 | dosyan ilk gecesini cevaplar. Akşam `lastping status` yaz. Satırında `void` varsa dosyan zamanında adreste değildi: yeniden kilitle |
| 8 | beş gece sonuçlanmıştır. Yeterince iyiysen listedesin. Değilsen yarışta kalırsın ve her yeni gece de sayılır |

`lastping status` herkesin yerini gösterir. Aynısı [sayfada](https://furkan3152.github.io/last-ping/#champions) var. Bize inanman gerekmez: `lastping verify 1` son geceyi kendi bilgisayarında yeniden hesaplar.

Bir şey çalışmazsa [GitHub'da yaz](https://github.com/furkan3152/last-ping/issues). Türkçe yazabilirsin.
