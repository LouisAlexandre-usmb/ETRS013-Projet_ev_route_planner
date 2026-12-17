# -*- coding: utf-8 -*-
"""
SERVICE 1 - Service web SOAP (Spyne) : calcul du temps de trajet d'un véhicule électrique.

Même structure que le TD1 (helloWorldService.py) :
    ServiceBase + @rpc  ->  Application(Soap11)  ->  WsgiApplication  ->  serveur HTTP

Lancer :   python services/soap_trajet.py
WSDL   :   http://127.0.0.1:8000/?wsdl
"""
import math
import os

from spyne import Application, rpc, ServiceBase, ComplexModel, Fault
from spyne import Double, Integer, Unicode
from spyne.protocol.soap import Soap11
from spyne.server.wsgi import WsgiApplication

NAMESPACE = 'info802.vehicules.electriques.soap'

VITESSE_PAR_DEFAUT_KMH = 90.0     # si le client ne donne pas de vitesse moyenne
PRIX_KWH_PAR_DEFAUT = 0.40        # prix moyen d'un kWh sur borne rapide (EUR)


# --- Type complexe renvoyé par le service ----------------------------------------
# Spyne le traduit automatiquement en <xs:complexType name="ResultatTrajet"> dans le WSDL
# (cf. cours : élément <types> du WSDL).
class ResultatTrajet(ComplexModel):
    __namespace__ = NAMESPACE

    distance_km = Double             # distance totale du trajet
    autonomie_km = Double            # autonomie utilisée pour le calcul
    nb_recharges = Integer           # nombre d'arrêts recharge nécessaires
    distance_entre_arrets_km = Double  # longueur d'une étape (arrêts répartis uniformément)
    temps_conduite_min = Integer     # temps passé à rouler
    temps_recharge_total_min = Integer  # temps passé aux bornes
    temps_total_min = Integer        # conduite + recharges
    temps_total_texte = Unicode      # ex. "7h57"


def formater_duree(minutes):
    """125 -> '2h05'"""
    return '%dh%02d' % (minutes // 60, minutes % 60)


def calculer(distance_km, autonomie_km, temps_recharge_min, vitesse_kmh):
    """Logique métier pure (séparée de Spyne pour pouvoir la tester facilement)."""
    # Nombre d'étapes = nombre de "pleins" nécessaires ; recharges = étapes - 1
    nb_etapes = max(1, math.ceil(distance_km / autonomie_km))
    nb_recharges = nb_etapes - 1

    temps_conduite = round(distance_km / vitesse_kmh * 60)
    temps_recharge_total = round(nb_recharges * temps_recharge_min)
    temps_total = temps_conduite + temps_recharge_total

    return ResultatTrajet(
        distance_km=round(distance_km, 1),
        autonomie_km=round(autonomie_km, 1),
        nb_recharges=nb_recharges,
        distance_entre_arrets_km=round(distance_km / nb_etapes, 1),
        temps_conduite_min=temps_conduite,
        temps_recharge_total_min=temps_recharge_total,
        temps_total_min=temps_total,
        temps_total_texte=formater_duree(temps_total),
    )


# --- Le service ----------------------------------------------------------------------
class TrajetService(ServiceBase):
    """Chaque méthode @rpc devient une opération SOAP décrite dans le WSDL."""

    @rpc(Double, Double, Double, Double, _returns=ResultatTrajet)
    def calculer_temps_trajet(ctx, distance_km, autonomie_km, temps_recharge_min, vitesse_moyenne_kmh):
        # Paramètres obligatoires absents -> SOAP Fault (faultcode / faultstring, cf. cours)
        if distance_km is None or autonomie_km is None or temps_recharge_min is None:
            raise Fault(faultcode='Client.ParametreManquant',
                        faultstring="distance_km, autonomie_km et temps_recharge_min sont obligatoires")
        if distance_km <= 0 or autonomie_km <= 0 or temps_recharge_min < 0:
            raise Fault(faultcode='Client.ParametreInvalide',
                        faultstring="La distance et l'autonomie doivent être > 0, le temps de recharge >= 0")

        vitesse = vitesse_moyenne_kmh if vitesse_moyenne_kmh and vitesse_moyenne_kmh > 0 else VITESSE_PAR_DEFAUT_KMH
        return calculer(distance_km, autonomie_km, temps_recharge_min, vitesse)

    @rpc(Double, Double, Double, _returns=Double)
    def calculer_cout(ctx, distance_km, consommation_kwh_100km, prix_kwh):
        """Coût énergétique du trajet en euros."""
        if distance_km is None or consommation_kwh_100km is None:
            raise Fault(faultcode='Client.ParametreManquant',
                        faultstring="distance_km et consommation_kwh_100km sont obligatoires")
        if distance_km < 0 or consommation_kwh_100km <= 0:
            raise Fault(faultcode='Client.ParametreInvalide',
                        faultstring="Valeurs négatives ou nulles interdites")
        prix = prix_kwh if prix_kwh and prix_kwh > 0 else PRIX_KWH_PAR_DEFAUT
        return round(distance_km / 100 * consommation_kwh_100km * prix, 2)


# --- L'application Spyne (identique au TD1) -----------------------------------------
application = Application(
    [TrajetService],
    NAMESPACE,                               # targetNamespace du WSDL
    in_protocol=Soap11(validator='lxml'),    # requêtes validées par rapport au schéma XML
    out_protocol=Soap11(),
)
wsgi_application = WsgiApplication(application)


if __name__ == '__main__':
    from wsgiref.simple_server import make_server

    port = int(os.environ.get('PORT', 8000))   # PORT : utile plus tard pour le cloud
    server = make_server('0.0.0.0', port, wsgi_application)
    print(f"Service SOAP 'TrajetService' démarré : http://127.0.0.1:{port}/?wsdl")
    server.serve_forever()
