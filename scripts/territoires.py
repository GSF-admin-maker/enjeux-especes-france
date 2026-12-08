"""Référentiel des territoires de métropole : nouvelles régions, anciennes régions (avant 2016), départements.
Libellés identiques au fichier de référence BD_Statuts (onglet Base, bloc Localités)."""

NOUVELLES = {  # code INSEE -> libellé
    '84': 'Auvergne-Rhône-Alpes', '27': 'Bourgogne-Franche-Comté', '53': 'Bretagne', '24': 'Centre-Val-de-Loire',
    '94': 'Corse', '44': 'Grand Est', '32': 'Hauts-de-France', '11': 'Ile-de-France', '28': 'Normandie',
    '75': 'Nouvelle-Aquitaine', '76': 'Occitanie', '52': 'Pays de la Loire', '93': "Provence-Alpes-Côte d'Azur",
}
ANCIENNES = {  # code INSEE -> (libellé, nouvelle région, abréviation)
    '83': ('Auvergne', '84', 'Auvergne'), '82': ('Rhône-Alpes', '84', 'Rh.-Alpes'),
    '26': ('Bourgogne', '27', 'Bourgogne'), '43': ('Franche-Comté', '27', 'Fr.-Comté'),
    '53': ('Bretagne (anc. région)', '53', 'Bretagne'), '24': ('Centre', '24', 'Centre'),
    '94': ('Corse (anc. région)', '94', 'Corse'), '42': ('Alsace', '44', 'Alsace'),
    '21': ('Champagne-Ardenne', '44', 'Ch.-Ardenne'), '41': ('Lorraine', '44', 'Lorraine'),
    '31': ('Nord-Pas-de-Calais', '32', 'NPDC'), '22': ('Picardie', '32', 'Picardie'),
    '11': ('Ile-de-France (anc. région)', '11', 'IDF'), '25': ('Basse-Normandie', '28', 'Basse-Norm.'),
    '23': ('Haute-Normandie', '28', 'Hte.-Norm.'), '72': ('Aquitaine', '75', 'Aquitaine'),
    '74': ('Limousin', '75', 'Limousin'), '54': ('Poitou-Charentes', '75', 'Poitou-Ch.'),
    '91': ('Languedoc-Roussillon', '76', 'LR'), '73': ('Midi-Pyrénées', '76', 'Midi-Pyr.'),
    '52': ('Pays de la Loire (anc. région)', '52', 'PDL'), '93': ("Provence-Alpes-Côte d'Azur (anc. région)", '93', 'PACA'),
}
DEPARTEMENTS = {  # code -> (libellé, code ancienne région)
    '01': ('Ain', '82'), '02': ('Aisne', '22'), '03': ('Allier', '83'), '04': ('Alpes-de-Haute-Provence', '93'), '05': ('Hautes-Alpes', '93'),
    '06': ('Alpes-Maritimes', '93'), '07': ('Ardèche', '82'), '08': ('Ardennes', '21'), '09': ('Ariège', '73'), '10': ('Aube', '21'),
    '11': ('Aude', '91'), '12': ('Aveyron', '73'), '13': ('Bouches-du-Rhône', '93'), '14': ('Calvados', '25'), '15': ('Cantal', '83'),
    '16': ('Charente', '54'), '17': ('Charente-Maritime', '54'), '18': ('Cher', '24'), '19': ('Corrèze', '74'), '2A': ('Corse-du-Sud', '94'),
    '2B': ('Haute-Corse', '94'), '21': ("Côte-d'Or", '26'), '22': ("Côtes-d'Armor", '53'), '23': ('Creuse', '74'), '24': ('Dordogne', '72'),
    '25': ('Doubs', '43'), '26': ('Drôme', '82'), '27': ('Eure', '23'), '28': ('Eure-et-Loir', '24'), '29': ('Finistère', '53'),
    '30': ('Gard', '91'), '31': ('Haute-Garonne', '73'), '32': ('Gers', '73'), '33': ('Gironde', '72'), '34': ('Hérault', '91'),
    '35': ('Ille-et-Vilaine', '53'), '36': ('Indre', '24'), '37': ('Indre-et-Loire', '24'), '38': ('Isère', '82'), '39': ('Jura', '43'),
    '40': ('Landes', '72'), '41': ('Loir-et-Cher', '24'), '42': ('Loire', '82'), '43': ('Haute-Loire', '83'), '44': ('Loire-Atlantique', '52'),
    '45': ('Loiret', '24'), '46': ('Lot', '73'), '47': ('Lot-et-Garonne', '72'), '48': ('Lozère', '91'), '49': ('Maine-et-Loire', '52'),
    '50': ('Manche', '25'), '51': ('Marne', '21'), '52': ('Haute-Marne', '21'), '53': ('Mayenne', '52'), '54': ('Meurthe-et-Moselle', '41'),
    '55': ('Meuse', '41'), '56': ('Morbihan', '53'), '57': ('Moselle', '41'), '58': ('Nièvre', '26'), '59': ('Nord', '31'),
    '60': ('Oise', '22'), '61': ('Orne', '25'), '62': ('Pas-de-Calais', '31'), '63': ('Puy-de-Dôme', '83'), '64': ('Pyrénées-Atlantiques', '72'),
    '65': ('Hautes-Pyrénées', '73'), '66': ('Pyrénées-Orientales', '91'), '67': ('Bas-Rhin', '42'), '68': ('Haut-Rhin', '42'), '69': ('Rhône', '82'),
    '70': ('Haute-Saône', '43'), '71': ('Saône-et-Loire', '26'), '72': ('Sarthe', '52'), '73': ('Savoie', '82'), '74': ('Haute-Savoie', '82'),
    '75': ('Paris', '11'), '76': ('Seine-Maritime', '23'), '77': ('Seine-et-Marne', '11'), '78': ('Yvelines', '11'), '79': ('Deux-Sèvres', '54'),
    '80': ('Somme', '22'), '81': ('Tarn', '73'), '82': ('Tarn-et-Garonne', '73'), '83': ('Var', '93'), '84': ('Vaucluse', '93'),
    '85': ('Vendée', '52'), '86': ('Vienne', '54'), '87': ('Haute-Vienne', '74'), '88': ('Vosges', '41'), '89': ('Yonne', '26'),
    '90': ('Territoire de Belfort', '43'), '91': ('Essonne', '11'), '92': ('Hauts-de-Seine', '11'), '93': ('Seine-Saint-Denis', '11'),
    '94': ('Val-de-Marne', '11'), '95': ("Val-d'Oise", '11'),
}
NAT_ETAT = 'France (État)'
NAT_TERR = 'France métropolitaine (Territoire)'


def territoire(cd_sig, niveau):
    """(type, code) BDC -> (niveau, libellé) de métropole, ou None si hors métropole.
    niveau : 'nat', 'reg' (nouvelle région), 'anc' (ancienne région), 'dep', 'eur', 'monde'."""
    s = cd_sig or ''
    if s == 'ETATFRA':
        return ('nat', NAT_ETAT)
    if s == 'TERFXFR':
        return ('nat', NAT_TERR)
    if s == 'EUROPE':
        return ('eur', 'Europe')
    if s == 'WORLD':
        return ('monde', 'Monde')
    if s.startswith('INSEER'):
        c = s[6:]
        if niveau == 'Ancienne région' and c in ANCIENNES:
            return ('anc', ANCIENNES[c][0])
        if niveau == 'Région' and c in NOUVELLES:
            return ('reg', NOUVELLES[c])
        return None
    if s.startswith('INSEED'):
        c = s[6:]
        return ('dep', DEPARTEMENTS[c][0]) if c in DEPARTEMENTS else None
    return None


def hierarchie():
    """Liste des départements avec ancienne et nouvelle région : [(dep, ancienne, nouvelle), ...]"""
    out = []
    for code, (dep, anc) in DEPARTEMENTS.items():
        a, n, _ = ANCIENNES[anc]
        out.append((dep, a, NOUVELLES[n]))
    return out
