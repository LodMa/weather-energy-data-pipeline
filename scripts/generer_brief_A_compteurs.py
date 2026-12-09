"""Brief A : génère le fichier client des compteurs individuels.

Chaque ligne donne la consommation journalière d'un compteur, avec les
données du titulaire du contrat. Le fichier contient des données
personnelles et quelques défauts, comme un vrai fichier client.

Usage :
    pip install faker
    python generer_brief_A_compteurs.py --compteurs 200 --debut 2025-01-01 --jours 90
"""
import argparse
import csv
import math
import random
from datetime import date, timedelta

from faker import Faker


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--compteurs", type=int, default=200)
    p.add_argument("--debut", default="2025-01-01", help="première date (AAAA-MM-JJ)")
    p.add_argument("--jours", type=int, default=90)
    p.add_argument("--graine", type=int, default=42)
    p.add_argument("--sortie", default="compteurs_individuels.csv")
    a = p.parse_args()

    random.seed(a.graine)
    fake = Faker("fr_FR")
    Faker.seed(a.graine)
    debut = date.fromisoformat(a.debut)

    titulaires = []
    for _ in range(a.compteurs):
        titulaires.append({
            "compteur_id": "".join(random.choice("0123456789") for _ in range(14)),
            "nom": fake.last_name(),
            "prenom": fake.first_name(),
            "adresse": fake.street_address(),
            "code_postal": fake.postcode(),
            "ville": fake.city(),
            "email": fake.email(),
            "telephone": fake.phone_number(),
            "chauffage": random.choice(["électrique", "gaz", "fioul", "pompe à chaleur"]),
            "base_kwh": random.uniform(5, 18),
        })

    lignes = []
    for t in titulaires:
        for j in range(a.jours):
            d = debut + timedelta(days=j)
            saison = 1 + 0.6 * math.cos(2 * math.pi * (d.timetuple().tm_yday - 15) / 365)
            facteur = saison if t["chauffage"] in ("électrique", "pompe à chaleur") else 1 + 0.15 * (saison - 1)
            weekend = 1.1 if d.weekday() >= 5 else 1.0
            conso = round(t["base_kwh"] * facteur * weekend * random.gauss(1, 0.12), 2)
            lignes.append({k: v for k, v in t.items() if k != "base_kwh"} | {"date": d.isoformat(), "conso_kwh": conso})

    # Défauts réalistes : valeurs manquantes, aberrantes, doublons, formats.
    for l in random.sample(lignes, k=max(1, len(lignes) // 200)):
        l["conso_kwh"] = ""
    for l in random.sample(lignes, k=max(1, len(lignes) // 500)):
        l["conso_kwh"] = random.choice([-1.0, 0.0, 9999.0])
    for l in random.sample(lignes, k=max(1, len(lignes) // 400)):
        l["date"] = date.fromisoformat(l["date"]).strftime("%d/%m/%Y")
    lignes += random.sample(lignes, k=max(1, len(lignes) // 300))
    random.shuffle(lignes)

    with open(a.sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0].keys()))
        w.writeheader()
        w.writerows(lignes)
    print(f"{len(lignes)} lignes écrites dans {a.sortie}")


if __name__ == "__main__":
    main()
