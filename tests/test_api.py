# -*- coding: utf-8 -*-
"""Tests de NOTRE API REST (service 5) avec le client de test de Flask (services distants simulés)."""
import pytest

import app as module_app
from clients import carto_client, soap_client
from clients.erreurs import ServiceIndisponible


@pytest.fixture
def client():
    return module_app.app.test_client()


def test_documentation(client):
    rep = client.get('/api')
    assert rep.status_code == 200 and 'ressources' in rep.get_json()


def test_temps_trajet_relaie_le_service_soap(client, monkeypatch):
    recu = []
    monkeypatch.setattr(soap_client, 'calculer_temps_trajet',
                        lambda *a: recu.append(a) or {'temps_total_min': 392})
    rep = client.get('/api/temps-trajet?distance=543&autonomie=300&recharge=30')
    assert rep.status_code == 200 and rep.get_json() == {'temps_total_min': 392}
    assert recu == [(543.0, 300.0, 30.0, None)]      # vitesse absente -> valeur par défaut du SOAP


def test_temps_trajet_parametre_non_numerique(client):
    rep = client.get('/api/temps-trajet?distance=abc&autonomie=300&recharge=30')
    assert rep.status_code == 400 and 'nombre attendu' in rep.get_json()['erreur']


def test_service_soap_eteint_503(client, monkeypatch):
    def leve(*a):
        raise ServiceIndisponible("Service SOAP injoignable")
    monkeypatch.setattr(soap_client, 'calculer_temps_trajet', leve)
    rep = client.get('/api/temps-trajet?distance=100&autonomie=50&recharge=10')
    assert rep.status_code == 503


def test_bornes_lat_obligatoire(client):
    assert client.get('/api/bornes?lon=5').status_code == 400


def test_bornes_parametres_hors_limites_400(client):
    """Valeurs impossibles : erreur du client (400), pas une panne de l'API IRVE (503)."""
    assert client.get('/api/bornes?lat=1000&lon=5').status_code == 400
    assert client.get('/api/bornes?lat=45&lon=5&rayon=-5').status_code == 400
    assert client.get('/api/bornes?lat=45&lon=5&rayon=5000').status_code == 400


def test_villes_texte_trop_court(client, monkeypatch):
    def interdit(*a):
        raise AssertionError("l'API ne doit pas être appelée")
    monkeypatch.setattr(carto_client, 'suggerer_villes', interdit)
    assert client.get('/api/villes?q=a').get_json() == []


def test_villes_suggestions(client, monkeypatch):
    monkeypatch.setattr(carto_client, 'suggerer_villes', lambda q: [{'nom': 'Annecy', 'recu': q}])
    assert client.get('/api/villes?q=Ann').get_json() == [{'nom': 'Annecy', 'recu': 'ann'}]


def test_suggerer_villes_filtre_l_outre_mer(monkeypatch):
    class FausseReponse:
        def raise_for_status(self):
            pass

        def json(self):
            return [
                {'nom': 'Saint-Denis', 'departement': {'code': '974', 'nom': 'La Réunion'},
                 'centre': {'coordinates': [55.4, -20.9]}},
                {'nom': 'Saint-Denis', 'departement': {'code': '93', 'nom': 'Seine-Saint-Denis'},
                 'centre': {'coordinates': [2.35, 48.93]}},
            ]
    monkeypatch.setattr(carto_client.requests, 'get', lambda *a, **k: FausseReponse())
    carto_client.suggerer_villes.cache_clear()
    villes = carto_client.suggerer_villes('saint-den-test')
    assert len(villes) == 1
    assert villes[0]['libelle'] == 'Saint-Denis, Seine-Saint-Denis'
    assert (villes[0]['lat'], villes[0]['lon']) == (48.93, 2.35)


# --- Erreurs : toujours du JSON, et le bon code (4xx client / 5xx serveur) ------------
def test_url_inconnue_404_en_json(client):
    rep = client.get('/api/inexistant')
    assert rep.status_code == 404
    assert rep.is_json and 'erreur' in rep.get_json()


def test_methode_non_autorisee_405_en_json(client):
    rep = client.post('/api/bornes')
    assert rep.status_code == 405
    assert rep.is_json and 'erreur' in rep.get_json()


def test_bug_interne_donne_500_et_pas_400(client, monkeypatch):
    """Une ValueError levée par NOTRE code est un bug serveur, pas une faute du client."""
    def bug(*a):
        raise ValueError("bug dans le client carto")
    monkeypatch.setattr(carto_client, 'suggerer_villes', bug)
    rep = client.get('/api/villes?q=Annecy')
    assert rep.status_code == 500
    assert rep.get_json() == {'erreur': "Erreur interne du serveur"}


class _FauxClientSoap:
    """Faux client Zeep dont l'opération lève la SOAP Fault donnée."""
    def __init__(self, fault):
        def operation(*args):
            raise fault
        self.service = type('Service', (), {'calculer_temps_trajet': staticmethod(operation)})


def test_soap_fault_client_donne_400(client, monkeypatch):
    from zeep.exceptions import Fault
    faux = _FauxClientSoap(Fault("Distance invalide", code='soap11env:Client.ParametreInvalide'))
    monkeypatch.setattr(soap_client, '_get_client', lambda: faux)
    rep = client.get('/api/temps-trajet?distance=-5&autonomie=50&recharge=10')
    assert rep.status_code == 400 and 'Distance invalide' in rep.get_json()['erreur']


def test_soap_fault_serveur_donne_503(client, monkeypatch):
    from zeep.exceptions import Fault
    faux = _FauxClientSoap(Fault("Plantage interne", code='soap11env:Server'))
    monkeypatch.setattr(soap_client, '_get_client', lambda: faux)
    rep = client.get('/api/temps-trajet?distance=100&autonomie=50&recharge=10')
    assert rep.status_code == 503


# --- Données IRVE : nettoyage des adresses ------------------------------------------
def test_nettoyage_adresses_bornes():
    from clients import bornes_client
    b = bornes_client._formater({'nom_station': 'S', 'adresse_station': '[1 rue X][74000][Annecy]',
                                 'consolidated_commune': None, 'consolidated_latitude': 1,
                                 'consolidated_longitude': 2})
    assert b['adresse'] == '1 rue X 74000 Annecy' and b['ville'] == 'Annecy'
    b = bornes_client._formater({'adresse_station': 'Aire de X, 26140 Saint-Rambert',
                                 'consolidated_commune': None})
    assert b['ville'] == 'Saint-Rambert'
    assert bornes_client._nettoyer_commune('Thillois 51370 France') == 'Thillois'


def test_ville_deduite_d_une_adresse_sans_virgule():
    """Adresse "rue CP Ville" sans virgule : la ville est ce qui suit le code postal."""
    from clients import bornes_client
    b = bornes_client._formater({'adresse_station': 'Rue des Glières 74000 Annecy',
                                 'consolidated_commune': None})
    assert b['ville'] == 'Annecy'
    b = bornes_client._formater({'adresse_station': '1 Rue Thomas Ruphy, Annecy 74000 France',
                                 'consolidated_commune': None})
    assert b['ville'] == 'Annecy'
