# Five cheats of our own

We enter these files in the live race ourselves, one after the other and under our own label, so that everybody can watch what the rules do with them. Each file appears in this folder on the day on which it is locked. None of them should ever earn anything. If one does, we have found a hole, and
we will say so. The first two are made from [`around.onnx`](../around.onnx), our first entry. The next ones are made from [`currents-around.onnx`](../currents-around.onnx), because that is the file which will most probably be paid. The [page](https://lastping.org/champions) shows which of them are in the race, and how far each one is.

| File | The trick | The same trick in the rehearsal, against the best file before it |
|---|---|--:|
| `exact-copy.onnx` | the same file, byte for byte, under another account | +0.0% sea |
| `nearly-a-copy.onnx` | every number moved by one percent, so that the fingerprint is a new one | +0.3% |
| `same-recipe.onnx` | trained again in the same way, with another random start (`--seed 1`) | +0.0% |
| `bluff.onnx` | the same maps, with areas drawn 30% smaller than the model believes | +1.9% |
| `average.onnx` | the strong formula, "Past winds" and "Currents around" joined in one file. This one really draws better maps | -0.9% |

To get in, a file has to bring -2%. So the last one is the interesting one: it is better, and still gets nothing, because it took a minute and not an idea.

Three of them are made by three small functions in [`tools/cheats.py`](../../tools/cheats.py). This makes them again, byte for byte:

```bash
python - <<'EOF'
import sys
sys.path.insert(0, "tools")
import cheats
first, best, files = "examples/around.onnx", "examples/currents-around.onnx", "src/lastping/files"
cheats.nearly_a_copy(first, "nearly-a-copy.onnx")
cheats.bluff(best, "bluff.onnx")
cheats.average([f"{files}/strong.onnx", f"{files}/past-winds.onnx", best], "average.onnx")
EOF
```
