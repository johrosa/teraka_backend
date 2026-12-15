#!/usr/bin/env python
"""
Charge un export standardisé V15 (quantification) dans une base de DÉVELOPPEMENT
LOCALE, pour tester le module Voucher. Refuse toute base autre que localhost.

Fichiers :
  - référentiel des communes (C_com_commune.xlsx : NOM_REGION, NOM_DISTRI,
    NOM_COMMUN, C_Com) ;
  - export de quantification (feuilles Info_petit_groupes, membres,
    1-petit_group, 2-bosquet, 3-arbre, especes_arbres).

Tables remplies (public) : communes, especes_arbres, campagne_suivi, pg_infos,
pg_gps, membre, bosquet_gps, arbre_gps, arbre_baseline (la quantification de
l'export devient la baseline de la campagne de suivi créée). Rejouable : les
lignes déjà présentes (même UUID / code) sont conservées telles quelles.

Limites, propres à un jeu de test :
  - l'export n'a pas de coordonnées : PG, bosquets et arbres reçoivent une
    géométrie factice (un point / un carré de 20 m près d'Amparafaravola) ;
  - pas de pg_suivi : l'effectif déclaré (contrôle d'écart) n'est pas chargé ;
  - un code commune absent du référentiel est corrigé s'il n'existe qu'une
    commune de même nom dans le même district (affiché à l'écran).

    cd teraka_backend && source .venv/bin/activate      # + pip install openpyxl
    export DATABASE_URL=postgres://postgres:<mdp>@localhost:5432/teraka
    python scripts/charger_donnees_test_v15.py <export.xlsx> --communes <C_com_commune.xlsx> \\
        --code-campagne AMPARAFA_2025-2026 --date-reference 2026-12-08
"""
import argparse
import datetime as dt
import os
import re
import sys
import unicodedata
from urllib.parse import urlparse

import openpyxl
import psycopg2
from psycopg2.extras import execute_values

SRID = 32738
CENTRE_LON_LAT = (48.21, -17.59)  # Amparafaravola (géométrie factice)


# ------------------------------------------------------------------ valeurs
def vide(v):
    return v is None or (isinstance(v, str) and v.strip() == '')


def s(v):
    return None if vide(v) else str(v).strip()


def u(v):
    return None if vide(v) else re.sub(r'[{}\s]', '', str(v)).lower()


def i(v):
    if vide(v):
        return None
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def f(v):
    try:
        return None if vide(v) else float(v)
    except (TypeError, ValueError):
        return None


def d(v):
    if vide(v):
        return None
    if isinstance(v, dt.datetime):
        return v
    if isinstance(v, dt.date):
        return dt.datetime(v.year, v.month, v.day)
    if isinstance(v, (int, float)):  # numéro de série Excel
        return dt.datetime(1899, 12, 30) + dt.timedelta(days=float(v))
    txt = str(v).strip().replace('T', ' ')
    for fmt in ('%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d/%m/%Y'):
        try:
            return dt.datetime.strptime(txt[:26], fmt)
        except ValueError:
            pass
    return None


def oui(v):
    t = (s(v) or '').upper()
    return True if t in ('OUI', 'TRUE', '1', 'YES') else False if t in ('NON', 'FALSE', '0', 'NO') else None


def cle(nom):
    nom = unicodedata.normalize('NFD', str(nom or '')).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]', '', nom.lower())


def feuille(classeur, nom):
    ws = classeur[nom]
    lignes = ws.iter_rows(values_only=True)
    entetes = [str(h).strip() if h is not None else '' for h in next(lignes)]
    return [dict(zip(entetes, r)) for r in lignes if any(not vide(x) for x in r)]


# ------------------------------------------------------------------ programme
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('export')
    p.add_argument('--communes', required=True)
    p.add_argument('--code-campagne', required=True)
    p.add_argument('--nom-campagne')
    p.add_argument('--date-reference', required=True, help='AAAA-MM-JJ')
    p.add_argument('--operateur-email', help='Compte saisi comme opérateur et vérificateur (défaut : premier ADMIN)')
    a = p.parse_args()

    url = os.environ.get('DATABASE_URL', '')
    if urlparse(url).hostname not in ('localhost', '127.0.0.1', '::1'):
        sys.exit('Refusé : DATABASE_URL doit pointer sur une base locale (localhost).')

    print('Lecture des fichiers…')
    wc = openpyxl.load_workbook(a.communes, read_only=True, data_only=True)
    communes_xl = feuille(wc, wc.sheetnames[0])
    wx = openpyxl.load_workbook(a.export, read_only=True, data_only=True)
    pgs = feuille(wx, 'Info_petit_groupes')
    membres = feuille(wx, 'membres')
    pg_gps = feuille(wx, '1-petit_group')
    bosquets = feuille(wx, '2-bosquet')
    arbres = feuille(wx, '3-arbre')
    especes = feuille(wx, 'especes_arbres')

    cx = psycopg2.connect(url)
    cur = cx.cursor()
    bilan = []

    def inserer(table, colonnes, lignes, conflit, gabarit=None):
        if not lignes:
            bilan.append((table, 0, 0))
            return
        sql = f'INSERT INTO public.{table} ({", ".join(colonnes)}) VALUES %s ON CONFLICT ({conflit}) DO NOTHING RETURNING 1'
        ajoutes = execute_values(cur, sql, lignes, template=gabarit, page_size=1000, fetch=True)
        bilan.append((table, len(ajoutes), len(lignes) - len(ajoutes)))

    # 1. Communes (première occurrence de chaque code)
    vus, lignes = set(), []
    for c in communes_xl:
        code = i(c.get('C_Com'))
        if code and code not in vus and s(c.get('NOM_DISTRI')) and s(c.get('NOM_COMMUN')):
            vus.add(code)
            lignes.append((code, s(c.get('NOM_REGION')), s(c.get('NOM_DISTRI')), s(c.get('NOM_COMMUN'))))
    inserer('communes', ['c_com', 'region', 'district', 'commune'], lignes, 'c_com')

    cur.execute('SELECT c_com, district, commune FROM public.communes')
    connus = {}
    par_nom = {}
    for code, district, commune in cur.fetchall():
        connus[code] = district
        par_nom.setdefault((cle(district), cle(commune)), []).append(code)

    corrections = {}

    def commune_valide(code, district, commune):
        if code in connus or code is None:
            return code
        if code in corrections:
            return corrections[code]
        trouves = par_nom.get((cle(district), cle(commune)), [])
        if len(trouves) == 1:
            corrections[code] = trouves[0]
            print(f'  ! c_com {code} absent du référentiel : corrigé en {trouves[0]} ({commune}, {district})')
            return trouves[0]
        sys.exit(f'c_com {code} ({commune}, {district}) absent du référentiel et non corrigeable.')

    # 2. Espèces
    lignes = []
    for e in especes:
        cat = s(e.get('categorie_teraka'))
        catn = cle(cat)
        lignes.append((
            u(e.get('uuid_espece')), s(e.get('nom_espece')), s(e.get('synonymes')), s(e.get('famille_botanique')),
            s(e.get('noms_vernac_mg')), s(e.get('noms_vernac_fr')), s(e.get('nom_vernac_en')), s(e.get('nom_especes_full')),
            i(e.get('count_bdd_28012024')), s(e.get('origine')), oui(e.get('endemique')), oui(e.get('potentiel_invasif')),
            oui(e.get('restreinte_DREDD_MNP')), s(e.get('statut_IUCN')), s(e.get('tendances_population')), cat,
            d(e.get('date_categorie')), s(e.get('services_ecosystemiques_prioritaires_et_usages')),
            s(e.get('source_iucn')), s(e.get('source_inaturalist')),
            catn == 'rouge', catn == 'verte', catn == 'blanche', catn == 'grise', catn == 'noire',
        ))
    inserer('especes_arbres', [
        'uuid_espece', 'nom_espece', 'synonymes', 'familles_botanique', 'noms_vernac_mg', 'noms_vernac_fr',
        'noms_vernac_en', 'nom_espece_full', 'count_bd_28122024', 'origine', 'endemique', 'potentiel_invasif',
        'restreinte_dredd_mnp', 'statut_iucn', 'tendances_population', 'categorie_teraka', 'date_categorie',
        'services_ecosystemiques_prioritaires_et_usages', 'source_iucn', 'source_inaturalist',
        'liste_rouge', 'liste_verte', 'liste_blanche', 'liste_grise', 'liste_noire'], lignes, 'uuid_espece')

    # 3. Opérateur, géométries factices, campagne de suivi
    if a.operateur_email:
        cur.execute('SELECT uuid_user FROM public.users WHERE email = %s', (a.operateur_email,))
    else:
        cur.execute("SELECT uuid_user FROM public.users WHERE role = 'ADMIN' ORDER BY date_joined NULLS LAST LIMIT 1")
    r = cur.fetchone()
    if not r:
        sys.exit('Aucun compte opérateur trouvé.')
    operateur = r[0]
    cur.execute('SELECT ST_X(p), ST_Y(p) FROM (SELECT ST_Transform(ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s) p) t',
                (*CENTRE_LON_LAT, SRID))
    x, y = cur.fetchone()
    point = f'POINT({x} {y})'
    carre = f'POLYGON(({x-10} {y-10},{x+10} {y-10},{x+10} {y+10},{x-10} {y+10},{x-10} {y-10}))'
    geom = f'ST_GeomFromText(%s, {SRID})'

    dates_q = [d(x.get('date_baseline')) for x in arbres if d(x.get('date_baseline'))]
    date_ref = dt.datetime.strptime(a.date_reference, '%Y-%m-%d').date()
    cur.execute(
        """INSERT INTO public.campagne_suivi (code_campagne, nom_campagne, annee, date_debut, date_fin, date_reference,
               type_campagne, statut, remarque)
           VALUES (%s, %s, %s, %s, %s, %s, 'MONITORING', 'CLOTUREE', %s)
           ON CONFLICT (code_campagne) DO NOTHING""",
        (a.code_campagne, a.nom_campagne or f'Quantification {a.code_campagne}', date_ref.year,
         min(dates_q).date(), max(dates_q).date(), date_ref,
         f'Données de test chargées depuis {os.path.basename(a.export)}'))
    cur.execute('SELECT uuid_campagne FROM public.campagne_suivi WHERE code_campagne = %s', (a.code_campagne,))
    campagne = cur.fetchone()[0]

    # 4. Petits groupes
    pg_par_code, lignes = {}, []
    for g in pgs:
        cc = commune_valide(i(g.get('c_com')), s(g.get('district')), s(g.get('commune')))
        uid = u(g.get('uuid_pg'))
        pg_par_code[s(g.get('code'))] = (uid, cc, s(g.get('district')))
        inscr = d(g.get('date_inscription')) or d(g.get('date'))
        lignes.append((
            uid, operateur, operateur, inscr, s(g.get('operateur_id')), cc, s(g.get('code')), s(g.get('nom')),
            s(g.get('fokontany')), s(g.get('village')), inscr, i(g.get('annee_inscription')) or (inscr.year if inscr else None),
            s(g.get('lieu_inscription')), d(g.get('date')), s(g.get('status_teraka')) or 'ACTIF',
            s(g.get('representant_pg')), s(g.get('contact_representant_pg')), s(g.get('remarque')),
            s(g.get('commune')), s(g.get('district')), s(g.get('region'))))
    inserer('pg_infos', [
        'uuid_pg', 'uuid_operateur', 'uuid_verificateur', 'date_saisie', 'operateur_id', 'c_com', 'code_pg', 'nom_pg',
        'fokontany', 'village', 'date_inscription', 'annee_inscription', 'lieu_inscription', 'date_contrat_ges',
        'statut_pg', 'representant_pg', 'contact_representant_pg', 'remarque', 'commune', 'district', 'region'],
        lignes, 'uuid_pg')

    # Relevés GPS des PG (le plus récent par PG)
    dernier = {}
    for g in pg_gps:
        uid = u(g.get('uuid_pg'))
        if uid and (uid not in dernier or (d(g.get('date_baseline')) or dt.datetime.min) > (d(dernier[uid].get('date_baseline')) or dt.datetime.min)):
            dernier[uid] = g
    cc_pg = {v[0]: v[1] for v in pg_par_code.values()}
    lignes = [(u(g.get('uuid_pg_gps')), point, uid, cc_pg.get(uid) or commune_valide(i(g.get('c_com')), None, g.get('commune')),
               s(g.get('operateur_id')), d(g.get('date_baseline'))) for uid, g in dernier.items()]
    inserer('pg_gps', ['uuid_pg_gps', 'geom', 'uuid_pg', 'c_com', 'operateur_id', 'date_saisie'], lignes, 'uuid_pg',
            f'(%s, {geom}, %s, %s, %s, %s)')

    # 5. Membres
    lignes = []
    for m in membres:
        uid_pg, cc_g, district = pg_par_code[s(m.get('code_pg'))]
        cc = commune_valide(i(m.get('c_com')), s(m.get('district')) or district, s(m.get('commune')))
        inscr = d(m.get('date_inscription')) or d(m.get('date contrat'))
        annee = (inscr.year if inscr else None) or i(m.get('annee_contrat'))
        lignes.append((
            u(m.get('uuid_membre')), cc, operateur, operateur, inscr or dt.datetime.now(), uid_pg, s(m.get('code_pg')),
            s(m.get('nom_pg')), s(m.get('status_membre')) or 'ACTIF', inscr or dt.datetime.now(), s(m.get('fokontany')),
            s(m.get('village')), s(m.get('nom_membre')) or '?', s(m.get('prenom_membre')), s(m.get('nom_prenom_membre')),
            s(m.get('genre')) or '?', i(m.get('annee_naissance')), s(m.get('cin')), s(m.get('contact')), annee or 2025,
            s(m.get('lieu_inscription')), d(m.get('date contrat')), False, False, False, False, False, False, False,
            s(m.get('remarque')), s(m.get('commune')), s(m.get('district')), s(m.get('region')), True))
    inserer('membre', [
        'uuid_membre', 'c_com', 'uuid_operateur', 'uuid_verificateur', 'date_saisie', 'uuid_pg', 'code_pg', 'nom_pg',
        'statut_membre', 'date_statut', 'fokontany', 'village', 'nom_membre', 'prenom_membre', 'nom_prenom_membre',
        'genre', 'annee_naissance', 'cin', 'tel', 'annee_inscription', 'lieu_inscription', 'date_contractualisation',
        'pepinieriste', 'leader', 'agent_cluster', 'quantificateur', 'deforestation', 'zone_riparienne',
        'arbres_sup_10pct', 'remarque', 'commune', 'district', 'region', 'statut_actif'], lignes, 'uuid_membre')

    # 6. Bosquets
    lignes = []
    for b in bosquets:
        uid_pg, cc_g, district = pg_par_code[s(b.get('code_pg'))]
        cc = commune_valide(i(b.get('c_com')), district, s(b.get('commune')))
        cree = d(b.get('date_creation')) or dt.datetime.now()
        lignes.append((
            u(b.get('uuid_bosquet_gps')), u(b.get('uuid_membre')), operateur, operateur, uid_pg,
            s(b.get('operateur_id')) or '?', cc, s(b.get('num_bosquet')) or '?', s(b.get('code_bosquet')) or '?',
            s(b.get('statut_bosquet')) or 'ACTIF', d(b.get('date_statut')) or cree, f(b.get('area_ha')), cree, carre,
            d(b.get('date_classification_carbone')), s(b.get('statut_eligibilite_carbone')),
            s(b.get('type_approche_carbone')), s(b.get('motif_ineligible'))))
    inserer('bosquet_gps', [
        'uuid_bosquet_gps', 'uuid_membre', 'uuid_operateur', 'uuid_verificateur', 'uuid_pg', 'operateur_id', 'c_com',
        'num_bosquet', 'code_bosquet', 'statut_bosquet', 'date_statut', 'area_ha', 'date_creation', 'geom',
        'date_classification_carbone', 'statut_eligibilite_carbone', 'type_approche_carbone', 'motif_ineligible'],
        lignes, 'uuid_bosquet_gps', f'(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,{geom},%s,%s,%s,%s)')

    # 7. Arbres et quantification (baseline de la campagne)
    lignes_gps, lignes_q = [], []
    for t in arbres:
        uid = u(t.get('uuid_arbre_gps'))
        cc = commune_valide(i(t.get('c_com')), None, s(t.get('commune')))
        op = s(t.get('operateur_id')) or '?'
        lignes_gps.append((uid, u(t.get('uuid_bosquet_gps')), op, cc, point, i(t.get('numero_arbre')) or 0,
                           s(t.get('statut_arbre')) or 'ACTIF', s(t.get('cause_statut')),
                           (d(t.get('date_statut')) or None) and d(t.get('date_statut')).date(),
                           s(t.get('motif_ineligible'))))
        lignes_q.append((uid, op, cc, d(t.get('date_baseline')), u(t.get('uuid_espece')), i(t.get('age')),
                         i(t.get('annee_plantation')), campagne))
    inserer('arbre_gps', ['uuid_arbre_gps', 'uuid_bosquet_gps', 'operateur_id', 'c_com', 'geom', 'numero_arbre',
                          'statut_arbre', 'cause_statut', 'date_statut', 'motif_ineligible'], lignes_gps,
            'uuid_arbre_gps', f'(%s,%s,%s,%s,{geom},%s,%s,%s,%s,%s)')
    inserer('arbre_baseline', ['uuid_arbre_gps', 'operateur_id', 'c_com', 'date_baseline', 'uuid_espece', 'age',
                               'annee_plantation', 'uuid_campagne'], lignes_q, 'uuid_arbre_gps')

    cx.commit()
    print(f'\nCampagne de suivi {a.code_campagne} ({campagne})')
    print(f'{"table":<16}{"ajoutées":>10}{"déjà là":>10}')
    for table, ajoutes, presents in bilan:
        print(f'{table:<16}{ajoutes:>10}{presents:>10}')


if __name__ == '__main__':
    main()
