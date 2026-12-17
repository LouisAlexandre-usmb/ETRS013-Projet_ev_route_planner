# -*- coding: utf-8 -*-
"""
Tests du service SOAP : on démarre le vrai serveur Spyne dans un thread et on l'interroge
avec Zeep, exactement comme le ferait n'importe quel client (WSDL -> requête SOAP -> réponse).
"""
import threading
from wsgiref.simple_server import WSGIRequestHandler, make_server

import pytest
from zeep import Client
from zeep.exceptions import Fault

import soap_trajet


class HandlerSilencieux(WSGIRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope='module')
def client():
    serveur = make_server('127.0.0.1', 0, soap_trajet.wsgi_application, handler_class=HandlerSilencieux)
    port = serveur.server_port            # port libre choisi par l'OS
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    yield Client(f'http://127.0.0.1:{port}/?wsdl')
    serveur.shutdown()


def test_wsdl_expose_les_operations(client):
    operations = client.service._binding._operations.keys()
    assert {'calculer_temps_trajet', 'calculer_cout'} <= set(operations)


def test_trajet_avec_une_recharge(client):
    r = client.service.calculer_temps_trajet(543, 300, 30, 90)
    assert r.nb_recharges == 1
    assert r.temps_conduite_min == 362            # 543 km à 90 km/h
    assert r.temps_recharge_total_min == 30
    assert r.temps_total_min == 392
    assert r.temps_total_texte == '6h32'
    assert r.distance_entre_arrets_km == 271.5


def test_trajet_sans_recharge(client):
    r = client.service.calculer_temps_trajet(100, 300, 30, 100)
    assert r.nb_recharges == 0
    assert r.temps_total_min == 60


def test_distance_exactement_egale_a_l_autonomie(client):
    assert client.service.calculer_temps_trajet(300, 300, 30, 90).nb_recharges == 0
    assert client.service.calculer_temps_trajet(301, 300, 30, 90).nb_recharges == 1


def test_vitesse_absente_utilise_la_valeur_par_defaut(client):
    r = client.service.calculer_temps_trajet(90, 300, 30, None)
    assert r.temps_conduite_min == 60             # 90 km à 90 km/h par défaut


def test_parametre_invalide_renvoie_une_soap_fault(client):
    with pytest.raises(Fault) as erreur:
        client.service.calculer_temps_trajet(-10, 300, 30, 90)
    assert "doivent être > 0" in erreur.value.message


def test_parametre_manquant_renvoie_une_soap_fault(client):
    with pytest.raises(Fault):
        client.service.calculer_temps_trajet(None, 300, 30, 90)


def test_calcul_du_cout(client):
    # 500 km * 18 kWh/100 km * 0,50 EUR = 45 EUR
    assert client.service.calculer_cout(500, 18, 0.5) == 45.0
    # prix absent -> prix par défaut (0,40 EUR/kWh)
    assert client.service.calculer_cout(500, 18, None) == 36.0
