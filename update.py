"""Scarica da Liveheats i risultati degli azzurri (LWC 2026, Nazionale Open) e scrive data.json."""
import json, urllib.request, datetime, zoneinfo, pathlib

API = "https://liveheats.com/api/graphql"
EVENTS = [("ocean", "591068", "Oceano"), ("pool", "591069", "Piscina")]
NATION = "ITA"
PTS = [20, 18, 16, 14, 13, 12, 11, 10, 8, 7, 6, 5, 4, 3, 2, 1]
TZ = zoneinfo.ZoneInfo("Africa/Johannesburg")
QUERY = """query($id: ID!) { event(id: $id) { name eventDivisions { division { name }
  ranking { place total modifier competitor { teamName athlete { name } } }
  heats { round roundPosition position endTime
    competitors { teamName athlete { name } }
    result { place total competitor { teamName athlete { name } } } } } } }"""


def gql(event_id):
    req = urllib.request.Request(API, data=json.dumps({"query": QUERY, "variables": {"id": event_id}}).encode(),
                                 headers={"content-type": "application/json", "user-agent": "lwc2026-azzurri"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["data"]["event"]


def nice(name):
    if "Team " in name:
        return "Squadra"
    return name.title() if name.isupper() else name


def hhmm(iso):
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ).strftime("%H:%M") if iso else None


def ita(c):
    return (c.get("teamName") or "").startswith(NATION)


def key(c):
    return (c.get("athlete") or {}).get("name") or ""


def division(d):
    hs = sorted(d["heats"], key=lambda h: (h["roundPosition"] or 0, h["position"] or 0))
    names = list(dict.fromkeys(key(c) for h in hs for c in (h["competitors"] or []) if ita(c)))
    if not names:
        return None
    finals = [h for h in hs if h["round"] in ("Final", "B Final")]
    single = not any(h["round"] == "B Final" for h in hs)
    a_final = next((h for h in hs if h["round"] == "Final"), None)
    a_done = bool(a_final and a_final["endTime"])
    out = []
    for nm in names:
        steps, last_rp = [], -1
        for h in hs:
            c = next((c for c in (h["competitors"] or []) if ita(c) and key(c) == nm), None)
            if not c:
                continue
            r = next((r for r in (h["result"] or []) if ita(r["competitor"]) and key(r["competitor"]) == nm), None)
            steps.append({"r": h["round"], "h": (h["position"] or 0) + 1, "done": bool(h["endTime"]),
                          "p": r["place"] if (h["endTime"] and r) else None,
                          "t": r["total"] if (h["endTime"] and r) else None, "at": hhmm(h["endTime"])})
            last_rp = h["roundPosition"] or 0
        last = steps[-1]
        later = [h for h in hs if (h["roundPosition"] or 0) > last_rp and (h["competitors"] or [])]
        rk = next((x for x in d["ranking"] if ita(x["competitor"]) and key(x["competitor"]) == nm), None)
        in_final = last["r"] in ("Final", "B Final")
        status, place, mod, pts, medal = "in gara", None, None, 0, None
        if in_final and last["done"] and rk:
            place, mod = rk["place"], rk["modifier"]
            status = "finale"
            n_final = len(next(h for h in finals if h["round"] == last["r"])["competitors"] or [])
            if mod in ("DSQ", "DNF"):
                pts = 8 if (last["r"] == "Final" and n_final <= 8) else (1 if n_final <= 16 else 0)
            elif mod:
                pts = 0
            elif place and place <= 16:
                same = [x for x in d["ranking"] if x["place"] == place and not x["modifier"]]
                pts = sum(PTS[p - 1] for p in range(place, min(place + len(same), 17))) / len(same)
                if last["r"] == "Final" and place <= 3:
                    medal = place
        elif last["done"] and later:
            status = "eliminato"
            mod = rk["modifier"] if rk else None
        out.append({"name": nice(nm), "steps": steps, "status": status, "place": place, "mod": mod,
                    "pts": pts, "medal": medal})
    return {"d": d["division"]["name"].replace("Open - ", ""), "e": out, "aDone": a_done}


def main():
    data = {"updated": datetime.datetime.now(TZ).strftime("%d/%m/%Y %H:%M"), "events": {}}
    for k, eid, label in EVENTS:
        ev = gql(eid)
        divs = [x for x in (division(d) for d in ev["eventDivisions"]) if x]
        data["events"][k] = {"label": label, "name": ev["name"], "id": eid, "divs": divs}
    path = pathlib.Path(__file__).with_name("data.json")
    old = json.loads(path.read_text()) if path.exists() else {}
    if {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in data.items() if k != "updated"}:
        print("nessuna novità")
        return
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print("data.json aggiornato")


if __name__ == "__main__":
    main()
