// What the miner says while it works, on the page and in the console. What never changes on the page stands in mine.html.
import { NIGHTS } from "./nights.js";

const clock = t => new Date(t).toLocaleString("en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit", timeZoneName: "short" });
const day = t => new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "long" });
const num = (v, d) => v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const some = (n, one, many = one + "s") => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

export const words = {
  go: "Start mining", pause: "Pause", on: "Go on",
  first: ({ megabytes: mb, time }) => `The first start loads ${num(mb, 0)} MB. Then your processor works hard, for ${time}, until your file is ready. After that it rests. The coins are test coins, worth no money, and a file is paid only when it is clearly better than all files before it.`,
  noWay: all => `The ways to learn are ${all.join(", ")}.`,
  ways: {
    quick: { name: "Quick", text: "The shortest way. Your networks learn from the nights of autumn and winter. In our test they needed 26% less sea than our best free file." },
    year: { name: "The whole year", text: "All nights that we have, from all four seasons, and each network learns three times as long. 28% less sea in our test." },
    physics: { name: "Physics first", text: "Also the whole year. A simple formula answers first, and your networks learn only what it gets wrong. 28% less sea in our test." },
    slow: { name: "Slow and thorough", text: "Also the whole year, and each network learns twice as long as in “The whole year”. 29% less sea in our test. Choose it when your computer can work through the night." },
  },
  phone: "This is work for a computer. A phone can do it too, but it is slow and drains the battery.",
  again: n => `${some(n, "finished network")} from your last visit ${n === 1 ? "is" : "are"} still here.`,
  loading: p => `Loading the lessons, ${Math.floor(p * 100)}%`,
  opening: "Unpacking the lessons…",
  busy: n => `${some(n, "network is", "networks are")} learning right now.`,
  paused: "Paused. Nothing is lost.", pausedReady: "Paused. Nothing is lost, and your finished file goes in by itself all the same.",
  rest: way => `Your computer rests now, because more learning ${way === "quick" ? "in the quick way would bring little. A longer way can bring more, you can choose one" : "would bring little"}. As soon as there are new lessons, it goes on by itself.`,
  mayWait: t => `Leave this page open, or open it again after ${clock(t)}: then your new file goes in.`,
  renewed: "There are new lessons since your last visit, so your networks begin again. A file that you have handed in stays in the race.",
  mayClose: "You may close this page. Then it waits until you open it again.",
  broken: "A part of this page could not be loaded. Please load the page again in a minute.",
  noRecord: "The public record cannot be reached right now. Please try again in a minute.",
  elsewhere: "This page is already open in another tab of this browser. As soon as you close that one, this one goes on.",

  learn: "Learn",
  learn0: "Your computer trains small neural networks on the tracks of real buoys.",
  learnFirst: "The first file is on its way.",
  learnLeft: m => m > 90 ? `About ${num(m / 60, 1)} hours until the first file is ready.` : `About ${some(Math.max(1, Math.round(m)), "minute")} until the first file is ready.`,
  learnWeak: p => `Your best networks need ${less(p)} than our best free file. That is not enough yet, they go on learning.`,
  learnDone: (p, on) => `In practice your best five networks needed ${less(p)} than our best free file, on 14 nights that they had never seen. For your file the same five have learned once more, now from those nights too.${on ? " Your computer goes on looking for a better one." : ""}`,

  learnOwn: p => `This miner works with a file of your own. It needs ${less(p)} than our best free file.`,

  coins: "Get test coins",
  coins0: "The one step that needs you. A website called a faucet gives away free test coins, 2 at a time. Your computer needs about 0.02 of them to enter, and up to 0.1 when many come in at the same time.",
  coinsNow: "Copy your address, open the faucet, paste the address, tick \"Verify you are human\" and press Claim. You need no wallet, so leave \"Connect Wallet\" alone. The faucet gives coins once a day for each internet connection. Has somebody near you claimed today? Then use the one of your phone, or try again tomorrow: your file waits here. This page notices the coins by itself.",
  copied: "Copied",
  coinsWait: (at, some) => `${some ? "" : "Not here yet. "}Last look ${new Date(at).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}.`,
  coinsHere: v => `${num(v, 2)} test coins are here.`,
  coinsFew: (v, need) => `You have ${num(v, 4)} test coins, and entering takes ${num(need, 4)}. The faucet gives you more.`,
  coinsDear: (v, need) => `You have ${num(v, 2)} test coins, and entering takes ${num(need, 2)} at the moment, because many are coming in. The price falls by half every 72 minutes. Leave this open, it buys the place by itself.`,
  place: "Buying a place in the subnet…",
  coinsDone: uid => `Done. Your miner is in the subnet. Its number there is ${uid}, which is not a rank.`,

  enter: "Enter the race",
  enter0: "Your computer signs the file and hands it in. You do nothing.",
  called: name => `In the public table your miner will be called ${name}.`,
  enterLock: "Writing the fingerprint of the file to the Bittensor chain…",
  enterBox: "Handing over the file…",
  enterFollow: t => `The fingerprint stands on the chain. The file has to follow before ${clock(t)}, and the next try comes by itself.`,
  enterAgain: "The file did not come in time for its first night, so your computer hands it in once more.",
  enterSoon: t => `It is almost midnight UTC. Your file goes in right after it, on ${clock(t)}. Leave this open.`,
  enterWait: t => `A better file goes in on ${clock(t)}. Only three files of one miner can wait at a time.`,
  enterLittle: p => `Your newest networks need ${less(p)}. That is not yet 2% better than your file in the race, so it stays here.`,
  enterDone: (t, p) => `Handed in on ${clock(t)}. It needed ${less(p)} in practice.`,

  sea: "The sea decides",
  sea0: "Once your file is handed in, you can switch the computer off. Every day the file answers new questions, and three days later real buoys have shown who was right.",
  seaWait: (a, b, began) => `Its first night ${began ? "began" : "begins"} on ${clock(a)}. Five nights are needed, and each takes three more days until the sea has answered. So on ${day(b)} at the earliest you know whether it earns something.`,
  seaDay: t => `On ${day(t)} at the earliest you know whether it earns something.`,
  seaNot: way => way === "own" ? "So it is not paid: a file about as good or better was there first. Yours stays in the race by itself, and a better one of yours can follow it." : `So it is not paid: a file about as good or better was there first. You did nothing wrong, because files that learn the same way are much alike. Yours stays in the race by itself. ${way === "quick" ? "A longer way to learn may still get in, if nobody has handed in such a file before. After that" : "From here on"} it takes an idea of your own. Thank you for taking part.`,
  ownBusy: p => `Examining your file, ${Math.floor(p * 100)}%`,
  ownBad: why => `This file cannot enter. ${why}`,
  ownFailed: why => `The test did not finish, and that says nothing about your file. Choose it again to repeat the test. The reason: ${why}`,
  ownMark: (p, n) => `On ${n} night${n > 1 ? "s" : ""} your file needed ${less(p)} than our best free file.`,
  ownClaim: (p, until) => `It has learned from nights up to ${until}, so this test would be too easy for it. Its notes say what the same training could do before it knew these nights: ${less(p)}. That number counts here.`,
  ownLive: (p, n, until) => `It has learned from nights up to ${until}, so the 14 practice nights would be too easy for it. We asked it about the newest ${n} finished nights of the live race instead, which came later. There it needed ${less(p)} than our best free file.`,
  ownNote: (p, near) => `Its notes speak of ${less(p)} in practice${near ? ", and that is close." : ". That is far from it, so we go by the live nights."}`,
  ownEasy: (until, last) => `But it has learned from nights up to ${until}, and this test asks about some of them. So the number says little, and this page does not hand the file in. Examine a file that has learned from no night after ${last}.`,
  ownTrust: last => `This counts only if it has learned from no night after ${last}.`,
  ownSlow: x => `In this browser it takes ${num(x, 1)} times as long as our strong formula. A file of the button takes about 4 times as long here and 2 times on a validator, and there 4 times is the limit, the only one that counts. So check yours with “lastping exam” first.`,
  ownWeak: "That is not enough: this page hands in files from 5% less on.",
  ownRace: p => `Your miner already has a file in the race that needs ${less(p)}, and a new one has to need 2% less sea than that. This one does not, so it stays here.`,
  ownKeep: p => `Your miner already holds a better file that waits for its turn. It needs ${less(p)}. So this one stays here.`,
  ownWait: t => `Good enough. It can go in from ${clock(t)} on. Press the button now, and leave this page open or open it again then.`,
  ownGood: "Good enough. Press the button, and your miner locks it on the chain and hands it in. Then everybody can see it.",
  ownGiven: "Taken. The four steps at the top of this page show how it goes on.",
  see: "See it on the chain",

  chart: (code, at, h) => `A practice question with a real buoy, number ${code}. We hide everything that it sent after its ping of ${day(at)}, and ask where it is ${h} hours later. The pink ring is the true answer.`,
  chartNew: "Your networks have never seen it.",
  chartYou: (yours, free) => `Blue is where your networks would search. A ship would find the buoy there after ${num(yours, 0)}\u00a0km² of sea. With our best free file, the dashed line, it would take ${num(free, 0)}\u00a0km². Less is better.`,
  chartNone: free => `The dashed line is where our best free file would search. A ship would find the buoy there after ${num(free, 0)}\u00a0km² of sea.`,
  chartSoon: "Your networks will draw their own area in blue.",
  hours: h => `${h} hours`,

  nets: "Your networks",
  better: "less sea to search", free: "our best free file", door: "good enough to enter", team: "Your best together",
  all: "All", half: "Half", quarter: "A quarter",

  nameBad: "Use 2 to 24 letters, digits or hyphens.",
  nameKept: first => `Saved. ${first ? "Your file goes in under this name." : "It is used from the next file on."} If somebody else already has it, the table shows your address instead.`,
  address: "Coin address (coldkey)", hotkey: "Miner address (hotkey)", coinsLeft: "Test coins",

  states: {
    before: (at, began) => `Its first night ${began ? "began" : "begins"} on ${clock(at)}.`,
    waiting: (n, ratio, asks) => `${n < NIGHTS ? `${n} of ${NIGHTS} nights` : some(n, "night")} so far.${ratio ? ` It needs ${less(ratio - 1)} than the best file before it, and the rules ask for ${num(100 * asks, 1)}% less.` : ""}`,
    champion: share => `Champion. It earns ${num(100 * share, 1)}% of the pay.`,
    failed: why => `Out. ${why[0]?.toUpperCase() ?? ""}${why.slice(1)}`,
    void: "Void. No validator could fetch the file in time. Your miner hands it in once more.",
  },

  // the console
  coinsConsole: "It needs about 0.02 test coins to enter, up to 0.1 when many come in at once. A faucet gives you 2 for free, once a day for each internet connection: open it in any browser, paste this address, tick \"Verify you are human\" and press Claim. You need no wallet for it. The coins are noticed here by themselves.",
  netsConsole: "less sea to search than our best free file (│)",
  closeConsole: "You may close this window, the miner goes on. The same line shows it again. Ctrl+C stops it.",
  keyConsole: (file, page) => `The key of this miner stands in ${file}. To see it on the page, open ${page}#key=KEY.`,
  leaveConsole: "Your file stays in the race without this machine. If you delete the machine, save the key first.",
  tellConsole: "How did it go? Start this program once more with --say \"YOUR WORDS\". It signs them with the key of this miner and writes them to the chain, where everybody can read them: https://lastping.org/feedback",
  sayRoom: n => n < 0 ? `${some(-n, "byte")} too long.` : `Room for ${n} more letters, fewer with special ones.`,
  sayBusy: "Your computer signs it and hands it to the chain. That takes about half a minute.",
  sayDone: block => `It stands on the chain, in block ${block.toLocaleString("en-US")}.`, sayRead: "Read it on the page",
  sayNobody: "There is no miner in this folder yet, and only a miner can sign.",
  sayLater: "As soon as your miner has its place in the subnet, step 3 above, you can write here.",
  atWork: "This miner is already at work, so what you have added to the line does not count. Stop it first with --stop, then start it again.",
  stopped: "The miner has stopped.", notRunning: "There is no miner at work here.", otherKey: home => `This computer already has another miner in ${home}. Choose another folder for this one with --home FOLDER.`,

  trouble: {
    engine: "The training stopped. It starts again by itself in a few minutes.", lessons: "The lessons could not be loaded. The next try comes by itself in a few minutes.",
    room: "This computer has no room left for the key and the networks. Free some disk space, then start again.",
    check: "The finished file could not be checked yet. The next try comes by itself in a minute.", wrong: "A finished file did not pass its check, so it stays here. Your computer goes on with the next one.",
    chain: "The Bittensor testnet did not answer as expected. The next try is in a few seconds.", refused: "The chain did not take it. The next try comes by itself in a few minutes.",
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
