# Mini-projet ETRS013 : planificateur de trajet en véhicule électrique

Projet universitaire réalisé dans le cadre du **Master 2 TRI** de l'**Université Savoie Mont Blanc**, ressource **ETRS013 - Architectures orientées service**.

Ce projet académique a pour but d'apprendre à concevoir une application à partir de services web : consommer et exposer des services **SOAP**, **REST** et **GraphQL**, les orchestrer dans une même application, documenter une API pour qu'un tiers puisse l'utiliser, puis déployer le tout dans le cloud.

## L'application

L'utilisateur choisira son véhicule, une ville de départ et une ville d'arrivée.
L'application calculera l'itinéraire, le **nombre d'arrêts recharge**, la **borne la plus proche**
de chaque arrêt, le **temps total** (conduite + recharges) et le **coût**, puis affichera tout sur une carte.

Langage : **Python**, dans la continuité du TD1 (Spyne pour le service SOAP, Zeep pour le client SOAP, Flask pour le serveur web).

## Architecture

```
                         ┌─────────────────────────────────────────────┐
 Navigateur  ──JSON──►   │  webapp/app.py  (Flask, port 5000)          │
                         │  = orchestrateur + API REST (/api/…)        │
                         └──┬──────────┬───────────┬────────────┬──────┘
 Client tiers ──JSON──►     │ SOAP     │ REST      │ REST       │ GraphQL
                            ▼ (Zeep)   ▼           ▼            ▼
                    services/     API bornes   Nominatim,     API véhicules
                    soap_trajet   IRVE (ODRE)  OSRM, API Géo  (à venir)
                    (Spyne :8000)
```

## État actuel

- **Service SOAP** (Spyne) : calcul du temps de trajet et du coût.
- **API Flask** : premières routes JSON, relais vers le service SOAP (client Zeep), recherche de bornes de recharge et suggestions de villes.
- **Clients REST** : bornes IRVE (Open Data Réseaux Énergies) et cartographie (Nominatim, OSRM, API Géo).

Reste à intégrer : la liste des véhicules (GraphQL), le calcul de l'itinéraire complet avec ses arrêts recharge, la documentation de l'API et l'interface web.

## Service SOAP

Service Spyne `TrajetService`, même structure que le TD1 (`ServiceBase` + `@rpc` → `Application(Soap11)` → `WsgiApplication`) :

- `calculer_temps_trajet(distance_km, autonomie_km, temps_recharge_min, vitesse_moyenne_kmh)` renvoie un type complexe `ResultatTrajet` : nombre de recharges, distance entre arrêts, temps de conduite, temps de recharge, temps total ;
- `calculer_cout(distance_km, consommation_kwh_100km, prix_kwh)` renvoie le coût en euros.

Les paramètres manquants ou invalides renvoient une **SOAP Fault** (`Client.ParametreManquant`, `Client.ParametreInvalide`).

Calcul : `nb_etapes = ⌈distance / autonomie⌉` et `nb_recharges = nb_etapes − 1`. Vitesse par défaut : 90 km/h. Prix par défaut : 0,40 €/kWh.

## Services REST consommés

- **Bornes de recharge** : API Opendatasoft du jeu « bornes-irve » (ODRE), requête géographique `within_distance` triée par distance. Particularité : dans le champ `coordonneesxy`, latitude et longitude sont inversées, la requête s'écrit donc `POINT(lat lon)` (expliqué dans `bornes_client.py`).
- **Cartographie** : Nominatim (ville → coordonnées GPS), OSRM (itinéraire routier : distance, durée, tracé) et API Géo `geo.api.gouv.fr` pour les suggestions de villes (Nominatim interdit l'auto-complétion dans ses règles d'utilisation). Aucune clé d'API n'est nécessaire.

## API REST du projet

| Méthode et URL | Rôle |
|---|---|
| `GET /api` | Point d'entrée (liste des ressources) |
| `GET /api/bornes?lat=45.9&lon=6.12[&rayon=10]` | Bornes autour d'un point |
| `GET /api/villes?q=ann` | Suggestions de villes (2 lettres minimum) |
| `GET /api/temps-trajet?distance=543&autonomie=300&recharge=30[&vitesse=90]` | Relais vers le service SOAP |

Les erreurs sont toujours renvoyées en JSON (`{"erreur": "..."}`), avec la règle du cours REST : **4xx = le client s'est trompé, 5xx = le serveur a échoué**.

- `400` : paramètre absent ou invalide, ou SOAP Fault `Client.*` (paramètres refusés par le service SOAP) ;
- `404` / `405` : URL inconnue ou méthode non autorisée ;
- `500` : bug du code de l'application (toute autre exception) ;
- `503` : service distant injoignable ou SOAP Fault `Server.*`.

## Lancer

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python services\soap_trajet.py   # http://127.0.0.1:8000/?wsdl
.\.venv\Scripts\python webapp\app.py             # http://127.0.0.1:5000/api
```

Une console par service. Le WSDL est testable avec SoapUI.

## Tests

```powershell
.\.venv\Scripts\python -m pytest tests -v
```

- **service SOAP** : le vrai serveur Spyne est démarré dans un thread et interrogé avec Zeep, comme le ferait n'importe quel client ;
- **API REST** : client de test de Flask, services distants simulés (monkeypatch) : codes HTTP, paramètres, erreurs toujours en JSON, SOAP Fault client (400) ou serveur (503).
