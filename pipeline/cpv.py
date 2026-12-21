"""Short French labels of the 4-digit CPV groups of division 45 (construction work), for the site.

Shortened from the official CPV 2008 nomenclature. `trade_label` never fails: an unknown code gets a generic label.
"""

CPV4_LABELS = {
    "4500": "Travaux de construction (code général)",
    "4510": "Préparation de chantier",
    "4511": "Démolition et terrassement",
    "4512": "Sondages et forages",
    "4520": "Bâtiments et génie civil",
    "4521": "Construction de bâtiments",
    "4522": "Ouvrages d'art et génie civil",
    "4523": "Voirie, réseaux et canalisations",
    "4524": "Ouvrages hydrauliques",
    "4525": "Installations industrielles",
    "4526": "Charpente, couverture et travaux spéciaux",
    "4530": "Équipement du bâtiment",
    "4531": "Électricité",
    "4532": "Isolation",
    "4533": "Plomberie, chauffage et ventilation",
    "4534": "Clôtures et installations de sécurité",
    "4535": "Installations mécaniques",
    "4540": "Finitions du bâtiment",
    "4541": "Plâtrerie",
    "4542": "Menuiserie",
    "4543": "Revêtements de sols et de murs",
    "4544": "Peinture et vitrerie",
    "4545": "Autres travaux de finition",
    "4550": "Location de matériel avec opérateur",
}


def trade_label(cpv4: str) -> str:
    """Label of a 4-digit CPV group ("4523" -> "Voirie, réseaux et canalisations")."""
    code = str(cpv4 or "")[:4]
    if code in CPV4_LABELS:
        return CPV4_LABELS[code]
    return f"Autres travaux (CPV {code})" if code.isdigit() else "Métier non précisé"
