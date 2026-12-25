// Everything that the miner says, on the page and in the console, in English and in Turkish.
const clock = (t, lang) => new Date(t).toLocaleString(lang === "tr" ? "tr-TR" : "en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
const day = (t, lang) => new Date(t).toLocaleDateString(lang === "tr" ? "tr-TR" : "en-GB", { day: "numeric", month: "long" });
const num = (v, d, lang) => v.toLocaleString(lang === "tr" ? "tr-TR" : "en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const some = (n, one, many = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

export const WORDS = {
  en: {
    other: "Türkçe", locale: "en",
    title: "Mine with this computer",
    what: "Press the button. Your computer learns where a buoy drifts after its last signal. As soon as it is better at that than our best free file, it enters the race of our Bittensor subnet. There is nothing to install.",
    go: "Start mining", pause: "Pause", on: "Go on",
    first: mb => `The first start loads ${num(mb, 0, "en")} MB. The coins are test coins, worth no money.`,
    phone: "This is work for a computer. A phone can do it too, but it is slow and drains the battery.",
    again: n => `${some(n, "finished network")} from your last visit ${n === 1 ? "is" : "are"} still here.`,
    loading: p => `Loading the lessons, ${Math.floor(p * 100)}%`,
    opening: "Unpacking the lessons…",
    busy: n => `${some(n, "network is", "networks are")} learning right now.`,
    paused: "Paused. Nothing is lost.",
    rest: "Your file is in the race. Your computer rests now, because more learning would bring little. As soon as there are new lessons, it goes on by itself.",
    mayClose: "You may close this page. Then it waits until you open it again.",
    elsewhere: "Your miner is already at work in another tab of this browser.",

    learn: "Learn",
    learn0: "Your computer trains small neural networks on the tracks of real buoys.",
    learnFirst: "The first file is on its way.",
    learnLeft: m => m > 90 ? `About ${num(m / 60, 1, "en")} hours until the first file is ready.` : `About ${some(Math.max(1, Math.round(m)), "minute")} until the first file is ready.`,
    learnWeak: p => `Your best networks need ${less(p, "en")} than our best free file. That is not enough yet, they go on learning.`,
    learnDone: (p, on) => `Your file needs ${less(p, "en")} than our best free one, on 14 nights that it had never seen.${on ? " Your computer goes on looking for a better one." : ""}`,

    coins: "Get test coins",
    coins0: "The one thing you do yourself. Your computer needs about 0.02 test coins to enter, and a faucet gives you 2 for free.",
    coinsNow: "Copy your address, open the faucet, paste the address and press Claim. This page notices the coins by itself.",
    copy: "Copy the address", copied: "Copied", faucet: "Open the faucet",
    coinsWait: at => `Not here yet. Last look ${clock(at, "en").split(" at ").at(-1).split(", ").at(-1)}.`,
    coinsHere: v => `${num(v, 2, "en")} test coins are here.`,
    place: "Buying a place in the subnet…",
    coinsDone: uid => `Done. Your miner has place ${uid} in the subnet.`,

    enter: "Enter the race",
    enter0: "Your computer signs the file and hands it in. You do nothing.",
    enterLock: "Writing the fingerprint of the file to the Bittensor chain…",
    enterBox: "Handing over the file…",
    enterWait: t => `A better file goes in on ${clock(t, "en")}. Only three files of one miner can wait at a time.`,
    enterDone: (t, p) => `Handed in on ${clock(t, "en")}. It needed ${less(p, "en")} in practice.`,

    sea: "The sea decides",
    sea0: "Every midnight your file gets the new questions, and real buoys show who was right. You can switch the computer off then.",
    seaWait: (a, b) => `The first night begins on ${clock(a, "en")}. After five nights, on ${day(b, "en")} at the earliest, it is known whether your file earns something.`,
    see: "See it on the chain",

    chart: (code, at, h) => `A real buoy, number ${code}. Its last signal came on ${day(at, "en")}, and ${h} hours later it was here. None of your networks has seen this night.`,
    chartYou: (yours, free) => `Blue is where your networks would search: they find it after ${km2(yours, "en")} km². The dashed line is our best free file, which needs ${km2(free, "en")} km².`,
    chartNone: free => `The dashed line is where our best free file would search. It finds the buoy after ${km2(free, "en")} km². Your networks will draw their own area in blue.`,
    another: "Another buoy", hours: h => `${h} hours`,

    nets: "Your networks",
    nets0: "Every dot is one network. The further right, the less sea has to be searched. The five that are best together become your file.",
    better: "less sea to search", free: "our best free file", door: "good enough to enter", team: "Your best together",
    share: "Use of the processor", all: "All", half: "Half", quarter: "A quarter",

    miner: "Your miner",
    miner0: "This key lives only in this browser. Save it as a file: if you clear the data of the browser, it is gone.",
    name: "Name in the public table", save: "Save", nameBad: "Use 2 to 24 letters, digits or hyphens.", nameKept: "Saved. It is used from the next file on.",
    address: "Address", hotkey: "Miner key", coinsLeft: "Test coins",
    second: "Use more computers",
    second0: "Open this link on another computer of yours. Both then work for the same miner, each one trains other networks, and the better file goes in. Whoever has the link has this miner, so show it to nobody.",
    link: "Copy the link", backup: "Save the key as a file", console: "Copy the line for a rented machine",
    files: "Files you have handed in",
    adopt: "This link carries another miner. This browser already has one. Which one should it use?",
    adoptNew: "The one from the link", adoptOld: "Keep mine",

    handed: "Handed in", mark: "In practice", state: "Now",
    states: {
      before: at => `Its first night begins on ${clock(at, "en")}.`,
      waiting: (n, ratio, asks) => `${some(n, "night")} so far.${ratio ? ` It needs ${less(ratio - 1, "en")} than the best file before it, and the rules ask for ${num(100 * asks, 1, "en")}% less.` : ""}`,
      champion: share => `Champion. It earns ${num(100 * share, 1, "en")}% of the pay.`,
      failed: why => `Out. ${why}`,
    },

    good: "Good to know",
    ask: [
      ["Who is paid?", "The first file that needs clearly less sea than all files before it. Everybody who presses this button gets a similar file, so as a rule only the first one is paid. A later one has to beat it by 2%, and for that it takes an idea of your own.", "How to try your own idea"],
      ["What do I earn?", "Test coins, which are worth no money, and your name in the public table. Last Ping runs on the test network of Bittensor."],
      ["May I close this page?", "While it learns, leave the tab open. It may stay in the background. If you close it, only the networks that were just learning start again. A file that is handed in stays in the race without your computer."],
      ["What do others see?", "The name, the address and the file that you have handed in. A copy of it earns nothing. Your key never leaves this browser."],
      ["Do I need a graphics card?", "No. The rules allow only small files, and an ordinary processor trains them in minutes."],
    ],

    // the console
    coinsConsole: "It needs about 0.02 test coins to enter. A faucet gives you 2 for free: open it in any browser, paste this address and press Claim. The coins are noticed here by themselves.",
    netsConsole: "less sea to search than our best free file (│)",
    closeConsole: "You may close this window, the miner goes on. The same line shows it again. Ctrl+C stops it.",
    keyConsole: (file, page) => `The key of this miner stands in ${file}. To see it on the page, open ${page}#key=KEY.`,
    leaveConsole: "Your file stays in the race without this machine. If you delete the machine, save the key first.",
    stopped: "The miner has stopped.", notRunning: "There is no miner at work here.", otherKey: home => `This computer already has another miner in ${home}. Choose another folder for this one with --home FOLDER.`,

    trouble: {
      engine: "The training stopped:", chain: "The Bittensor test network did not answer as expected. The next try is in a few seconds.", box: "The file could not be handed over yet. The next try comes by itself.",
      other: "The file that this miner has in the race comes from another program. This one does not replace it.",
      closed: "Your internet connection does not open the address where the files are kept. Use another one for a moment, for example the one of your phone. Nothing is lost: as soon as the address opens, the file goes in by itself.",
      old: "This browser is too old for this. Use a new Chrome, Edge, Firefox or Safari.",
    },
  },

  tr: {
    other: "English", locale: "tr",
    title: "Bu bilgisayarla madencilik yap",
    what: "Tuşa bas. Bilgisayarın, son sinyalinden sonra bir şamandıranın nereye sürüklendiğini öğrenir. Bu işte bizim en iyi bedava dosyamızı geçince Bittensor alt ağımızdaki yarışa girer. Kurulum yok.",
    go: "Madenciliği başlat", pause: "Duraklat", on: "Devam et",
    first: mb => `İlk açılışta ${num(mb, 0, "tr")} MB iner. Paralar test parasıdır, gerçek para etmez.`,
    phone: "Bu iş bilgisayar işi. Telefon da yapar ama yavaştır ve pili bitirir.",
    again: n => `Geçen seferden ${n} bitmiş ağ hâlâ burada.`,
    loading: p => `Dersler iniyor, %${Math.floor(p * 100)}`,
    opening: "Dersler açılıyor…",
    busy: n => `Şu an ${n} ağ öğreniyor.`,
    paused: "Duraklatıldı. Hiçbir şey kaybolmadı.",
    rest: "Dosyan yarışta. Bilgisayarın dinleniyor, çünkü daha fazla öğrenmek artık çok az şey katar. Yeni dersler gelince kendisi devam eder.",
    mayClose: "Sayfayı kapatabilirsin. O zaman sen yeniden açana kadar bekler.",
    elsewhere: "Madencin bu tarayıcının başka bir sekmesinde zaten çalışıyor.",

    learn: "Öğren",
    learn0: "Bilgisayarın, gerçek şamandıraların izleriyle küçük yapay sinir ağları eğitir.",
    learnFirst: "İlk dosya yolda.",
    learnLeft: m => m > 90 ? `İlk dosyaya yaklaşık ${num(m / 60, 1, "tr")} saat var.` : `İlk dosyaya yaklaşık ${Math.max(1, Math.round(m))} dakika var.`,
    learnWeak: p => `En iyi ağların bizim en iyi bedava dosyamızdan ${less(p, "tr")} istiyor. Bu daha yetmez, öğrenmeye devam ediyorlar.`,
    learnDone: (p, on) => `Dosyan, hiç görmediği 14 gecede bizim en iyi bedava dosyamızdan ${less(p, "tr")} istedi.${on ? " Bilgisayarın daha iyisini aramaya devam ediyor." : ""}`,

    coins: "Test parası al",
    coins0: "Senin yapacağın tek iş bu. Yarışa girmek için yaklaşık 0,02 test parası gerekiyor, bir musluk sana bedava 2 tane verir.",
    coinsNow: "Adresini kopyala, musluğu aç, adresi yapıştır ve Claim tuşuna bas. Para gelince bu sayfa kendisi fark eder.",
    copy: "Adresi kopyala", copied: "Kopyalandı", faucet: "Musluğu aç",
    coinsWait: at => `Henüz gelmedi. Son bakış ${new Date(at).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" })}.`,
    coinsHere: v => `${num(v, 2, "tr")} test parası geldi.`,
    place: "Alt ağda yer alınıyor…",
    coinsDone: uid => `Tamam. Madencinin alt ağdaki yeri: ${uid}.`,

    enter: "Yarışa gir",
    enter0: "Bilgisayarın dosyayı kendisi imzalar ve teslim eder. Senin yapacağın bir şey yok.",
    enterLock: "Dosyanın parmak izi Bittensor zincirine yazılıyor…",
    enterBox: "Dosya teslim ediliyor…",
    enterWait: t => `Daha iyi bir dosya ${clock(t, "tr")} tarihinde girer. Bir madencinin aynı anda en fazla üç dosyası bekleyebilir.`,
    enterDone: (t, p) => `${clock(t, "tr")} tarihinde teslim edildi. Denemede ${less(p, "tr")} istemişti.`,

    sea: "Deniz karar verir",
    sea0: "Dosyan her gece yarısı yeni soruları alır, kimin haklı olduğunu gerçek şamandıralar gösterir. O zaman bilgisayarını kapatabilirsin.",
    seaWait: (a, b) => `İlk gece ${clock(a, "tr")} saatinde başlar. Dosyanın kazanıp kazanmadığı beş gece sonra, en erken ${day(b, "tr")} günü belli olur.`,
    see: "Zincirde gör",

    chart: (code, at, h) => `Gerçek bir şamandıra, numarası ${code}. Son sinyali ${day(at, "tr")} günü geldi, ${h} saat sonra burada çıktı. Ağların bu geceyi hiç görmedi.`,
    chartYou: (yours, free) => `Mavi alan, ağlarının arayacağı yer: ${km2(yours, "tr")} km² arayınca bulurlar. Kesik çizgi bizim en iyi bedava dosyamız, o ${km2(free, "tr")} km² istiyor.`,
    chartNone: free => `Kesik çizgi, bizim en iyi bedava dosyamızın arayacağı yer. Şamandırayı ${km2(free, "tr")} km² arayınca bulur. Senin ağların kendi alanını mavi çizecek.`,
    another: "Başka şamandıra", hours: h => `${h} saat`,

    nets: "Ağların",
    nets0: "Her nokta bir ağ. Ne kadar sağdaysa o kadar az deniz aramak gerekir. Birlikte en iyi olan beş tanesi senin dosyan olur.",
    better: "aranacak deniz azalıyor", free: "en iyi bedava dosyamız", door: "yarışa girmeye yeter", team: "En iyilerin birlikte",
    share: "İşlemci kullanımı", all: "Tamamı", half: "Yarısı", quarter: "Çeyreği",

    miner: "Madencin",
    miner0: "Bu anahtar yalnız bu tarayıcıda durur. Dosya olarak sakla: tarayıcının verilerini silersen anahtar da gider.",
    name: "Herkese açık tablodaki adı", save: "Kaydet", nameBad: "2 ile 24 arası harf, rakam ya da tire kullan.", nameKept: "Kaydedildi. Bir sonraki dosyadan itibaren kullanılır.",
    address: "Adres", hotkey: "Madenci anahtarı", coinsLeft: "Test parası",
    second: "Daha çok bilgisayar kullan",
    second0: "Bu bağlantıyı başka bir bilgisayarında aç. İkisi de aynı madenci için çalışır, her biri başka ağlar eğitir, iyi olan dosya girer. Bağlantı kimdeyse madenci onundur, kimseye gösterme.",
    link: "Bağlantıyı kopyala", backup: "Anahtarı dosya olarak sakla", console: "Kiralık makine için satırı kopyala",
    files: "Teslim ettiğin dosyalar",
    adopt: "Bu bağlantıda başka bir madenci var. Bu tarayıcının zaten bir madencisi var. Hangisi kullanılsın?",
    adoptNew: "Bağlantıdaki", adoptOld: "Benimki kalsın",

    handed: "Teslim", mark: "Denemede", state: "Şimdi",
    states: {
      before: at => `İlk gecesi ${clock(at, "tr")} saatinde başlar.`,
      waiting: (n, ratio, asks) => `Şimdiye kadar ${n} gece.${ratio ? ` Kendinden önceki en iyi dosyadan ${less(ratio - 1, "tr")} istiyor, kural %${num(100 * asks, 1, "tr")} daha azını arıyor.` : ""}`,
      champion: share => `Şampiyon. Ödemenin %${num(100 * share, 1, "tr")} kadarını kazanıyor.`,
      failed: why => `Elendi. ${why}`,
    },

    good: "Bilmen iyi olur",
    ask: [
      ["Kime ödeme yapılır?", "Kendinden önceki bütün dosyalardan belirgin biçimde daha az deniz isteyen ilk dosyaya. Bu tuşa basan herkes birbirine benzeyen bir dosya elde eder, o yüzden çoğu zaman yalnız ilki kazanır. Sonraki dosyanın onu %2 geçmesi gerekir, bunun için de kendi fikrin lazım.", "Kendi fikrini nasıl denersin"],
      ["Ne kazanırım?", "Gerçek para etmeyen test parası ve herkese açık tabloda adın. Last Ping, Bittensor'ın test ağında çalışıyor."],
      ["Sayfayı kapatabilir miyim?", "Öğrenirken sekme açık kalsın, arka planda durabilir. Kapatırsan yalnız o an öğrenen ağlar baştan başlar. Teslim edilen dosya bilgisayarın kapalıyken de yarışta kalır."],
      ["Başkaları ne görür?", "Adını, adresini ve teslim ettiğin dosyayı. Dosyanın kopyası bir şey kazanmaz. Anahtarın bu tarayıcıdan hiç çıkmaz."],
      ["Ekran kartı gerekir mi?", "Hayır. Kurallar yalnız küçük dosyalara izin veriyor, sıradan bir işlemci onları dakikalar içinde eğitir."],
    ],

    // the console
    coinsConsole: "Yarışa girmek için yaklaşık 0,02 test parası gerekiyor. Bir musluk sana bedava 2 tane verir: herhangi bir tarayıcıda aç, bu adresi yapıştır, Claim tuşuna bas. Para gelince burası kendisi fark eder.",
    netsConsole: "bizim en iyi bedava dosyamızdan (│) ne kadar az deniz istiyorlar",
    closeConsole: "Bu pencereyi kapatabilirsin, madenci çalışmaya devam eder. Aynı satır onu yeniden gösterir. Ctrl+C durdurur.",
    keyConsole: (file, page) => `Bu madencinin anahtarı ${file} dosyasında. Sayfada görmek için ${page}#key=ANAHTAR adresini aç.`,
    leaveConsole: "Dosyan bu makine olmadan da yarışta kalır. Makineyi sileceksen önce anahtarı kaydet.",
    stopped: "Madenci durdu.", notRunning: "Burada çalışan bir madenci yok.", otherKey: home => `Bu bilgisayarın ${home} içinde zaten başka bir madencisi var. Bunun için --home KLASÖR ile başka bir klasör seç.`,

    trouble: {
      engine: "Öğrenme durdu:", chain: "Bittensor test ağı beklendiği gibi cevap vermedi. Birkaç saniye sonra yeniden denenecek.", box: "Dosya henüz teslim edilemedi. Kendiliğinden yeniden denenecek.",
      other: "Bu madencinin yarıştaki dosyası başka bir programdan geliyor. Bu sayfa onun yerine yenisini koymaz.",
      closed: "İnternet bağlantın, dosyaların durduğu adresi açmıyor. Kısa bir süre başka bir bağlantı kullan, örneğin telefonunun internetini. Hiçbir şey kaybolmaz: adres açılınca dosya kendiliğinden girer.",
      old: "Bu tarayıcı bunun için fazla eski. Yeni bir Chrome, Edge, Firefox ya da Safari kullan.",
    },
  },
};

// What is wrong, in one or two sentences. The second is the reason that the program gives, always in English.
export const complaint = (w, { where, text }) => where === "closed" || where === "other" ? w.trouble[where] : `${w.trouble[where]} ${text}`;

// A share of -0.164 is 16.4% less sea.
function less(p, lang) {
  const v = num(Math.abs(p) * 100, 1, lang);
  return lang === "tr" ? `%${v} daha ${p < 0 ? "az" : "çok"} deniz` : `${v}% ${p < 0 ? "less" : "more"} sea`;
}
const km2 = (v, lang) => num(v, 0, lang);
export { less };
