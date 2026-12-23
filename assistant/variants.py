"""Countries with a text of their own, when the original changes. Their text stays as it is, and here it is noted that somebody has to look at it."""

NOT_TEXT = ("source", "reviewed")


def own(card, market):
    """What a country changes in a piece."""
    return (card or {}).get("by_market", {}).get(market, {})


def exists(card, market):
    return bool(card) and market in card.get("markets", [market])


def touched(before, now, mine):
    """Where the common text changes and the country has its own: [(field, line)]. The line is only for a field with lines, where the country takes the ones that it does not change."""
    found = []
    for f, value in mine.items():
        was, is_ = before.get(f), now.get(f)
        if f in NOT_TEXT or was == is_:
            continue
        found += [(f, k) for k in value if (was or {}).get(k) != (is_ or {}).get(k)] if isinstance(value, dict) else [(f, "")]
    return found


def _decision(was, now, began, body, market):
    """What a publication did to the country's text where the original changes, or nothing if it is as it was."""
    if not exists(body, market):
        return "not_here"
    parts = touched(began, body, was)
    if not parts or was == now:
        return None
    value = lambda card, f, k: (card.get(f) or {}).get(k) if k else card.get(f)
    if all(value(now, f, k) is None for f, k in parts):
        return "adopt"
    return "combine" if any(value(now, f, k) != value(was, f, k) for f, k in parts) else None


def published(c, company, publication, markets):
    """Inside the transaction that publishes, once the versions are saved. It also counts for what comes from the files."""
    rows = c.execute("""select n.kind, n.card, n.version, n.body, o.body as before from piece_version n join piece_version o on (o.company, o.kind, o.card, o.version) = (n.company, n.kind, n.card, n.version - 1)
                        where n.publication = %s and o.body is not null and (o.body ? 'by_market' or n.body ? 'by_market')""", (publication,)).fetchall()
    for r in rows:
        waits = {x["market"]: x for x in c.execute("""select v.*, p.body as began from variant_review v join piece_version p on (p.company, p.kind, p.card, p.version) = (v.company, v.kind, v.card, v.began_version)
                                                      where v.company = %s and v.kind = %s and v.card = %s and v.state = 'pending' for update of v""", (company, r["kind"], r["card"])).fetchall()}
        for m in markets:
            was, now, row = own(r["before"], m), own(r["body"], m), waits.get(m)
            if not was or not exists(r["before"], m):
                continue
            began = row["began"] if row else r["before"]
            left = touched(began, r["body"], was) if r["body"] else []
            decided = _decision(was, now, began, r["body"], m) if r["body"] and (row or left) else None
            state = "decided" if decided else "pending" if left else "not_applicable"
            if row:
                c.execute("""update variant_review set state = %s, decision = %s, original_version = %s, publication = %s, at = case when %s = 'pending' then null else now() end where id = %s""",
                          (state, decided, r["version"], publication, state, row["id"]))
            elif left:
                c.execute("""insert into variant_review (company, kind, card, market, began_version, original_version, publication, state, decision, at) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, case when %s = 'pending' then null else now() end)""",
                          (company, r["kind"], r["card"], m, r["version"] - 1, r["version"], publication, state, decided, state))
