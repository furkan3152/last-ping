// Before a file is locked, the program that the validators use runs it here once, on questions of a past night. Its maps have to give
// the true places about the same chance that the training program gave them. Otherwise something went wrong with the file, and it stays here.
import { density } from "../area.js";
import { session } from "../model.js";
import { npz } from "../numpy.js";
import { sha256 } from "./hash.js";

// The two never agree to the last digit, because the lessons are numbers in coarse steps: a good file is 5% off on one question and even on the whole.
const APART = 0.2, WORSE = 0.05;

const wrong = why => Object.assign(new Error(why), { wrong: true });          // the file is at fault, so a second look would say the same
const HOURS = [24, 48, 72], LARGEST = 3 * 1024 * 1024;                   // as in src/lastping/config.py

// `dense` holds what the training program said for the first questions of this night, three numbers for each. The night stands in the folder `part` of the record.
export async function proof(body, { night, record: part = "rehearsal/", dense }, record) {
  if (body.byteLength > LARGEST) throw wrong("The file is larger than the rules allow.");
  const at = `${record}${part}nights/${night}/`, sha = await sha256(new Uint8Array(body));
  const [asked, ...truth] = await Promise.all([npz(at + "package.npz"), ...HOURS.map(h => npz(`${at}truth-${h}.npz`))]);
  const { ort, model } = await session({ file: async () => body }, sha), all = asked.code.shape[0], n = dense.length / HOURS.length;
  if (n > all) throw wrong("The lessons do not fit this record.");
  let apart = 0, worse = 0, count = 0, seen = performance.now();
  for (let i = 0; i < n; i++) {
    const feed = Object.fromEntries(model.inputNames.map(k => {
      const { values, shape } = asked["in_" + k], size = values.length / all;
      return [k, new ort.Tensor("float32", values.slice(i * size, (i + 1) * size), [1, ...shape.slice(1)])];
    }));
    const { data, dims } = (await model.run(feed)).maps, k = dims[2];
    HOURS.forEach((_, h) => {
      const [x, y] = truth[h].xy.values.subarray(i * 2, i * 2 + 2), was = dense[i * 3 + h];
      if (Number.isNaN(x)) return;
      const map = Array.from({ length: k }, (_, j) => data.subarray((h * k + j) * 6, (h * k + j) * 6 + 6)), step = Math.log((density(map, x, y) + 1e-9) / (was + 1e-9));
      apart += Math.abs(step); worse -= step; count++;
    });
    if (performance.now() - seen > 60) { await new Promise(r => setTimeout(r)); seen = performance.now(); }
  }
  apart /= count; worse /= count;
  if (!(apart < APART && worse < WORSE)) throw wrong("It does not answer as the training program did.");
  return { apart, worse, count };
}
