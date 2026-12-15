"""Bitcoin-alarm: kans op een grote koersbeweging, met pushbericht via ntfy.
Draait elk kwartier via GitHub Actions. Gebruikt alleen standaard-Python."""
import json, math, os, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

MAP = Path(__file__).resolve().parent
KWARTIER = 900
NODIG = 672                      # 7 dagen aan kwartieren
NL = ZoneInfo("Europe/Amsterdam")
COINBASE = os.environ.get("COINBASE_URL", "https://api.exchange.coinbase.com")
KRAKEN = os.environ.get("KRAKEN_URL", "https://api.kraken.com")
NTFY = os.environ.get("NTFY_URL", "https://ntfy.sh")


def haal(url, data=None, pogingen=3):
    for i in range(pogingen):
        try:
            req = urllib.request.Request(url, data=data, headers={
                "User-Agent": "bitcoin-alarm", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except Exception as e:
            fout = e
            if i < pogingen - 1:
                time.sleep(float(os.environ.get("WACHT", 5)) * (i + 1))
    raise RuntimeError(f"ophalen mislukt: {type(fout).__name__} {getattr(fout, 'code', '')}")


# ---------- koersdata: kaarsen als (start, open, hoog, laag, slot) ----------
def van_coinbase(nu):
    rijen, eind = {}, nu
    for _ in range(3):
        begin = eind - 299 * KWARTIER
        iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for t, laag, hoog, op, slot, _vol in haal(
                f"{COINBASE}/products/BTC-USD/candles?granularity=900&start={iso(begin)}&end={iso(eind)}"):
            rijen[int(t)] = (int(t), float(op), float(hoog), float(laag), float(slot))
        eind = begin
    return [rijen[t] for t in sorted(rijen)]


def van_kraken(nu):
    d = haal(f"{KRAKEN}/0/public/OHLC?pair=XBTUSD&interval=15")
    if d.get("error"):
        raise RuntimeError(str(d["error"]))
    rijen = next(v for k, v in d["result"].items() if k != "last")
    return [(int(r[0]), *map(float, r[1:5])) for r in rijen]


def controleer(k, nu):
    """Geeft (alle kaarsen, afgesloten kaarsen) of een fout bij onbruikbare data."""
    dicht = [r for r in k if r[0] + KWARTIER <= nu][-NODIG:]
    if len(dicht) < NODIG:
        raise RuntimeError(f"te weinig data ({len(dicht)} kwartieren)")
    if nu - (dicht[-1][0] + KWARTIER) > 2 * KWARTIER:
        raise RuntimeError("koersdata is verouderd")
    if dicht[-1][0] - dicht[0][0] > (NODIG + 8) * KWARTIER:
        raise RuntimeError("gaten in de koersdata")
    if any(not (0 < r[3] <= r[2]) for r in dicht):
        raise RuntimeError("ongeldige koersen")
    return k, dicht


def koersen(nu):
    fouten = []
    for naam, bron in (("Coinbase", van_coinbase), ("Kraken", van_kraken)):
        try:
            return (naam, *controleer(bron(nu), nu))
        except Exception as e:
            fouten.append(f"{naam}: {e}")
    raise RuntimeError(" | ".join(fouten))


# ---------- model ----------
def kenmerken(dicht):
    onrust = [math.log(r[2] / r[3]) ** 2 / (4 * math.log(2)) for r in dicht]
    f = {}
    for naam, n in (("rv_h1", 4), ("rv_h4", 16), ("rv_d1", 96), ("rv_d3", 288), ("rv_d7", 672)):
        f[naam] = 0.5 * math.log(sum(onrust[-n:]) / n + 1e-8)
    t = datetime.fromtimestamp(dicht[-1][0], timezone.utc)
    uur = t.hour + t.minute / 60
    f["hs"], f["hc"] = math.sin(2 * math.pi * uur / 24), math.cos(2 * math.pi * uur / 24)
    wd = t.weekday() + uur / 24      # welk deel van de komende 24 uur valt in het weekend
    f["we"] = 0 if wd < 4 else wd - 4 if wd < 5 else 1 if wd < 6 else 7 - wd
    return f


def kansen(f, model, inst):
    m = model["modellen"][f"{inst['beweging_procent']}_{inst['binnen_uren']}"]
    uit = {}
    for soort, c in m.items():
        z = c["b"] + sum(w * f[n] for w, n in zip(c["w"], model["features"]))
        uit[soort] = (100 / (1 + math.exp(-z)), 100 * c["normaal"])
    return uit


# ---------- instellingen en meldingen ----------
def lees_instellingen(model):
    i = json.loads((MAP / "instellingen.json").read_text(encoding="utf-8"))
    sleutel = f"{i['beweging_procent']}_{i['binnen_uren']}"
    if sleutel not in model["modellen"]:
        raise SystemExit("instellingen.json: beweging_procent moet 3, 4, 5, 6, 8 of 10 zijn "
                         "en binnen_uren 6, 12, 24 of 48")
    for n in ("melding_daling_vanaf_kans", "melding_stijging_vanaf_kans"):
        if not 1 <= i[n] <= 99:
            raise SystemExit(f"instellingen.json: {n} moet tussen 1 en 99 liggen")
    if not i["snelle_beweging_procent"] > 0:
        raise SystemExit("instellingen.json: snelle_beweging_procent moet groter dan 0 zijn")
    return i


def geld(x):
    return "$ " + f"{x:,.0f}".replace(",", ".")


def stuur(titel, tekst, prioriteit, tag):
    kanaal = os.environ.get("NTFY_TOPIC", "").strip()
    if not kanaal:
        raise SystemExit("Het geheim NTFY_TOPIC ontbreekt (Settings > Secrets and variables > Actions)")
    haal(NTFY, json.dumps({"topic": kanaal, "title": titel, "message": tekst,
                           "priority": prioriteit, "tags": [tag]}).encode())
    print("Verstuurd:", titel)


def beslis(k, p, prijs, beweging, inst, staat, nu):
    """Bepaalt welke berichten nodig zijn en werkt de staat bij."""
    berichten = []
    x, u = inst["beweging_procent"], inst["binnen_uren"]
    pd, nd = p["daling"]; ps, ns = p["stijging"]; pe, ne = p["een"]
    gd, gs = inst["melding_daling_vanaf_kans"], inst["melding_stijging_vanaf_kans"]

    regels = (f"Koers: {geld(prijs)}\n"
              f"Binnen {u} uur:\n"
              f"- {x}% daling: {pd:.0f}% kans (normaal {nd:.0f}%)\n"
              f"- {x}% stijging: {ps:.0f}% kans (normaal {ns:.0f}%)\n"
              f"- minstens een van beide: {pe:.0f}% (normaal {ne:.0f}%)")

    # Kansmelding: opnieuw pas als de kans eerst duidelijk gezakt is (en 6 uur later), of na 24 uur.
    if pd < gd * 0.8 and ps < gs * 0.8:
        staat["kans_scherp"] = True
    sinds = nu - staat.get("kans_laatst", 0)
    if (pd >= gd or ps >= gs) and ((staat.get("kans_scherp", True) and sinds >= 6 * 3600) or sinds >= 24 * 3600):
        berichten.append(("Bitcoin: grote beweging waarschijnlijker", regels +
                          "\nWelke kant het op gaat, is niet te voorspellen.", 4, "warning"))
        staat["kans_laatst"], staat["kans_scherp"] = nu, False

    # Snelle beweging: wat er nu al gebeurt. Maximaal eens per 3 uur per richting.
    if abs(beweging) >= inst["snelle_beweging_procent"]:
        kant = "daalt" if beweging < 0 else "stijgt"
        if nu - staat.get(f"snel_{kant}", 0) >= 3 * 3600:
            berichten.append((f"Bitcoin {kant} snel: {beweging:+.1f}% in een uur".replace(".", ","), regels, 5,
                              "chart_with_downwards_trend" if beweging < 0 else "chart_with_upwards_trend"))
            staat[f"snel_{kant}"] = nu

    # Weekbericht op zondag vanaf 10 uur: zo weet je dat de app nog draait.
    t = datetime.fromtimestamp(nu, NL)
    week = t.strftime("%G-%V")
    if t.isoweekday() == 7 and t.hour >= 10 and staat.get("week") != week:
        if inst.get("weekbericht", True):
            berichten.append(("Bitcoin-alarm draait nog", regels, 2, "white_check_mark"))
        staat["week"] = week
    return berichten


def main():
    model = json.loads((MAP / "model.json").read_text(encoding="utf-8"))
    inst = lees_instellingen(model)
    pad = MAP / "staat.json"
    staat = json.loads(pad.read_text()) if pad.exists() else {}
    nu = int(os.environ.get("NU", time.time()))

    bron, alle, dicht = koersen(nu)
    p = kansen(kenmerken(dicht), model, inst)
    prijs = alle[-1][4]
    uur_terug = min(alle, key=lambda r: abs(r[0] + KWARTIER - (nu - 3600)))[4]
    beweging = 100 * (prijs / uur_terug - 1)

    tijd = datetime.fromtimestamp(nu, NL).strftime("%d-%m-%Y %H:%M")
    print(f"{tijd} | {bron} | {geld(prijs)} | laatste uur {beweging:+.1f}% | kans op {inst['beweging_procent']}% binnen "
          f"{inst['binnen_uren']} uur: daling {p['daling'][0]:.1f}%, stijging {p['stijging'][0]:.1f}%")

    if os.environ.get("TEST") == "true":
        stuur("Test: Bitcoin-alarm werkt", f"Koers: {geld(prijs)}\nKans op {inst['beweging_procent']}% daling binnen "
              f"{inst['binnen_uren']} uur: {p['daling'][0]:.0f}%, stijging: {p['stijging'][0]:.0f}%", 3, "white_check_mark")
        return
    oud = json.dumps(staat, sort_keys=True)
    for b in beslis(alle, p, prijs, beweging, inst, staat, nu):
        stuur(*b)
    if json.dumps(staat, sort_keys=True) != oud:
        pad.write_text(json.dumps(staat, indent=1))


if __name__ == "__main__":
    main()
