"""Post-design sensitivity to nearest-reviewed matching and to letter case."""

from .evaluate import BUDGET


def controls(pages):
    rows = []
    for policy in ("learned", "margin", "novelty"):
        for mode in ("fixed", "reviewed"):
            for edits in (False, True):
                for fold in (False, True):
                    changes = rescued = broken = 0
                    for p in pages:
                        selected = set(p["order"][policy][:BUDGET])
                        if edits:
                            selected = {
                                i
                                for i in selected
                                if p["first"][i]["pred"] != p["first"][i]["truth"]
                            }
                        for target in p["second"]:
                            candidates = target["closer"]
                            if mode == "fixed":
                                candidates = candidates[:1]
                            i = next((i for i in candidates if i in selected), None)
                            if i is None:
                                continue
                            before = target["pred"]
                            after = p["first"][i]["truth"]
                            truth = target["truth"]
                            if fold:
                                before, after, truth = (
                                    before.lower(),
                                    after.lower(),
                                    truth.lower(),
                                )
                            if before != after:
                                changes += 1
                                rescued += after == truth
                                broken += before == truth
                    rows.append(
                        dict(
                            policy=policy,
                            search=mode,
                            feedback="edits" if edits else "all",
                            scoring="folded" if fold else "exact",
                            changed=changes,
                            rescued=rescued,
                            broken=broken,
                            net=rescued - broken,
                        )
                    )
    return rows
