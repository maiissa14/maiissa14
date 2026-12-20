#!/usr/bin/env python3
"""La bannière de mon profil GitHub, branchée sur mon vrai graphe de contributions.

modele.svg est ma bannière : le tableau noir, le chat qui pointe à la craie, les formules,
le cerveau qui tourne. Ce script lui ajoute une couche vivante :
  - mes chiffres du moment, dans des petites boîtes sous le tableau (cette semaine, la série, l'année, aujourd'hui) ;
  - des commits (petits carrés verts) qui tombent aux pieds du chat, avec un "+1".
Il produit banniere.svg (fond transparent) que le README affiche.

Que du CSS dans le SVG : GitHub l'affiche comme une simple image. Une GitHub Action relance
le script toutes les 6 heures. Bibliothèque standard uniquement.
"""
import base64
import datetime as dt
import html
import json
import os
import re
import urllib.request

USER = "Maïssa Oufkir"       # mon prenom nom 

HERE = os.path.dirname(os.path.abspath(__file__))
CYCLE = 6.0              # la boucle des commits, en secondes
COULEURS = dict(label="#F48FB1", value="#FFFFFF")   # les boîtes sont sombres : lisibles sur fond clair comme sombre


# ---------------------------------------------------------------- les données
def _api(token):
    q = ("query($login:String!){user(login:$login){contributionsCollection{contributionCalendar"
         "{weeks{contributionDays{date contributionCount}}}}}}")
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": q, "variables": {"login": USER}}).encode(),
                                 headers={"Authorization": f"bearer {token}", "User-Agent": "ma-banniere/1.0"})
    weeks = json.load(urllib.request.urlopen(req, timeout=30))["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}


def _page():
    req = urllib.request.Request(f"https://github.com/users/{USER}/contributions", headers={"User-Agent": "ma-banniere/1.0"})
    page = urllib.request.urlopen(req, timeout=30).read().decode()
    ids = {i: d for d, i in re.findall(r'data-date="(\d{4}-\d\d-\d\d)" id="(contribution-day-component-[\d-]+)"', page)}
    days = {}
    for i, text in re.findall(r'<tool-tip[^>]*for="(contribution-day-component-[\d-]+)"[^>]*>([^<]*)</tool-tip>', page):
        if i in ids:
            m = re.match(r"\s*(\d[\d,]*)", text)
            days[ids[i]] = int(m.group(1).replace(",", "")) if m else 0
    return days


def calendar():
    token = os.environ.get("GITHUB_TOKEN")
    days = _api(token) if token else _page()
    if len(days) < 300:      # si GitHub change de format, je garde l'ancienne bannière plutôt qu'en dessiner une fausse
        raise SystemExit(f"{len(days)} jours lus seulement, la bannière ne bouge pas")
    return sorted(days.items())


def stats(cal):
    streak = 0
    for k, (_, c) in enumerate(reversed(cal)):
        if c:
            streak += 1
        elif k:              # rien aujourd'hui n'efface pas la série d'hier
            break
    return {"week": sum(c for _, c in cal[-7:]), "streak": streak, "year": sum(c for _, c in cal), "today": cal[-1][1]}


def nb(n):
    return f"{n:,}".replace(",", "\u202f")


def plur(n, mot):
    return f"{nb(n)} {mot}" + ("" if n <= 1 else "s")


# ---------------------------------------------------------------- la couche vivante
def couche(theme, st):
    serif = 'font-family="DejaVu Serif, Georgia, serif" font-style="italic"'

    def bloc(cx, label, value):
        """Une petite boîte sombre (comme le tableau) avec un libellé rose et la valeur en blanc."""
        return (f'<rect x="{cx - 55}" y="220" width="110" height="30" rx="4" fill="#1D1D24" stroke="#A7ADB8" stroke-opacity=".6"/>'
                f'<text x="{cx}" y="231" text-anchor="middle" {serif} font-size="7" fill="{theme["label"]}">{html.escape(label)}</text>'
                f'<text x="{cx}" y="243" text-anchor="middle" {serif} font-size="10.5" fill="{theme["value"]}">{html.escape(value)}</text>')

    out = [bloc(60, "cette semaine", plur(st["week"], "contribution")),
           bloc(180, "aujourd'hui", plur(st["today"], "contribution")),
           bloc(300, "série en cours", plur(st["streak"], "jour")),
           bloc(420, "depuis un an", plur(st["year"], "contribution"))]

    # un commit tombe : opacité et chute en pourcentages de la boucle
    css = []
    for k, (t, x) in enumerate([(1.0, 140), (3.3, 336)]):
        a, b, c = t / CYCLE * 100, (t + .45) / CYCLE * 100, (t + .6) / CYCLE * 100
        css.append(f"@keyframes cm{k}{{0%,{a:.2f}%{{opacity:0;transform:translateY(-215px)}}{a + .3:.2f}%{{opacity:1}}"
                   f"{b:.2f}%{{opacity:1;transform:translateY(0)}}{c:.2f}%,100%{{opacity:0;transform:translateY(0)}}}}"
                   f"@keyframes pl{k}{{0%,{b:.2f}%{{opacity:0;transform:translateY(0)}}{b + 2:.2f}%{{opacity:1}}"
                   f"{(t + 1.4) / CYCLE * 100:.2f}%{{opacity:0;transform:translateY(-16px)}}100%{{opacity:0}}}}"
                   f".cm{k}{{opacity:0;animation:cm{k} {CYCLE:g}s linear infinite}}.pl{k}{{opacity:0;animation:pl{k} {CYCLE:g}s linear infinite}}")
        out.append(f'<g class="cm{k}" shape-rendering="crispEdges"><rect x="{x - 5}" y="198" width="10" height="10" fill="#26A641"/>'
                   f'<rect x="{x - 3}" y="200" width="6" height="6" fill="#39D353"/></g>'
                   f'<text class="pl{k}" x="{x + 9}" y="196" {serif} font-size="10" font-weight="bold" fill="#26A641">+1</text>')
    return "".join(out), "".join(css)


def draw(theme, st, tpl, brain):
    dyn, css = couche(theme, st)
    aria = html.escape(f"Bannière GitHub de {USER} : un chat rose devant un tableau de formules de mathématiques, "
                       f"avec un cerveau animé. Cette semaine : {plur(st['week'], 'contribution')}, "
                       f"série de {plur(st['streak'], 'jour')}.", quote=True)
    return (tpl.replace("{{BRAIN}}", brain).replace("{{ARIA}}", aria)
               .replace("{{CSS}}", css).replace("{{DYNAMIC}}", dyn))


def build(st):
    tpl = open(os.path.join(HERE, "modele.svg"), encoding="utf-8").read()
    brain = "data:image/png;base64," + base64.b64encode(open(os.path.join(HERE, "brain.png"), "rb").read()).decode()
    with open(os.path.join(HERE, "banniere.svg"), "w", encoding="utf-8") as f:
        f.write(draw(COULEURS, st, tpl, brain))


if __name__ == "__main__":
    st = stats(calendar())
    build(st)
    print(f"semaine {st['week']}, série {st['streak']}, an {st['year']}, aujourd'hui {st['today']}")
