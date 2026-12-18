# -*- coding: utf-8 -*-
"""
Client du SERVICE 1 (SOAP) avec Zeep, comme au TD1 (étape 4 / étape 7).

Zeep lit le WSDL, connaît les opérations et leurs types, construit l'enveloppe SOAP,
envoie la requête HTTP POST et convertit la réponse XML en objets Python.
"""
import os

from requests.exceptions import ConnectionError as RequestsConnectionError
from zeep import Client
from zeep.exceptions import Fault
from zeep.helpers import serialize_object

from .erreurs import ParametreInvalide, ServiceIndisponible

WSDL_URL = os.environ.get('SOAP_WSDL', 'http://127.0.0.1:8000/?wsdl')

_client = None   # le WSDL n'est téléchargé et analysé qu'une seule fois


def _get_client():
    global _client
    if _client is None:
        _client = Client(WSDL_URL)
    return _client


def _appeler(nom_operation, *args):
    global _client
    try:
        operation = getattr(_get_client().service, nom_operation)
        return operation(*args)
    except Fault as fault:                       # erreur renvoyée par le service (SOAP Fault)
        # faultcode "Client.*" : les paramètres envoyés sont invalides -> erreur du client (400)
        # sinon (faultcode "Server.*") : le service SOAP a lui-même échoué -> erreur serveur (503)
        if 'Client' in (fault.code or ''):
            raise ParametreInvalide(f"Service SOAP : {fault.message}")
        raise ServiceIndisponible(f"Service SOAP en erreur : {fault.message}")
    except (RequestsConnectionError, OSError):   # service éteint / injoignable
        _client = None                            # on retentera de lire le WSDL au prochain appel
        raise ServiceIndisponible(f"Service SOAP injoignable ({WSDL_URL}). Est-il lancé ?")


def calculer_temps_trajet(distance_km, autonomie_km, temps_recharge_min, vitesse_moyenne_kmh):
    """Retourne un dict : nb_recharges, temps_total_min, temps_total_texte, ..."""
    resultat = _appeler('calculer_temps_trajet', distance_km, autonomie_km,
                        temps_recharge_min, vitesse_moyenne_kmh)
    return dict(serialize_object(resultat))     # objet Zeep -> dict Python (sérialisable en JSON)


def calculer_cout(distance_km, consommation_kwh_100km, prix_kwh=None):
    return _appeler('calculer_cout', distance_km, consommation_kwh_100km, prix_kwh)
