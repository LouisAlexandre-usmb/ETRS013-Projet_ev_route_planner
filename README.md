# Mini-projet INFO802 : planificateur de trajet en véhicule électrique

L'utilisateur choisira son véhicule, une ville de départ et une ville d'arrivée.
L'application calculera l'itinéraire, le **nombre d'arrêts recharge**, la **borne la plus proche**
de chaque arrêt, le **temps total** (conduite + recharges) et le **coût**, puis affichera tout sur une carte.

Langage : **Python**, dans la continuité du TD1 (Spyne pour le service SOAP, Zeep pour le client SOAP, Flask pour le serveur web).

## Architecture prévue

```
                         ┌─────────────────────────────────────────────┐
 Navigateur  ──JSON──►   │  webapp/app.py  (Flask, port 5000)          │
                         │  = orchestrateur + NOTRE API REST (/api/…)  │
                         └──┬──────────┬───────────┬────────────┬──────┘
 Client tiers ──JSON──►     │ SOAP     │ REST      │ REST       │ GraphQL
                            ▼ (Zeep)   ▼           ▼            ▼
                    services/     API bornes   Cartographie   API véhicules
                    soap_trajet   de recharge  (itinéraire)
                    (Spyne :8000)
```

## État actuel

Le service SOAP de calcul du temps de trajet est en place et testé.

Reste à intégrer : la recherche de bornes de recharge (REST), la cartographie (REST), la liste des véhicules (GraphQL), puis notre propre API JSON et l'interface web.

## Service SOAP

Service Spyne `TrajetService`, même structure que le TD1 (`ServiceBase` + `@rpc` → `Application(Soap11)` → `WsgiApplication`) :

- `calculer_temps_trajet(distance_km, autonomie_km, temps_recharge_min, vitesse_moyenne_kmh)` renvoie un type complexe `ResultatTrajet` : nombre de recharges, distance entre arrêts, temps de conduite, temps de recharge, temps total ;
- `calculer_cout(distance_km, consommation_kwh_100km, prix_kwh)` renvoie le coût en euros.

Les paramètres manquants ou invalides renvoient une **SOAP Fault** (`Client.ParametreManquant`, `Client.ParametreInvalide`).

Calcul : `nb_etapes = ⌈distance / autonomie⌉` et `nb_recharges = nb_etapes − 1`. Vitesse par défaut : 90 km/h. Prix par défaut : 0,40 €/kWh.

## Lancer

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python services\soap_trajet.py
```

WSDL : http://127.0.0.1:8000/?wsdl (testable avec SoapUI).

## Tests

```powershell
.\.venv\Scripts\python -m pytest
```

Les tests démarrent le vrai serveur Spyne dans un thread et l'interrogent avec Zeep, comme le ferait n'importe quel client.
