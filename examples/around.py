"""How the current changes around the object: where it will probably be, minus where it is, and how the flow turns and stretches.

    lastping train my.onnx --kind wind --size 384 --autumn --idea around.py --until exam
    lastping exam my.onnx

Our own entries with this idea: around.onnx, one small network, and currents-around.onnx, five of them.
"""

from lastping.kit.sea import Around as Idea  # noqa: F401  (the code: src/lastping/kit/sea.py)
