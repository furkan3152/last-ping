// Why the chain said no, in words for somebody who does this for the first time.

const MONEY = ["Payment", "InsufficientTaoBalance", "InsufficientBalance", "NotEnoughBalanceToStake", "BalanceWithdrawalError", "ZeroBalanceAfterWithdrawn", "FundsUnavailable",
  "NotExpendable", "BelowMinimum", "OnlyProvider"];
// Before a transaction gets into a block, the chain gives only a number for some reasons (error_map.py of the Python library has all of them).
const NUMBERS = {
  2: "NotEnoughBalanceToStake", 3: "SubnetNotExists", 6: "RateLimitExceeded", 10: "HotKeyNotRegisteredInNetwork", 19: "HotKeyNotRegisteredInSubNet",
  25: "NonAssociatedColdKey",
};
const HOME = "This miner has no place in the subnet, so it cannot lock a file. Register it first.", OTHER = "This place belongs to another wallet.";
const SAY = {
  SubNetRegistrationDisabled: "This subnet takes no new miners at the moment.",
  TooManyRegistrationsThisBlock: "Many miners are coming in right now. Try again in a minute.",
  TooManyRegistrationsThisInterval: "Too many miners have come in recently. Try again in an hour or two.",
  NoNeuronIdAvailable: "The subnet is full, and nobody can be replaced at the moment. Try again later.",
  AccountNotAllowedCommit: HOME, HotKeyNotRegisteredInSubNet: HOME, HotKeyNotRegisteredInNetwork: HOME,
  AccountNotAuthorized: OTHER, NonAssociatedColdKey: OTHER,
  SpaceLimitExceeded: "This miner has written a lot to the chain recently. Try again in an hour or two.",
  RateLimitExceeded: "This wallet has sent too much in a short time. Try again in a few minutes.",
  BurnPriceLimitExceeded: "Locking a file costs money in this subnet at the moment. This page sends no lock that costs more than the fee of the network.",
  CallFiltered: "The network has switched this kind of transaction off at the moment.",
  ExhaustsResources: "The network is full at the moment. Try again in a minute.",
  BadProof: "The network did not accept the signature. It may have changed to a new version just now. Try again in a minute.",
};
// These pass with the next block.
export const PASSING = ["TooManyRegistrationsThisBlock", "ExhaustsResources", "Stale", "Future", "AncientBirthBlock"];

export const last = error => error.at(-2) === "Custom" ? NUMBERS[error.at(-1)] ?? `error ${error.at(-1)}` : error.at(-1);
export const poor = error => MONEY.includes(last(error));

function money({ network, buys, seen: { free, price, fee } }) {
  const amount = n => `${+n.toFixed(6)} ${network === "finney" ? "TAO" : "test TAO"}`;
  const place = buys ? `A place costs ${amount(price)}. ` : "";
  const above = fee ? `The network takes a fee of ${amount(fee)} first and gives back what it does not need.` : "The network takes a fee on top.";
  return `${place}${above} This wallet has ${amount(free)}, which is too little.`;
}

// error: the names that Runtime gives. job.seen: what the wallet has, what a place costs, and the fee if it is known.
export function because(error, runtime, job) {
  const name = last(error);
  if (poor(error)) return money(job);
  if (name === "SubnetNotExists") return `There is no subnet ${job.netuid} on this network.`;
  return SAY[name] ?? `The network said no: ${runtime.explain(error) || "it gave no reason that we know."} (${error.join(", ")})`;
}
