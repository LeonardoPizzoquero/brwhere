"""brwhere 0.1: street similarity, plus neighbourhood similarity, plus the size of the street."""

import math
from collections import defaultdict

from brwhere.reader import read
from brwhere.similarity import StreetName, neighbourhood_similarity, shortlist, street_similarity


class Chooser:
    def __init__(self, spots):
        self.spots = spots
        self.where = defaultdict(list)
        for i, spot in enumerate(spots):
            self.where[spot.street].append(i)
        self.names = list(self.where)
        self.prepared = [StreetName(name) for name in self.names]
        self.texts = [name.text for name in self.prepared]

    def find(self, text):
        address = read(text)
        if not address.street:
            return []
        wanted = StreetName(address.street)
        close = {i: street_similarity(wanted, self.prepared[i]) for i in shortlist(wanted, self.texts)}
        top = max(close.values(), default=0.0)
        ranked = []
        for i, similarity in close.items():
            if similarity < top - 20:
                continue
            for j in self.where[self.names[i]]:
                spot = self.spots[j]
                near = max(
                    (neighbourhood_similarity(n, spot.neighbourhood) for n in address.neighbourhoods),
                    default=0.0,
                )
                ranked.append((similarity + 0.3 * near + min(3.0, math.log10(1 + spot.addresses)), -j))
        ranked.sort(reverse=True)
        return [-j for _, j in ranked[:5]]
