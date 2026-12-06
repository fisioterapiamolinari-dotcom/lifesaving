"""Scarica da Liveheats i risultati LWC 2026 (Nazionale Open) e scrive data.json.

data.json contiene:
- events: per Oceano e Piscina, il percorso di ogni azzurro gara per gara
- today: le gare Oceano di oggi (turni corsi / da correre, podio)
- standings: punti ILS per nazione (Piscina con e senza SERC, Oceano) e medaglie
"""
import json, sys, urllib.request, datetime, zoneinfo, pathlib

API = "https://liveheats.com/api/graphql"
EVENTS = [("ocean", "591068", "Oceano"), ("pool", "591069", "Piscina")]
NATION = "ITA"
RIVALS = ["GER", "ESP", "FRA"]
PTS = [20, 18, 16, 14, 13, 12, 11, 10, 8, 7, 6, 5, 4, 3, 2, 1]
TZ = zoneinfo.ZoneInfo("Africa/Johannesburg")
QUERY = """query($id: ID!) { event(id: $id) { name eventDivisions { division { name }
  ranking { place total modifier competitor { teamName athlete { name } } }
  heats { round roundPosition position startTime endTime
    competitors { teamName athlete { name } }
    result { place total competitor { teamName athlete { name } } } } } } }"""
HEADERS = {
    "content-type": "application/json",
    "accept": "application/json",
    "origin": "https://liveheats.com",
    "referer": "https://liveheats.com/ils",
    "user-agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
}


def gql(event_id):
    body = json.dumps({"query": QUERY, "variables": {"id": event_id}}).encode()
    req = urllib.request.Request(API, data=body, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if data.get("errors"):
        raise RuntimeError(data["errors"])
    return data["data"]["event"]


def nice(name):
    if "Team " in name:
        return "Squadra"
    return name.title() if name.isupper() else name


def local(iso):
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ) if iso else None


def hhmm(iso):
    t = local(iso)
    return t.strftime("%H:%M") if t else None


def nat(c):
    return (c.get("teamName") or "")[:3]


def key(c):
    return (c.get("teamName") or "") + "#" + ((c.get("athlete") or {}).get("name") or "")


def sorted_heats(d):
    return sorted(d["heats"], key=lambda h: (h["roundPosition"] or 0, h["position"] or 0))


def finals_done(d):
    a = next((h for h in d["heats"] if h["round"] in ("Final", "Final Eliminator")), None)
    b = next((h for h in d["heats"] if h["round"] == "B Final"), None)
    return a, b, bool(a and a["endTime"] and (not b or b["endTime"]))


def live_final(d):
    """Finale unica in corso (es. beach flags): i piazzamenti già assegnati sono definitivi."""
    a, b, done = finals_done(d)
    if done or not a or b or not a.get("startTime"):
        return None
    return a if any(r["place"] for r in (a["result"] or [])) else None


def points_of(d):
    """Punti ILS per nazione: {nazione: punti}, {nazione: [ori, argenti, bronzi]}, finale conclusa?"""
    a, b, done = finals_done(d)
    pts, med = {}, {}
    live = live_final(d)
    if not done and not live:
        return pts, med, False
    in_a = {key(c) for c in (a["competitors"] or [])}
    in_b = {key(c) for c in ((b or {}).get("competitors") or [])}
    if done:
        fin = [x for x in d["ranking"] if key(x["competitor"]) in in_a | in_b]
    else:
        fin = [{"competitor": r["competitor"], "place": r["place"], "modifier": None} for r in live["result"] if r["place"]]
    for x in fin:
        n, mod, place = nat(x["competitor"]), x["modifier"], x["place"]
        is_a = key(x["competitor"]) in in_a
        size = len(in_a) if is_a else len(in_b)
        p = 0
        if mod in ("DSQ", "DNF"):
            p = 8 if (is_a and size <= 8) else (1 if size <= 16 else 0)
        elif not mod and place and place <= 16:
            same = [y for y in fin if y["place"] == place and not y["modifier"]]
            p = sum(PTS[q - 1] for q in range(place, min(place + len(same), 17))) / len(same)
            if is_a and place <= 3:
                med.setdefault(n, [0, 0, 0])[place - 1] += 1
        if p:
            pts[n] = pts.get(n, 0) + p
    return pts, med, done


def italians(d, nation=NATION):
    hs = sorted_heats(d)
    keys = list(dict.fromkeys(key(c) for h in hs for c in (h["competitors"] or []) if nat(c) == nation))
    if not keys:
        return None
    live = live_final(d)
    out = []
    for k in keys:
        steps, last_rp = [], -1
        for h in hs:
            if not any(key(c) == k for c in (h["competitors"] or [])):
                continue
            r = next((r for r in (h["result"] or []) if key(r["competitor"]) == k), None)
            fixed = bool(live is h and r and r["place"])
            steps.append({"r": h["round"], "h": (h["position"] or 0) + 1, "n": len(h["competitors"] or []),
                          "done": bool(h["endTime"]) or fixed, "p": r["place"] if ((h["endTime"] or fixed) and r) else None,
                          "t": r["total"] if (h["endTime"] and r) else None, "at": hhmm(h["endTime"])})
            last_rp = h["roundPosition"] or 0
        last = steps[-1]
        rk = next((x for x in d["ranking"] if key(x["competitor"]) == k), None)
        later = [h for h in hs if (h["roundPosition"] or 0) > last_rp and (h["competitors"] or [])]
        status, fp, mod, medal = "in gara", None, None, None
        if last["done"] and "Final" in last["r"]:
            status, fp, mod = "finale", (rk or {}).get("place") or last["p"], (rk or {}).get("modifier")
            if last["r"] in ("Final", "Final Eliminator") and fp and fp <= 3 and not mod:
                medal = fp
        elif last["done"] and later:
            status, mod = "eliminato", (rk or {}).get("modifier")
        name = nice(k.split("#", 1)[1])
        out.append({"name": name, "steps": steps, "status": status, "fp": fp, "mod": mod, "medal": medal})
    return {"d": d["division"]["name"].replace("Open - ", ""), "e": out}


def today_of(ev, today):
    rows = []
    for d in ev["eventDivisions"]:
        hs = sorted_heats(d)
        if not hs or d["division"]["name"].startswith("Relay Athlete"):
            continue
        dates = {local(h["endTime"]).date() for h in hs if h["endTime"]}
        pending = any(not h["endTime"] for h in hs)
        if not (pending or today in dates):
            continue
        rounds = {}
        for h in hs:
            r = rounds.setdefault(h["round"], [0, 0])
            r[1] += 1
            r[0] += 1 if h["endTime"] else 0
        _, _, done = finals_done(d)
        pod = []
        if done:
            for x in sorted((x for x in d["ranking"] if x["place"] and x["place"] <= 3 and not x["modifier"]),
                            key=lambda x: x["place"]):
                nm = (x["competitor"].get("athlete") or {}).get("name") or ""
                pod.append([x["place"], nat(x["competitor"]), "" if "Team " in nm else nice(nm)])
        rows.append([d["division"]["name"].replace("Open - ", ""), [[k, a, b] for k, (a, b) in rounds.items()], pod])
    return rows


def main():
    now = datetime.datetime.now(TZ)
    data = {"updated": now.strftime("%d/%m/%Y %H:%M"), "events": {}, "today": [],
            "standings": {"pool": {}, "poolSerc": {}, "ocean": {}, "medals": {}, "oceanDone": 0, "live": []}, "rivals": {}}
    st = data["standings"]
    for k, eid, label in EVENTS:
        ev = gql(eid)
        data["events"][k] = {"label": label, "name": ev["name"], "id": eid,
                             "divs": [x for x in (italians(d) for d in ev["eventDivisions"]) if x]}
        for d in ev["eventDivisions"]:
            pts, med, done = points_of(d)
            serc = d["division"]["name"].endswith("SERC")
            target = st["poolSerc"] if (k == "pool" and serc) else st[k]
            for n, p in pts.items():
                target[n] = target.get(n, 0) + p
            for n, m in med.items():
                tot = st["medals"].setdefault(n, [0, 0, 0])
                for i in range(3):
                    tot[i] += m[i]
            if k == "ocean" and done:
                st["oceanDone"] += 1
            if k == "ocean" and not done and pts:
                st["live"].append(d["division"]["name"].replace("Open - ", ""))
        if k == "ocean":
            data["today"] = today_of(ev, now.date())
            for r in RIVALS:
                data["rivals"][r] = [x for x in (italians(d, r) for d in ev["eventDivisions"]) if x]
    path = pathlib.Path(__file__).with_name("data.json")
    old = json.loads(path.read_text()) if path.exists() else {}
    if {a: b for a, b in old.items() if a != "updated"} == {a: b for a, b in data.items() if a != "updated"}:
        print("nessuna novità")
        return
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print("data.json aggiornato", data["updated"])


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # mostra l'errore nel log di GitHub Actions
        print("ERRORE:", repr(e), file=sys.stderr)
        raise
