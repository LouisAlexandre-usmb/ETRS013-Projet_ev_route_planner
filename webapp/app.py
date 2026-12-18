# -*- coding: utf-8 -*-
"""
Application web principale (Flask) - planificateur de trajet en véhicule électrique.

Elle joue deux rôles :
  - CLIENT des services distants (SOAP, REST bornes, REST cartographie)
  - FOURNISSEUR de sa propre API REST/JSON (SERVICE 5)

Lancer :  python webapp/app.py        puis ouvrir http://127.0.0.1:5000/api
"""
import os

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from clients import bornes_client, carto_client, soap_client
from clients.erreurs import ParametreInvalide, ServiceIndisponible

app = Flask(__name__)
app.json.ensure_ascii = False       # accents lisibles dans le JSON
app.json.sort_keys = False


# --- Gestion des erreurs : toujours une réponse JSON avec un code HTTP adapté ----------
# 4xx = le client a fait quelque chose d'incorrect, 5xx = le serveur (cf. cours REST)
@app.errorhandler(ParametreInvalide)
def erreur_parametre(e):
    return jsonify({'erreur': str(e)}), 400


@app.errorhandler(ServiceIndisponible)
def erreur_service(e):
    return jsonify({'erreur': str(e)}), 503


@app.errorhandler(HTTPException)
def erreur_http(e):
    """Erreurs HTTP générées par Flask (404 URL inconnue, 405 méthode non autorisée...).
    Sans ce gestionnaire, Flask répondrait par une page HTML, illisible pour un client JSON."""
    return jsonify({'erreur': e.description}), e.code


@app.errorhandler(Exception)
def erreur_interne(e):
    """Toute autre exception est un bug de NOTRE côté -> 500, et non 400."""
    app.logger.exception(e)
    return jsonify({'erreur': "Erreur interne du serveur"}), 500


def nombre(nom, obligatoire=False):
    """Lit un paramètre numérique de l'URL (?nom=valeur)."""
    valeur = request.args.get(nom)
    if valeur in (None, ''):
        if obligatoire:
            raise ParametreInvalide(f"Paramètre '{nom}' obligatoire")
        return None
    try:
        return float(valeur)
    except ValueError:
        raise ParametreInvalide(f"Paramètre '{nom}' : nombre attendu")


# --- SERVICE 5 : notre API REST (JSON) -----------------------------------------------
@app.route('/api')
def api_documentation():
    """Point d'entrée : liste des ressources disponibles."""
    return jsonify({
        'description': "API du planificateur de trajet en véhicule électrique (ETRS013)",
        'ressources': {
            'GET /api/bornes?lat=&lon=[&rayon=]': "Bornes de recharge autour d'un point GPS",
            'GET /api/villes?q=': "Suggestions de villes pour l'auto-complétion (2 lettres minimum)",
            'GET /api/temps-trajet?distance=&autonomie=&recharge=[&vitesse=]':
                "Calcul du temps de trajet (relais vers le service SOAP)",
        },
        'wsdl_soap': soap_client.WSDL_URL,
    })


@app.route('/api/bornes')
def api_bornes():
    lat, lon = nombre('lat', True), nombre('lon', True)
    rayon = nombre('rayon') or 10
    # Validation ici : sinon l'API IRVE refuse la requête et l'erreur passerait pour une panne (503)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ParametreInvalide("Coordonnées GPS invalides (lat entre -90 et 90, lon entre -180 et 180)")
    if not 0 < rayon <= 100:
        raise ParametreInvalide("Le rayon doit être compris entre 0 et 100 km")
    return jsonify(bornes_client.bornes_proches(lat, lon, rayon_km=rayon, limite=20))


@app.route('/api/villes')
def api_villes():
    texte = request.args.get('q', '').strip()
    if len(texte) < 2:                 # trop court : trop de résultats, on ne dérange pas l'API
        return jsonify([])
    return jsonify(carto_client.suggerer_villes(texte.lower()))


@app.route('/api/temps-trajet')
def api_temps_trajet():
    resultat = soap_client.calculer_temps_trajet(
        nombre('distance', True), nombre('autonomie', True),
        nombre('recharge', True), nombre('vitesse'))
    return jsonify(resultat)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print(f"API : http://127.0.0.1:{port}/api")
    app.run(host='0.0.0.0', port=port, debug=os.environ.get('FLASK_DEBUG') == '1')
