import re
from functools import lru_cache

import pandas as pd

from reg_copilot.config import config
from reg_copilot.data import load_tables


# Reads the amending instructions in Article 1 of the Digital Omnibus ("(5) Article 4 is replaced 
#   by the following ...") and returns one row per AI Act provision they name, with columns: point 
#   (the instruction's number), target (e.g. "Article 4" or "Annex III") and action ("replaced", 
#   "amended" or "inserted").
# This is the source of the graph's amendment edges; a diff of the two text versions is only a 
#   consistency check.
@lru_cache(maxsize=None)
def omnibus_points() -> pd.DataFrame:
    prov = load_tables().prov
    om = prov[
        (prov.celex == config["omnibus"]) & (prov.provision_type == "article") & (prov.provision_number == "1")
    ].text.iloc[0]

    # the amending points are numbered (1), (2), ... in order, so find where each one starts
    starts, k_, pos = [], 1, 0
    while (m := re.search(rf"\({k_}\)\s", om[pos:])):
        starts.append(pos + m.start())
        pos += m.end()
        k_ += 1

    points = []
    for i, s in enumerate(starts):
        seg = om[s: starts[i + 1] if i + 1 < len(starts) else len(om)]
        head = seg[:200]

        if re.search(r"the following (?:Article|articles|Annex) (?:is|are) (?:inserted|added)", head):
            # new provisions: the headings of the inserted articles (or Annex XIV) inside the instruction
            targets = sorted(set(
                t for t in re.findall(r"(Article \d+[a-z]|Annex [IVXL]+)\s+(?=[A-Z])", seg)
                if re.match(r"Article \d+[a-z]$|Annex XIV$", t)
            ))
            action = "inserted"
        else:
            # an existing provision is replaced or amended: it is the first one named in the instruction
            first = re.search(r"(Article \d+[a-z]?|Annex [IVXL]+)", head)
            assert first is not None, f"amending point {i + 1} names no article or annex"
            t0_ = first.group(1)
            targets = [t0_]
            action = "replaced" if re.match(rf"\(\d+\)\s+{re.escape(t0_)} is replaced", head) else "amended"

        points += [{"point": i + 1,   "target": t,
                    "action": action
                   } for t in targets]

    return pd.DataFrame(points)
