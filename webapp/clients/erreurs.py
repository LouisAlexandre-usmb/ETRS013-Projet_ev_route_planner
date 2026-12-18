# -*- coding: utf-8 -*-
"""Exceptions partagées par les clients des services distants."""


class ParametreInvalide(Exception):
    """Paramètre de requête absent ou invalide : erreur du CLIENT (-> HTTP 400).

    Exception dédiée plutôt que ValueError : une ValueError levée par un bug de NOTRE code
    doit donner une erreur serveur (500), pas faire croire au client qu'il s'est trompé.
    """


class ServiceIndisponible(Exception):
    """Un service distant ne répond pas ou renvoie une erreur technique (-> HTTP 503)."""


class VilleIntrouvable(Exception):
    """Ville inconnue ou aucun itinéraire possible (-> HTTP 404)."""
