# -*- coding: utf-8 -*-
"""
Client du SERVICE 2 (REST) : bornes de recharge IRVE (Open Data Réseaux Énergies).

API Opendatasoft "explore v2.1" :
  GET .../catalog/datasets/bornes-irve/records?where=...&order_by=...&limit=...
Réponse JSON : {"total_count": N, "results": [ {...une borne...}, ... ]}

ATTENTION (constaté en testant l'API) : dans ce jeu de données, le champ géographique
"coordonneesxy" est enregistré avec latitude et longitude INVERSÉES. Pour une recherche autour
de (lat, lon) il faut donc écrire geom'POINT(lat lon)' au lieu du POINT(lon lat) habituel.
Pour placer la borne sur la carte, on utilise les champs consolidated_latitude/longitude
qui, eux, sont corrects.
"""
import re

import requests

from .erreurs import ServiceIndisponible

URL = 'https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets/bornes-irve/records'
HEADERS = {'User-Agent': 'ETRS013-planificateur-VE/1.0 (projet etudiant)'}
CHAMPS = ('nom_station,adresse_station,consolidated_commune,consolidated_latitude,'
          'consolidated_longitude,puissance_nominale,nbre_pdc,nom_operateur,horaires')


def _requete(lat, lon, rayon_km, puissance_min_kw, limite):
    point = f"geom'POINT({lat} {lon})'"            # inversion volontaire, voir docstring
    where = f"within_distance(coordonneesxy, {point}, {rayon_km}km)"
    if puissance_min_kw:
        where += f" AND puissance_nominale >= {puissance_min_kw}"
    params = {
        'where': where,
        'order_by': f"distance(coordonneesxy, {point})",   # la plus proche en premier
        'select': CHAMPS,
        'limit': limite,
    }
    try:
        r = requests.get(URL, params=params, headers=HEADERS, timeout=20)
        r.raise_for_status()
        return r.json().get('results', [])
    except requests.RequestException:
        raise ServiceIndisponible("API des bornes IRVE injoignable")


def _nettoyer_adresse(adresse):
    """Certaines adresses sont au format "[rue][code postal][ville]" : on les remet à plat."""
    if adresse and adresse.startswith('['):
        return ' '.join(p for p in adresse.strip('[]').split('][') if p)
    return adresse


def _nettoyer_commune(commune):
    """"26140 Saint-Rambert-d'Albon" -> "Saint-Rambert-d'Albon" ; "Thillois 51370 France" -> "Thillois" """
    mots = [m for m in commune.split() if not m.isdigit() and m.lower() != 'france']
    return ' '.join(mots) or commune


def _commune_depuis_adresse(brut):
    """Repli quand la commune n'est pas renseignée : on la déduit de l'adresse.
    "[..][..][Ville]" -> "Ville" ; "rue, 26140 Ville" ou "rue 74000 Ville" -> "Ville" (après le code postal)."""
    if brut.startswith('['):
        return brut.strip('[]').split('][')[-1]
    dernier = brut.split(',')[-1]
    apres_cp = re.search(r'\b\d{5}\s+(.+)', dernier)
    if apres_cp and apres_cp.group(1).strip().lower() != 'france':
        return apres_cp.group(1)
    return dernier          # ex. "Ville 51370 France" : _nettoyer_commune retire CP et pays


def _formater(b):
    adresse = _nettoyer_adresse(b.get('adresse_station'))
    commune = b.get('consolidated_commune')
    if not commune and b.get('adresse_station'):
        commune = _commune_depuis_adresse(b['adresse_station'])
    return {
        'nom': b.get('nom_station'),
        'adresse': adresse,
        'ville': _nettoyer_commune(commune.strip()) if commune else None,
        'lat': b.get('consolidated_latitude'),
        'lon': b.get('consolidated_longitude'),
        'puissance_kw': b.get('puissance_nominale'),
        'nb_points_charge': b.get('nbre_pdc'),
        'operateur': b.get('nom_operateur'),
        'horaires': b.get('horaires'),
    }


def bornes_proches(lat, lon, rayon_km=10, puissance_min_kw=None, limite=10):
    """Liste des bornes autour d'un point GPS (de la plus proche à la plus lointaine)."""
    return [_formater(b) for b in _requete(lat, lon, rayon_km, puissance_min_kw, limite)
            if b.get('consolidated_latitude') is not None]


def borne_pour_arret(lat, lon):
    """
    Choisit la borne d'un arrêt recharge : on cherche d'abord une borne RAPIDE (>= 50 kW)
    proche, puis on élargit progressivement. Retourne None si rien n'est trouvé.
    """
    for rayon, puissance in ((15, 50), (30, 50), (30, None), (60, None)):
        bornes = bornes_proches(lat, lon, rayon, puissance, limite=1)
        if bornes:
            return bornes[0]
    return None
