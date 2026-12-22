"""Run a candidate over one state, in its own process. Prints RESULT and the answers as JSON."""

import importlib.util
import json
import sys
import time
from typing import NamedTuple


class Spot(NamedTuple):
    street: str
    neighbourhood: str
    cep: str
    addresses: int
    latitude: float | None
    longitude: float | None
    numbers: list[int]


def main() -> None:
    candidate, data = sys.argv[1:3]
    with open(data, encoding="utf-8") as source:
        cities = json.load(source)
    spec = importlib.util.spec_from_file_location("candidate", candidate)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["candidate"] = module
    start = time.process_time()
    spec.loader.exec_module(module)
    answers = []
    for city in cities:
        chooser = module.Chooser([Spot(*row) for row in city["spots"]])
        answers.append([[int(i) for i in list(chooser.find(text))[:5]] for text in city["texts"]])
    print("RESULT " + json.dumps({"answers": answers, "cpu": time.process_time() - start}))


if __name__ == "__main__":
    main()
