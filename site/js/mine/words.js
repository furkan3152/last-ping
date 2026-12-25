// Everything that the miner says, on the page and in the console.
const clock = t => new Date(t).toLocaleString("en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
const day = t => new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "long" });
const num = (v, d) => v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const some = (n, one, many = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

export const words = {
  title: "Mine with this computer",
  what: "Press the button. Your computer learns where a buoy drifts after its last signal. As soon as it is better at that than our best free file, it enters the race of our Bittensor subnet. There is nothing to install.",
  go: "Start mining", pause: "Pause", on: "Go on",
  first: mb => `The first start loads ${num(mb, 0)} MB. The coins are test coins, worth no money.`,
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
  learnLeft: m => m > 90 ? `About ${num(m / 60, 1)} hours until the first file is ready.` : `About ${some(Math.max(1, Math.round(m)), "minute")} until the first file is ready.`,
  learnWeak: p => `Your best networks need ${less(p)} than our best free file. That is not enough yet, they go on learning.`,
  learnDone: (p, on) => `Your file needs ${less(p)} than our best free one, on 14 nights that it had never seen.${on ? " Your computer goes on looking for a better one." : ""}`,

  coins: "Get test coins",
  coins0: "The one thing you do yourself. Your computer needs about 0.02 test coins to enter, and a faucet gives you 2 for free.",
  coinsNow: "Copy your address, open the faucet, paste the address and press Claim. This page notices the coins by itself.",
  copy: "Copy the address", copied: "Copied", faucet: "Open the faucet",
  coinsWait: at => `Not here yet. Last look ${clock(at).split(" at ").at(-1).split(", ").at(-1)}.`,
  coinsHere: v => `${num(v, 2)} test coins are here.`,
  place: "Buying a place in the subnet…",
  coinsDone: uid => `Done. Your miner has place ${uid} in the subnet.`,

  enter: "Enter the race",
  enter0: "Your computer signs the file and hands it in. You do nothing.",
  enterLock: "Writing the fingerprint of the file to the Bittensor chain…",
  enterBox: "Handing over the file…",
  enterWait: t => `A better file goes in on ${clock(t)}. Only three files of one miner can wait at a time.`,
  enterDone: (t, p) => `Handed in on ${clock(t)}. It needed ${less(p)} in practice.`,

  sea: "The sea decides",
  sea0: "Every midnight your file gets the new questions, and real buoys show who was right. You can switch the computer off then.",
  seaWait: (a, b) => `The first night begins on ${clock(a)}. After five nights, on ${day(b)} at the earliest, it is known whether your file earns something.`,
  see: "See it on the chain",

  chart: (code, at, h) => `A real buoy, number ${code}. Its last signal came on ${day(at)}, and ${h} hours later it was here. None of your networks has seen this night.`,
  chartYou: (yours, free) => `Blue is where your networks would search: they find it after ${num(yours, 0)} km². The dashed line is our best free file, which needs ${num(free, 0)} km².`,
  chartNone: free => `The dashed line is where our best free file would search. It finds the buoy after ${num(free, 0)} km². Your networks will draw their own area in blue.`,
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
    before: at => `Its first night begins on ${clock(at)}.`,
    waiting: (n, ratio, asks) => `${some(n, "night")} so far.${ratio ? ` It needs ${less(ratio - 1)} than the best file before it, and the rules ask for ${num(100 * asks, 1)}% less.` : ""}`,
    champion: share => `Champion. It earns ${num(100 * share, 1)}% of the pay.`,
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
};

// What is wrong, in one or two sentences. The second is the reason that the program gives.
export const complaint = ({ where, text }) => where === "closed" || where === "other" ? words.trouble[where] : `${words.trouble[where]} ${text}`;

// A share of -0.164 is 16.4% less sea.
export const less = p => `${num(Math.abs(p) * 100, 1)}% ${p < 0 ? "less" : "more"} sea`;
