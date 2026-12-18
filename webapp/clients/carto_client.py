# -*- coding: utf-8 -*-
"""
Client du SERVICE 3 (REST) : cartographie.

  - Nominatim (OpenStreetMap) : géocodage  "Annecy" -> (lat, lon)
        GET https://nominatim.openstreetmap.org/search?q=Annecy&format=json&limit=1
  - OSRM (Open Source Routing Machine) : calcul d'itinéraire routier
        GET https://router.project-osrm.org/route/v1/driving/lon1,lat1;lon2,lat2?geometries=geojson
    -> distance (m), durée (s) et tracé (liste de points) pour dessiner le trajet.

  - API Géo (geo.api.gouv.fr) : suggestions de communes pendant la saisie (auto-complétion)
        GET https://geo.api.gouv.fr/communes?nom=ann&boost=population&limit=6
    (Nominatim interdit l'auto-complétion dans ses règles d'utilisation, l'API Géo est faite pour ça)

L'affichage de la carte lui-même utilise les tuiles OpenStreetMap avec Leaflet (côté navigateur).
Aucune clé d'API n'est nécessaire.
"""
from functools import lru_cache

import requests

from .erreurs import ServiceIndisponible, VilleIntrouvable

NOMINATIM_URL = 'https://nominatim.openstreetmap.org/search'
OSRM_URL = 'https://router.project-osrm.org/route/v1/driving'
GEO_API_URL = 'https://geo.api.gouv.fr/communes'
# Nominatim exige un User-Agent identifiant l'application (règles d'utilisation OSM)
HEADERS = {'User-Agent': 'ETRS013-planificateur-VE/1.0 (projet etudiant)'}


@lru_cache(maxsize=1024)      # les mêmes débuts de mots reviennent souvent ("pa", "par"...)
def suggerer_villes(texte, limite=6):
    """Communes dont le nom ressemble à `texte`, les plus peuplées d'abord."""
    try:
        # timeout court : une suggestion qui arrive trop tard ne sert plus à rien
        r = requests.get(GEO_API_URL, timeout=5, params={
            'nom': texte, 'fields': 'nom,departement,centre', 'boost': 'population',
            'limit': limite + 4})      # on en demande un peu plus car on filtre l'outre-mer
        r.raise_for_status()
        communes = r.json()
    except requests.RequestException:
        raise ServiceIndisponible("Service de suggestion de villes (API Géo) injoignable")

    suggestions = []
    for c in communes:
        dep = c.get('departement') or {}
        if dep.get('code', '').startswith('97') or dep.get('code', '').startswith('98'):
            continue                   # outre-mer : pas de trajet routier depuis la métropole
        lon, lat = c['centre']['coordinates']
        suggestions.append({
            'nom': c['nom'],
            'departement': dep.get('nom'),
            'code_departement': dep.get('code'),
            # "Saint-Denis, Seine-Saint-Denis" : lève les homonymes et se géocode bien
            'libelle': f"{c['nom']}, {dep.get('nom')}" if dep.get('nom') else c['nom'],
            'lat': lat, 'lon': lon,
        })
    return suggestions[:limite]


@lru_cache(maxsize=256)       # cache : on ne redemande pas deux fois la même ville
def geocoder(ville):
    try:
        r = requests.get(NOMINATIM_URL, headers=HEADERS, timeout=15,
                         params={'q': ville, 'format': 'json', 'limit': 1,
                                 'countrycodes': 'fr,be,ch,lu,de,it,es'})
        r.raise_for_status()
        resultats = r.json()
    except requests.RequestException:
        raise ServiceIndisponible("Service de géocodage (Nominatim) injoignable")
    if not resultats:
        raise VilleIntrouvable(f"Ville introuvable : {ville}")
    res = resultats[0]
    return {'nom': res['display_name'].split(',')[0], 'nom_complet': res['display_name'],
            'lat': float(res['lat']), 'lon': float(res['lon'])}


def itineraire(depart, arrivee):
    """depart / arrivee : dicts {'lat', 'lon'}. Retourne distance, durée et tracé [[lat, lon], ...]."""
    coords = f"{depart['lon']},{depart['lat']};{arrivee['lon']},{arrivee['lat']}"   # OSRM : lon,lat
    try:
        r = requests.get(f"{OSRM_URL}/{coords}", timeout=30,
                         params={'overview': 'full', 'geometries': 'geojson'})
        r.raise_for_status()
        data = r.json()
    except requests.RequestException:
        raise ServiceIndisponible("Service d'itinéraire (OSRM) injoignable")
    if data.get('code') != 'Ok' or not data.get('routes'):
        raise VilleIntrouvable("Aucun itinéraire routier trouvé entre ces deux villes")

    route = data['routes'][0]
    # GeoJSON donne [lon, lat] ; Leaflet attend [lat, lon] -> on inverse
    trace = [[lat, lon] for lon, lat in route['geometry']['coordinates']]
    return {'distance_km': route['distance'] / 1000, 'duree_min': route['duration'] / 60, 'trace': trace}
