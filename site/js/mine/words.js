// Everything that the miner says, on the page and in the console.
const clock = t => new Date(t).toLocaleString("en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
const day = t => new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "long" });
const num = (v, d) => v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const some = (n, one, many = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

export const words = {
  title: "Mine with this computer",
  what: "Mining here means that your computer learns where a buoy drifts after its last signal, and writes what it has learned into a file. When this file needs at least 5% less sea to search than our best free one, and you have got some free test coins, it enters the race of our Bittensor subnet. There is nothing to install.",
  go: "Start mining", pause: "Pause", on: "Go on",
  first: mb => `The first start loads ${num(mb, 0)} MB. The first file takes between ten minutes and an hour, and your processor works hard all that time. The coins are test coins, worth no money, and as a rule only the first good file is paid.`,
  phone: "This is work for a computer. A phone can do it too, but it is slow and drains the battery.",
  again: n => `${some(n, "finished network")} from your last visit ${n === 1 ? "is" : "are"} still here.`,
  loading: p => `Loading the lessons, ${Math.floor(p * 100)}%`,
  opening: "Unpacking the lessons…",
  busy: n => `${some(n, "network is", "networks are")} learning right now.`,
  paused: "Paused. Nothing is lost.", pausedReady: "Paused. Nothing is lost, and your finished file goes in by itself all the same.",
  rest: "Your file is in the race. Your computer rests now, because more learning would bring little. As soon as there are new lessons, it goes on by itself.",
  mayClose: "You may close this page. Then it waits until you open it again.",
  elsewhere: "This page is already open in another tab of this browser. As soon as you close that one, this one goes on.",

  learn: "Learn",
  learn0: "Your computer trains small neural networks on the tracks of real buoys.",
  learnFirst: "The first file is on its way.",
  learnLeft: m => m > 90 ? `About ${num(m / 60, 1)} hours until the first file is ready.` : `About ${some(Math.max(1, Math.round(m)), "minute")} until the first file is ready.`,
  learnWeak: p => `Your best networks need ${less(p)} than our best free file. That is not enough yet, they go on learning.`,
  learnDone: (p, on) => `In practice your best five networks needed ${less(p)} than our best free file, on 14 nights that they had never seen. For your file the same five have learned once more, now from those nights too.${on ? " Your computer goes on looking for a better one." : ""}`,

  coins: "Get test coins",
  coins0: "The one thing you do yourself. A website called a faucet gives away free test coins, 2 at a time, and your computer needs about 0.02 to enter.",
  coinsNow: "Copy your address, open the faucet, paste the address and press Claim. You need no wallet for it. The faucet gives coins once a day for each internet connection, so if somebody near you has already claimed today, use the one of your phone. This page notices the coins by itself.",
  copy: "Copy the address", copied: "Copied", faucet: "Open the faucet",
  coinsWait: (at, some) => `${some ? "" : "Not here yet. "}Last look ${clock(at).split(" at ").at(-1).split(", ").at(-1)}.`,
  coinsHere: v => `${num(v, 2)} test coins are here.`,
  coinsFew: (v, need) => `You have ${num(v, 4)} test coins, and entering takes ${num(need, 4)}. The faucet gives you more.`,
  coinsDear: (v, need) => `You have ${num(v, 2)} test coins, and entering takes ${num(need, 2)} at the moment, because many are coming in. The price falls by half every 72 minutes. Leave this open, it buys the place by itself.`,
  place: "Buying a place in the subnet…",
  coinsDone: uid => `Done. Your miner is in the subnet. Its number there is ${uid}, which is not a rank.`,

  enter: "Enter the race",
  enter0: "Your computer signs the file and hands it in. You do nothing.",
  enterLock: "Writing the fingerprint of the file to the Bittensor chain…",
  enterBox: "Handing over the file…",
  enterFollow: t => `The fingerprint stands on the chain. The file has to follow before ${clock(t)}, and the next try comes by itself.`,
  enterAgain: "The file did not come in time for its first night, so your computer hands it in once more.",
  enterSoon: t => `It is almost midnight UTC. Your file goes in right after it, on ${clock(t)}. Leave this open.`,
  enterWait: t => `A better file goes in on ${clock(t)}. Only three files of one miner can wait at a time.`,
  enterDone: (t, p) => `Handed in on ${clock(t)}. It needed ${less(p)} in practice.`,

  sea: "The sea decides",
  sea0: "Once your file is handed in, you can switch the computer off. Every day the file answers new questions, and three days later real buoys have shown who was right.",
  seaWait: (a, b, began) => `Its first night ${began ? "began" : "begins"} on ${clock(a)}. Five nights are needed, and each takes three more days until the sea has answered. So on ${day(b)} at the earliest you know whether it earns something.`,
  see: "See it on the chain",

  chart: (code, at, h) => `A real buoy, number ${code}. We act as if its last signal had come on ${day(at)}. ${h} hours later it really was here. The networks that draw the blue area have never seen this night.`,
  chartYou: (yours, free) => `Blue is where your networks would search: they find it after ${num(yours, 0)} km². The dashed line is our best free file, which needs ${num(free, 0)} km².`,
  chartNone: free => `The dashed line is where our best free file would search. It finds the buoy after ${num(free, 0)} km². Your networks will draw their own area in blue.`,
  another: "Another buoy", hours: h => `${h} hours`,

  nets: "Your networks",
  nets0: "Every dot is one network. The further right, the less sea has to be searched. The five that are best together learn once more from all nights and become your file.",
  better: "less sea to search", free: "our best free file", door: "good enough to enter", team: "Your best together",
  share: "Use of the processor", all: "All", half: "Half", quarter: "A quarter",

  miner: "Your miner",
  miner0: "The secret key of your miner is not shown here, and it stands only in this browser. Save it as a file: it is gone when you clear the data of the browser or close a private window, and Safari deletes it by itself when you have not opened this page for seven days.",
  name: "Name in the public table", save: "Save", nameBad: "Use 2 to 24 letters, digits or hyphens.", nameKept: "Saved. It is used from the next file on. If somebody else already has this name, the table shows your address instead.",
  address: "Coin address (coldkey)", hotkey: "Miner address (hotkey)", coinsLeft: "Test coins",
  second: "Use more computers",
  second0: "Open this link on another computer of yours. Both then work for the same miner, each one trains other networks, and the better file goes in. The link and the line for a rented machine both hold the secret key. Whoever has one of them has this miner, so show them to nobody.",
  link: "Copy the link", backup: "Save the key as a file", console: "Copy the line for a rented machine",
  files: "Files you have handed in",
  adopt: "This link carries another miner, and this browser can hold only one. If you take the one from the link, the key of your present miner is saved as a file first and then deleted here.",
  adoptNew: "The one from the link", adoptOld: "Keep mine",

  handed: "Handed in", mark: "In practice", state: "Now",
  states: {
    before: (at, began) => `Its first night ${began ? "began" : "begins"} on ${clock(at)}.`,
    waiting: (n, ratio, asks) => `${some(n, "night")} so far.${ratio ? ` It needs ${less(ratio - 1)} than the best file before it, and the rules ask for ${num(100 * asks, 1)}% less.` : ""}`,
    champion: share => `Champion. It earns ${num(100 * share, 1)}% of the pay.`,
    failed: why => `Out. ${why[0]?.toUpperCase() ?? ""}${why.slice(1)}`,
    void: "Void. No validator could fetch the file in time. Your miner hands it in once more.",
  },

  good: "Good to know",
  ask: [
    ["Who is paid?", "The first file that needs clearly less sea than all files before it. The rules ask for 2% less, and this page waits for 5%, so that five nights are enough to show it. Everybody who presses this button gets a similar file, so as a rule only the first one is paid. A later one has to beat it by 2%, and for that it takes an idea of your own.", "How to try your own idea"],
    ["What do I earn?", "If your file is paid: test coins of our subnet, which are worth no money, and your name in the public table. Last Ping runs on the test network of Bittensor. If it moves to the main network one day, we promise that every champion keeps its place in the line. You would have to register there again with the same key, so keep your key. There is no date for that yet, and nothing for it is built."],
    ["May I close this page?", "While it learns, leave the tab open and the computer awake. The tab may stay in the background. If you close it, only the networks that were just learning start again. A file that is handed in stays in the race without your computer."],
    ["What do others see?", "When you start, this page makes a miner for you. It has a name, two public addresses, which work like account numbers, and a secret key, which works like a password. Others see the name, the addresses and the file that you have handed in. A copy of the file earns nothing. The key stays in this browser, unless you copy the link or the line for a rented machine that the page offers after the start: both hold it."],
    ["Where does my file go?", "Into a store on the web that we run, and from there to the validators. Your computer sends it only after its fingerprint stands on the chain, so nobody can hand it in before you, not even we."],
    ["Do I need a graphics card?", "No. The rules allow only small files, and an ordinary processor trains them in minutes."],
  ],

  // the console
  coinsConsole: "It needs about 0.02 test coins to enter. A faucet gives you 2 for free, once a day for each internet connection: open it in any browser, paste this address and press Claim. You need no wallet for it. The coins are noticed here by themselves.",
  netsConsole: "less sea to search than our best free file (│)",
  closeConsole: "You may close this window, the miner goes on. The same line shows it again. Ctrl+C stops it.",
  keyConsole: (file, page) => `The key of this miner stands in ${file}. To see it on the page, open ${page}#key=KEY.`,
  leaveConsole: "Your file stays in the race without this machine. If you delete the machine, save the key first.",
  atWork: "This miner is already at work, so what you have added to the line does not count. Stop it first with --stop, then start it again.",
  stopped: "The miner has stopped.", notRunning: "There is no miner at work here.", otherKey: home => `This computer already has another miner in ${home}. Choose another folder for this one with --home FOLDER.`,

  trouble: {
    engine: "The training stopped. It starts again by itself in a few minutes.", lessons: "The lessons could not be loaded. The next try comes by itself in a few minutes.",
    room: "This computer has no room left for the key and the networks. Free some disk space, then start again.",
    check: "The finished file could not be checked yet. The next try comes by itself in a minute.", wrong: "A finished file did not pass its check, so it stays here. Your computer goes on with the next one.",
    chain: "The Bittensor test network did not answer as expected. The next try is in a few seconds.", refused: "The chain did not take it. The next try comes by itself in a few minutes.",
    box: "The file could not be handed over yet. The next try comes by itself.",
    other: "The file that this miner has in the race comes from another program. This one does not replace it.",
    closed: "Your internet connection does not open the address where the files are kept. Use another one for a moment, for example the one of your phone. Nothing is lost: as soon as the address opens, the file goes in by itself.",
    old: "This browser is too old for this. Use a new Chrome, Edge, Firefox or Safari.",
  },
};

// What is wrong, in one or two sentences. The second is the reason that the program gives.
export const complaint = ({ where, text }) => where === "closed" || where === "other" ? words.trouble[where] : `${words.trouble[where]} ${text}`;

// A share of -0.164 is 16.4% less sea.
export const less = p => `${num(Math.abs(p) * 100, 1)}% ${p < 0 ? "less" : "more"} sea`;
