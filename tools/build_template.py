"""Build the Mental Flow spreadsheet template (v1). Usage: python build_template.py OUT.xlsx [--sample]"""
import sys, datetime as dt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.comments import Comment
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import FormulaRule
from openpyxl.chart import ScatterChart, Reference, Series
from openpyxl.utils import get_column_letter

OUT = sys.argv[1]
SAMPLE = "--sample" in sys.argv
MAXROW = 3000
FONT = "Arial"

def f(size=10, bold=False, italic=False, color="000000"):
    return Font(name=FONT, size=size, bold=bold, italic=italic, color=color)

def serial(d):
    return (d - dt.date(1899, 12, 30)).days

GROUPS = {
    "Essentiel": "FFF2CC",
    "Gros changement": "FCE4D6",
    "Émotions": "E4DFEC",
    "Critères du jour": "E2EFDA",
    "Méta": "EDEDED",
}

# key, group, rows concerned, values, mandatory, description, app field, reference, width, validation
COLS = [
    ("date", "Essentiel", "toutes", "date (AAAA-MM-JJ)", "oui", "Jour de la note. Dans l'appli : la date de l'appareil, modifiable. Une note entre minuit et 4 h compte pour la veille dans les chiffres du jour.", "entries.local_date", "", 12, "date"),
    ("heure", "Essentiel", "toutes", "heure (HH:MM)", "oui", "Heure de la note. Dans l'appli : l'heure de l'appareil, modifiable si tu notes après coup.", "entries.occurred_at", "", 8, "time"),
    ("bonheur", "Essentiel", "toutes", "entier de 0 à 10", "oui", "Ton état à ce moment-là. 0 = le pire état imaginable, 10 = le meilleur.", "entries.mood", "Consigne de ta psychologue ; mesure sur le moment (Shiffman et coll. 2008)", 9, "score10"),
    ("energie", "Essentiel", "toutes", "entier de 0 à 10", "oui", "0 = aucune énergie, 10 = énergie au maximum.", "entries.energy", "Modèle à trois dimensions de l'humeur (Schimmack et Grob 2000)", 9, "score10"),
    ("tension", "Essentiel", "toutes", "entier de 0 à 10", "non", "0 = aucune tension, 10 = tension extrême. Remplace l'ancien critère « anxiété ou stress ».", "entries.tension", "Schimmack et Grob 2000", 9, "score10"),
    ("note", "Essentiel", "toutes", "texte court", "non", "La raison, en une phrase.", "entries.note", "", 32, None),
    ("gros_changement", "Gros changement", "toutes", "oui, non", "non", "oui si cette note marque un changement fort ; remplis alors, si tu veux, la fiche TCC des colonnes suivantes.", "entries.is_major_change", "Critères des « sudden gains » (Tang et DeRubeis 1999)", 11, "ouinon"),
    ("declencheur", "Gros changement", "gros changement", "travail, relation, famille, santé, autre, ou ton mot", "non", "Ce qui a déclenché le changement.", "entries.trigger_category", "Fiche pensées-émotions de la TCC", 13, "declencheur"),
    ("situation", "Gros changement", "gros changement", "texte", "non", "Où, quand, avec qui, ce qui s'est passé.", "entries.situation", "Fiche pensées-émotions de la TCC", 26, None),
    ("pensee", "Gros changement", "gros changement", "texte", "non", "Ce qui t'est passé par la tête.", "entries.thought", "Fiche pensées-émotions de la TCC", 26, None),
    ("reaction", "Gros changement", "gros changement", "texte", "non", "Ce que tu as fait.", "entries.reaction", "Fiche pensées-émotions de la TCC", 26, None),
    ("ce_qui_a_aide", "Gros changement", "gros changement", "texte", "non", "Ce qui a aidé, ou une autre façon de voir la situation.", "entries.what_helped", "Fiche pensées-émotions de la TCC", 26, None),
    ("emotion_1", "Émotions", "toutes", "mot de l'onglet Listes, ou ton mot", "non", "Émotion principale. Pour garder un nouveau mot, ajoute-le dans l'onglet Listes avec son quadrant.", "entry_emotions.word", "Mood Meter (Yale) ; granularité émotionnelle (Kashdan et coll. 2015)", 14, "emotion"),
    ("intensite_1", "Émotions", "toutes", "entier de 0 à 10", "non", "Intensité de l'émotion 1.", "entry_emotions.intensity", "", 9, "score10"),
    ("emotion_2", "Émotions", "toutes", "mot de l'onglet Listes, ou ton mot", "non", "Deuxième émotion.", "entry_emotions.word", "", 14, "emotion"),
    ("intensite_2", "Émotions", "toutes", "entier de 0 à 10", "non", "Intensité de l'émotion 2.", "entry_emotions.intensity", "", 9, "score10"),
    ("emotion_3", "Émotions", "toutes", "mot de l'onglet Listes, ou ton mot", "non", "Troisième émotion.", "entry_emotions.word", "", 14, "emotion"),
    ("intensite_3", "Émotions", "toutes", "entier de 0 à 10", "non", "Intensité de l'émotion 3.", "entry_emotions.intensity", "", 9, "score10"),
    ("sommeil_coucher", "Critères du jour", "une note du jour, au choix", "heure (HH:MM)", "non", "Heure du coucher la veille au soir.", "critère sleep_bedtime (valeur du jour)", "Critères conseillés dans le premier rapport", 10, "time"),
    ("sommeil_lever", "Critères du jour", "une note du jour, au choix", "heure (HH:MM)", "non", "Heure du lever ce matin.", "critère sleep_waketime (valeur du jour)", "", 10, "time"),
    ("sommeil_qualite", "Critères du jour", "une note du jour, au choix", "entier de 0 à 10", "non", "0 = très mauvaise nuit, 10 = excellente nuit.", "critère sleep_quality (valeur du jour)", "", 10, "score10"),
    ("actif", "Critères du jour", "une note du jour, au choix", "entier de 0 à 10", "non", "0 = journée inactive, 10 = journée très active (jusqu'ici).", "critère activity (valeur du jour)", "", 9, "score10"),
    ("sport_minutes", "Critères du jour", "une note du jour, au choix", "entier de 0 à 600", "non", "Minutes de sport dans la journée ; 0 si pas de sport, vide si tu ne sais pas.", "critère sport_minutes (valeur du jour)", "", 10, "minutes"),
    ("musique", "Critères du jour", "une note du jour, au choix", "oui, non", "non", "Musique écoutée ou jouée dans la journée.", "critère music (valeur du jour)", "", 9, "ouinon"),
    ("social", "Critères du jour", "une note du jour, au choix", "entier de 0 à 10", "non", "0 = aucune interaction, 10 = des interactions nombreuses et satisfaisantes.", "critère social (valeur du jour)", "", 9, "score10"),
    ("vie_sentimentale", "Critères du jour", "une note du jour, au choix", "entier de 0 à 10", "non", "0 = très difficile, 10 = très épanouie.", "critère love_life (valeur du jour)", "", 11, "score10"),
    ("charge_travail", "Critères du jour", "une note du jour, au choix", "entier de 0 à 10", "non", "Charge de travail ou d'études : 0 = aucune, 10 = écrasante.", "critère workload (valeur du jour)", "", 10, "score10"),
    ("alcool_verres", "Critères du jour", "une note du jour, au choix", "entier de 0 à 50", "non", "Verres d'alcool dans la journée.", "critère alcohol_drinks (valeur du jour)", "", 9, "count"),
    ("cafeine_tasses", "Critères du jour", "une note du jour, au choix", "entier de 0 à 50", "non", "Cafés, thés ou boissons énergisantes.", "critère caffeine_cups (valeur du jour)", "", 9, "count"),
    ("ecran_heures", "Critères du jour", "une note du jour, au choix", "nombre de 0 à 24", "non", "Temps d'écran de loisir, en heures (lu dans les réglages du téléphone).", "critère screen_hours (valeur du jour)", "", 9, "hours"),
    ("dehors", "Critères du jour", "une note du jour, au choix", "oui, non", "non", "Du temps passé dehors à la lumière du jour.", "critère outdoors (valeur du jour)", "", 9, "ouinon"),
    ("seance_psy", "Critères du jour", "une note du jour, au choix", "oui, non", "non", "Séance avec ta psychologue ce jour-là.", "critère therapy_session (valeur du jour)", "", 9, "ouinon"),
    ("saisi_apres_coup", "Méta", "toutes", "oui, non", "non", "oui si tu écris la note plus tard que le moment décrit (par exemple le lendemain).", "entries.recorded_late", "Écart entre jugement global et vécu (Kahneman et coll. 2006)", 11, "ouinon"),
]

EMOTIONS = [
    ("joie", "plaisant, énergie haute"), ("enthousiasme", "plaisant, énergie haute"), ("fierté", "plaisant, énergie haute"),
    ("motivation", "plaisant, énergie haute"), ("amusement", "plaisant, énergie haute"),
    ("calme", "plaisant, énergie basse"), ("sérénité", "plaisant, énergie basse"), ("contentement", "plaisant, énergie basse"),
    ("soulagement", "plaisant, énergie basse"), ("gratitude", "plaisant, énergie basse"),
    ("anxiété", "déplaisant, énergie haute"), ("colère", "déplaisant, énergie haute"), ("irritation", "déplaisant, énergie haute"),
    ("frustration", "déplaisant, énergie haute"), ("peur", "déplaisant, énergie haute"),
    ("tristesse", "déplaisant, énergie basse"), ("épuisement", "déplaisant, énergie basse"), ("découragement", "déplaisant, énergie basse"),
    ("solitude", "déplaisant, énergie basse"), ("vide", "déplaisant, énergie basse"), ("ennui", "déplaisant, énergie basse"),
]
TRIGGERS = ["travail", "relation", "famille", "santé", "autre"]

PREVENTION = ("Ce tableur ne remplace pas un suivi par un professionnel. Urgence : 15 ou 112 (114 par SMS pour les personnes sourdes "
              "ou malentendantes). Idées suicidaires, pour toi ou un proche : 3114, 24 h/24, gratuit. Besoin de parler : "
              "SOS Amitié 09 72 39 40 50 (24 h/24). Numéros vérifiés sur santé.fr le 2 décembre 2026.")

wb = Workbook()
from openpyxl.utils.indexed_list import IndexedList
wb._fonts = IndexedList([Font(name=FONT, size=10)])  # font 0 = default for every unstyled cell
thin = Side(style="thin", color="BFBFBF")
border = Border(left=thin, right=thin, top=thin, bottom=thin)
prev_fill = PatternFill("solid", fgColor="FDE9E7")

# ---------- Mode d'emploi ----------
ws0 = wb.active
ws0.title = "Mode d'emploi"
ws0.column_dimensions["A"].width = 120
lines = [
    ("Mental Flow · modèle de saisie, version tableur 2 (2 décembre 2026)", f(14, True)),
    (PREVENTION, f(10, True, color="9C0006")),
    ("", None),
    ("Comment remplir", f(12, True)),
    ("1. Une ligne par note, dans l'onglet Saisies, à partir de la ligne 2. Tu notes quand tu le décides : plusieurs fois dans la journée (une saute d'humeur), une seule fois, ou pas du tout.", f()),
    ("2. Une note décrit ton état au moment où tu l'écris. Date et heure : celles du moment (Ctrl+; insère la date du jour). Si tu notes après coup, mets saisi_apres_coup à oui.", f()),
    ("3. Un jour sans note reste vide : c'est une donnée manquante, pas un jour stable, et ce n'est pas un échec. Si tu veux qu'un jour calme se voie, une note « pareil » suffit.", f()),
    ("4. Changement fort : mets gros_changement à oui et remplis, si tu veux, déclencheur, situation, pensée, réaction et ce qui a aidé.", f()),
    ("5. Obligatoire : date, heure, bonheur et énergie. Une case rose signale un oubli. Tout le reste est facultatif.", f()),
    ("6. Échelles de 0 à 10 : bonheur 0 = pire état imaginable, 10 = meilleur ; énergie 0 = aucune énergie, 10 = énergie au maximum ; tension 0 = aucune tension, 10 = tension extrême.", f()),
    ("7. Critères du jour (sommeil, sport, alcool…) : remplis-les sur une seule note du jour, celle que tu veux. Si tu les remplis deux fois, la dernière valeur compte.", f()),
    ("8. Une note entre minuit et 4 h compte pour la veille dans les chiffres du jour : mets la date du jour concerné.", f()),
    ("9. Critères que tu ne suis pas : masque leurs colonnes, ne les supprime pas. Tes propres critères : ajoute des colonnes à droite (nom court, sans espace ni accent).", f()),
    ("10. Mots d'émotion : choisis dans la liste ou écris le tien. Pour le retrouver dans la liste, ajoute-le dans l'onglet Listes avec son quadrant.", f()),
    ("11. Ne renomme pas les colonnes : l'import de la phase 1 s'appuie sur leurs noms. Le détail de chaque colonne est dans l'onglet Dictionnaire.", f()),
    ("12. Tes notes déjà prises : recopie-les dans Saisies, une ligne par note, en laissant vide ce que tu n'avais pas noté.", f()),
    ("13. WHO-5 : toutes les 2 semaines, dans l'onglet WHO-5. L'onglet Courbe affiche tes notes de bonheur au fil des jours. L'onglet Exemple montre trois jours remplis comme il faut.", f()),
    ("", None),
    ("Couleurs des en-têtes", f(12, True)),
]
r = 1
for text, font in lines:
    c = ws0.cell(row=r, column=1, value=text if text else None)
    if font:
        c.font = font
    c.alignment = Alignment(wrap_text=True, vertical="top")
    if r == 2:
        c.fill = prev_fill
    r += 1
for g, color in GROUPS.items():
    c = ws0.cell(row=r, column=1, value=g)
    c.fill = PatternFill("solid", fgColor=color)
    c.font = f()
    r += 1

# ---------- Saisies ----------
def write_headers(ws_, comments=True):
    for j, (key, group, rows_c, values, mand, desc, field, ref, width, kind) in enumerate(COLS, start=1):
        c = ws_.cell(row=1, column=j, value=key)
        c.font = f(10, True)
        c.fill = PatternFill("solid", fgColor=GROUPS[group])
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = border
        if comments:
            c.comment = Comment(f"{desc}\nValeurs : {values}. Obligatoire : {mand}.", "Mental Flow")
        ws_.column_dimensions[get_column_letter(j)].width = width
    ws_.row_dimensions[1].height = 30

ws = wb.create_sheet("Saisies")
write_headers(ws)
ws.freeze_panes = "D2"

col_index = {c[0]: i + 1 for i, c in enumerate(COLS)}
def rng(key):
    L = get_column_letter(col_index[key])
    return f"{L}2:{L}{MAXROW}"

def add_dv(ws_, dv, ranges):
    ws_.add_data_validation(dv)
    for x in ranges:
        dv.add(x)

kinds = {}
for key, *_rest in COLS:
    kinds.setdefault(_rest[-1], []).append(key)

d0, d1 = serial(dt.date(2020, 1, 1)), serial(dt.date(2100, 12, 31))
dv = DataValidation(type="date", operator="between", formula1=str(d0), formula2=str(d1), allow_blank=True, showErrorMessage=True,
                    errorTitle="Date", error="Entre une date, par exemple 2026-12-02.")
add_dv(ws, dv, [rng(k) for k in kinds["date"]])
dv = DataValidation(type="time", operator="between", formula1="0", formula2="0.999988425925926", allow_blank=True, showErrorMessage=True,
                    errorTitle="Heure", error="Entre une heure, par exemple 21:30.")
add_dv(ws, dv, [rng(k) for k in kinds["time"]])
dv = DataValidation(type="whole", operator="between", formula1="0", formula2="10", allow_blank=True, showErrorMessage=True,
                    errorTitle="Note de 0 à 10", error="Entre un nombre entier de 0 à 10.")
add_dv(ws, dv, [rng(k) for k in kinds["score10"]])
dv = DataValidation(type="list", formula1='"oui,non"', allow_blank=True, showErrorMessage=True, errorTitle="Oui ou non", error="Choisis oui ou non.")
add_dv(ws, dv, [rng(k) for k in kinds["ouinon"]])
dv = DataValidation(type="list", formula1="Listes!$D$2:$D$50", allow_blank=True, showErrorMessage=True, errorStyle="warning",
                    errorTitle="Nouveau déclencheur ?", error="Ce mot n'est pas dans la liste. Tu peux le garder, et l'ajouter dans l'onglet Listes.")
add_dv(ws, dv, [rng("declencheur")])
dv = DataValidation(type="list", formula1="Listes!$A$2:$A$200", allow_blank=True, showErrorMessage=True, errorStyle="warning",
                    errorTitle="Nouveau mot ?", error="Ce mot n'est pas dans la liste. Tu peux le garder, et l'ajouter dans l'onglet Listes avec son quadrant.")
add_dv(ws, dv, [rng(k) for k in kinds["emotion"]])
dv = DataValidation(type="whole", operator="between", formula1="0", formula2="600", allow_blank=True, showErrorMessage=True,
                    errorTitle="Minutes", error="Entre un nombre de minutes entre 0 et 600.")
add_dv(ws, dv, [rng(k) for k in kinds["minutes"]])
dv = DataValidation(type="whole", operator="between", formula1="0", formula2="50", allow_blank=True, showErrorMessage=True,
                    errorTitle="Nombre", error="Entre un nombre entier entre 0 et 50.")
add_dv(ws, dv, [rng(k) for k in kinds["count"]])
dv = DataValidation(type="decimal", operator="between", formula1="0", formula2="24", allow_blank=True, showErrorMessage=True,
                    errorTitle="Heures", error="Entre un nombre d'heures entre 0 et 24.")
add_dv(ws, dv, [rng(k) for k in kinds["hours"]])

# number formats and font for the input area
date_cols = [col_index[k] for k in kinds["date"]]
time_cols = [col_index[k] for k in kinds["time"]]
for row in range(2, 1501):
    for cidx in date_cols:
        ws.cell(row=row, column=cidx).number_format = "yyyy-mm-dd"
    for cidx in time_cols:
        ws.cell(row=row, column=cidx).number_format = "hh:mm"

# missing mandatory scores -> pink
pink = PatternFill("solid", fgColor="F8CBAD", bgColor="F8CBAD")
b, e = get_column_letter(col_index["bonheur"]), get_column_letter(col_index["energie"])
hcol = get_column_letter(col_index["heure"])
last = get_column_letter(len(COLS))
# a row with any content but a missing score, date or time -> pink
ws.conditional_formatting.add(f"{b}2:{e}{MAXROW}",
    FormulaRule(formula=[f'AND(COUNTA($A2:${last}2)>0,{b}2="")'], fill=pink))
ws.conditional_formatting.add(f"A2:{hcol}{MAXROW}",
    FormulaRule(formula=[f'AND(COUNTA($A2:${last}2)>0,A2="")'], fill=pink))

if SAMPLE:
    import random
    random.seed(1)
    def put(row, **kw):
        for k, v in kw.items():
            ws.cell(row=row, column=col_index[k], value=v)
    day = dt.date(2026, 10, 1)
    r_ = 2
    mood = 5
    for i in range(45):
        dday = day + dt.timedelta(days=i)
        if i % 9 == 4:
            continue  # day without any note
        mood = max(1, min(9, mood + random.choice([-1, 0, 0, 1])))
        if i % 5 == 0:
            for hh, delta in ((9, -2), (16, +3)):
                put(r_, date=dday, heure=dt.time(hh, 0), bonheur=max(0, min(10, mood + delta)), energie=5); r_ += 1
        put(r_, date=dday, heure=dt.time(21, 0), bonheur=mood, energie=max(0, min(10, mood + random.choice([-1, 0, 1]))),
            tension=random.randint(2, 7), sport_minutes=random.choice([0, 0, 30, 45])); r_ += 1
    put(r_, date=dt.date(2026, 11, 20), heure=dt.time(20, 0), note="oubli des notes : la case doit être rose"); r_ += 1
    put(r_, bonheur=6, energie=6, note="oubli de la date : la case doit être rose")

# ---------- Exemple ----------
wx = wb.create_sheet("Exemple")
write_headers(wx, comments=False)
EX = [
    dict(date=dt.date(2026, 12, 1), heure=dt.time(8, 0), bonheur=3, energie=4, tension=6,
         note="Réveil difficile", gros_changement="non", emotion_1="découragement", intensite_1=6),
    dict(date=dt.date(2026, 12, 1), heure=dt.time(12, 30), bonheur=3, energie=4, tension=5,
         note="Toujours pareil ce midi", gros_changement="non"),
    dict(date=dt.date(2026, 12, 1), heure=dt.time(17, 0), bonheur=8, energie=7, tension=2,
         note="Bonne nouvelle au travail", gros_changement="oui", declencheur="travail",
         situation="Réunion de fin de journée : mon projet est validé.", pensee="Finalement, j'y arrive.",
         reaction="J'ai appelé un proche pour partager la nouvelle.",
         ce_qui_a_aide="Me rappeler qu'un matin difficile ne dit pas tout de la journée.",
         emotion_1="soulagement", intensite_1=8, emotion_2="fierté", intensite_2=6),
    dict(date=dt.date(2026, 12, 1), heure=dt.time(22, 0), bonheur=7, energie=6, tension=3,
         note="Soirée tranquille", emotion_1="contentement", intensite_1=6, sommeil_coucher=dt.time(23, 45), sommeil_lever=dt.time(7, 30),
         sommeil_qualite=4, actif=5, sport_minutes=0, musique="oui", social=6, vie_sentimentale=5, charge_travail=7,
         alcool_verres=0, cafeine_tasses=3, ecran_heures=2.5, dehors="non", seance_psy="non"),
    dict(date=dt.date(2026, 12, 3), heure=dt.time(21, 0), bonheur=6, energie=5, tension=3,
         note="Journée sans histoire, pareil toute la journée", sommeil_qualite=7, sport_minutes=30),
]
for i, rowd in enumerate(EX, start=2):
    for key, v in rowd.items():
        c = wx.cell(row=i, column=col_index[key], value=v)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.border = border
        if isinstance(v, dt.date):
            c.number_format = "yyyy-mm-dd"
        elif isinstance(v, dt.time):
            c.number_format = "hh:mm"
notes = [
    ("Comment lire cet exemple", f(11, True)),
    ("Le 1er décembre bascule : quatre notes suivent la saute d'humeur, de 3 le matin à 8 en fin d'après-midi. La note de 12 h 30 garde une continuité : sans elle, on ne saurait pas que la matinée difficile a duré.", f()),
    ("Le 2 décembre n'a aucune note : il reste vide, sans ligne. Le 3 décembre, une seule note suffit pour une journée stable.", f()),
    ("Les critères du jour (sommeil, sport…) sont remplis sur une seule note par jour, ici la dernière.", f()),
    ("Dans l'appli, chaque jour noté aura : la moyenne des notes (5,25 le 1er décembre), le plus bas (3), le plus haut (8), l'amplitude (5) et le nombre de notes (4). Ces chiffres décrivent les moments que tu as choisi de noter, pas toute la journée.", f()),
]
rr0 = len(EX) + 3
for k, (text, font) in enumerate(notes):
    rowi = rr0 + k
    c = wx.cell(row=rowi, column=1, value=text)
    c.font = font
    c.alignment = Alignment(wrap_text=True, vertical="top")
    wx.merge_cells(start_row=rowi, start_column=1, end_row=rowi, end_column=10)
    wx.row_dimensions[rowi].height = 14 * max(1, -(-len(text) // 110)) + 2

# ---------- WHO-5 ----------
w5 = wb.create_sheet("WHO-5")
heads = ["date", "who1", "who2", "who3", "who4", "who5", "score_brut", "score_sur_100", "repere"]
for j, h in enumerate(heads, start=1):
    c = w5.cell(row=1, column=j, value=h)
    c.font = f(10, True); c.border = border
    c.fill = PatternFill("solid", fgColor="FFF2CC" if j <= 6 else "EDEDED")
    c.alignment = Alignment(horizontal="center")
widths = [12, 7, 7, 7, 7, 7, 11, 13, 52]
for j, wdt in enumerate(widths, start=1):
    w5.column_dimensions[get_column_letter(j)].width = wdt
w5.freeze_panes = "B2"
for row in range(2, 201):
    w5.cell(row=row, column=1).number_format = "yyyy-mm-dd"
    w5.cell(row=row, column=7, value=f'=IF(COUNT(B{row}:F{row})=5,SUM(B{row}:F{row}),"")')
    w5.cell(row=row, column=8, value=f'=IF(G{row}="","",G{row}*4)')
    w5.cell(row=row, column=9, value=f'=IF(H{row}="","",IF(H{row}<50,"Bien-être bas : à évoquer avec ta psychologue ou un médecin",""))')
    for cc in (7, 8, 9):
        w5.cell(row=row, column=cc).font = f()
    w5.cell(row=row, column=7).number_format = "0"
    w5.cell(row=row, column=8).number_format = "0"
dv = DataValidation(type="whole", operator="between", formula1="0", formula2="5", allow_blank=True, showErrorMessage=True,
                    errorTitle="Réponse de 0 à 5", error="5 = tout le temps ... 0 = jamais.")
add_dv(w5, dv, ["B2:F200"])
dv = DataValidation(type="date", operator="between", formula1=str(d0), formula2=str(d1), allow_blank=True, showErrorMessage=True,
                    errorTitle="Date", error="Entre une date, par exemple 2026-12-02.")
add_dv(w5, dv, ["A2:A200"])
w5.column_dimensions["K"].width = 95
info = [
    ("WHO-5, indice de bien-être de l'OMS · toutes les 2 semaines", f(12, True)),
    ("Consigne : pour chacune des cinq affirmations, indique ce qui se rapproche le plus de ce que tu as ressenti au cours des deux dernières semaines.", f()),
    ("who1 : Je me suis senti(e) bien et de bonne humeur.", f()),
    ("who2 : Je me suis senti(e) calme et tranquille.", f()),
    ("who3 : Je me suis senti(e) plein(e) d'énergie et vigoureux(se).", f()),
    ("who4 : Je me suis réveillé(e) en me sentant frais(che) et dispos(e).", f()),
    ("who5 : Ma vie quotidienne a été remplie de choses intéressantes.", f()),
    ("Réponses : 5 = tout le temps, 4 = la plupart du temps, 3 = plus de la moitié du temps, 2 = moins de la moitié du temps, 1 = de temps en temps, 0 = jamais.", f()),
    ("Score : somme des 5 réponses (0 à 25), multipliée par 4 (0 à 100). Un changement de 10 points est considéré comme cliniquement pertinent.", f()),
    ("Repère de l'OMS : sous 50, un bien-être bas qui mérite d'en parler à un professionnel. Ce n'est pas un diagnostic.", f()),
    (PREVENTION, f(10, True, color="9C0006")),
    ("Source : Organisation mondiale de la santé, The World Health Organization-Five Well-Being Index (WHO-5), Genève, 2024, licence CC BY-NC-SA 3.0 IGO (usage non commercial). "
     "Formulation française des réponses : INRS, fiche FRPS 43 (2019). Items 2 à 4 relus sur une source secondaire (INSPQ) : à vérifier sur la version officielle avant l'appli.", f(9, italic=True)),
]
for i, (text, font) in enumerate(info, start=1):
    c = w5.cell(row=i, column=11, value=text)
    c.font = font
    c.alignment = Alignment(wrap_text=True, vertical="top")
    if text == PREVENTION:
        c.fill = prev_fill
if SAMPLE:
    w5.cell(row=2, column=1, value=dt.date(2026, 11, 1))
    for j, v in enumerate([3, 3, 3, 3, 3], start=2):
        w5.cell(row=2, column=j, value=v)
    w5.cell(row=3, column=1, value=dt.date(2026, 11, 15))
    for j, v in enumerate([2, 1, 2, 2, 2], start=2):
        w5.cell(row=3, column=j, value=v)
    w5.cell(row=4, column=1, value=dt.date(2026, 11, 29))
    for j, v in enumerate([4, 3, 2], start=2):
        w5.cell(row=4, column=j, value=v)

# ---------- Courbe ----------
wc = wb.create_sheet("Courbe")
wc.column_dimensions["A"].width = 120
wc["A1"] = "Courbe du bonheur : chaque point est une note."
wc["A1"].font = f(12, True)
wc["A2"] = ("Un jour avec une note donne un point ; un jour avec plusieurs notes donne une colonne de points, de son plus bas à son plus haut ; un jour sans note reste vide. "
            "Le graphique se met à jour tout seul quand tu ajoutes des lignes dans Saisies.")
wc["A2"].font = f()
wc["A2"].alignment = Alignment(wrap_text=True)
chart = ScatterChart()
chart.title = "Bonheur au fil des jours"
chart.style = 2
xref = Reference(ws, min_col=col_index["date"], min_row=2, max_row=MAXROW)
yref = Reference(ws, min_col=col_index["bonheur"], min_row=2, max_row=MAXROW)
s = Series(yref, xref, title="Bonheur")
s.marker.symbol = "circle"
s.marker.size = 6
s.marker.graphicalProperties.solidFill = "2F5597"
s.marker.graphicalProperties.line.solidFill = "2F5597"
s.graphicalProperties.line.noFill = True
chart.series.append(s)
chart.x_axis.title = "Date"
chart.y_axis.title = "Bonheur (0 à 10)"
chart.x_axis.number_format = "dd/mm"
chart.y_axis.scaling.min = 0
chart.y_axis.scaling.max = 10
chart.y_axis.majorUnit = 2
chart.x_axis.delete = False
chart.x_axis.axPos = "b"
chart.x_axis.majorGridlines = None
chart.y_axis.delete = False
chart.legend = None
chart.display_blanks = "gap"
try:
    chart.roundedCorners = False
except Exception:
    pass
chart.title.overlay = False
chart.x_axis.title.overlay = False
chart.y_axis.title.overlay = False
chart.width = 26
chart.height = 12
wc.add_chart(chart, "A4")

# ---------- Listes ----------
wl = wb.create_sheet("Listes")
for col, h in ((1, "emotion"), (2, "quadrant"), (4, "declencheur"), (6, "oui_non")):
    c = wl.cell(row=1, column=col, value=h)
    c.font = f(10, True); c.fill = PatternFill("solid", fgColor="EDEDED"); c.border = border
for i, (w_, q) in enumerate(EMOTIONS, start=2):
    wl.cell(row=i, column=1, value=w_).font = f()
    wl.cell(row=i, column=2, value=q).font = f()
for i, t in enumerate(TRIGGERS, start=2):
    wl.cell(row=i, column=4, value=t).font = f()
for i, t in enumerate(["oui", "non"], start=2):
    wl.cell(row=i, column=6, value=t).font = f()
for col, wdt in ((1, 16), (2, 26), (4, 14), (6, 9)):
    wl.column_dimensions[get_column_letter(col)].width = wdt
wl["L1"] = "quadrants"; wl["L1"].font = f(10, True); wl["L1"].fill = PatternFill("solid", fgColor="EDEDED")
for i, q in enumerate(["plaisant, énergie haute", "plaisant, énergie basse", "déplaisant, énergie haute", "déplaisant, énergie basse"], start=2):
    wl.cell(row=i, column=12, value=q).font = f()
wl.column_dimensions["L"].width = 26
dvq = DataValidation(type="list", formula1="$L$2:$L$5", allow_blank=True, showErrorMessage=True, errorTitle="Quadrant",
                     error="Choisis un des quatre quadrants (colonne L).")
add_dv(wl, dvq, ["B2:B200"])
wl["N1"] = ("Ajoute tes propres mots à la suite de la colonne emotion, avec leur quadrant : ils apparaîtront dans les listes de l'onglet Saisies. "
            "Les mots s'inspirent du Mood Meter de Yale (quatre quadrants plaisir × énergie).")
wl["N1"].font = f(9, italic=True)
wl["N1"].alignment = Alignment(wrap_text=True, vertical="top")
wl.column_dimensions["N"].width = 60

# ---------- Dictionnaire ----------
wd = wb.create_sheet("Dictionnaire")
dh = ["colonne", "groupe", "lignes concernées", "valeurs", "obligatoire", "description", "champ dans l'appli (import phase 1)", "référence"]
for j, h in enumerate(dh, start=1):
    c = wd.cell(row=1, column=j, value=h)
    c.font = f(10, True); c.fill = PatternFill("solid", fgColor="EDEDED"); c.border = border
    c.alignment = Alignment(wrap_text=True, vertical="center")
rr = 2
for key, group, rows_c, values, mand, desc, field, ref, width, kind in COLS:
    vals = [key, group, rows_c, values, mand, desc, field, ref]
    for j, v in enumerate(vals, start=1):
        c = wd.cell(row=rr, column=j, value=v)
        c.font = f(9)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.border = border
    wd.cell(row=rr, column=2).fill = PatternFill("solid", fgColor=GROUPS[group])
    rr += 1
who_rows = [
    ("who1 à who5", "WHO-5", "onglet WHO-5", "entier de 0 à 5", "oui, les 5", "Réponses aux cinq affirmations, sur les deux dernières semaines.", "questionnaire_responses (instrument WHO-5)", "OMS 2024 ; Topp et coll. 2015"),
    ("score_brut", "WHO-5", "onglet WHO-5", "calculé, 0 à 25", "calculé", "Somme des cinq réponses, si les cinq sont remplies.", "recalculé à l'import", "OMS 2024"),
    ("score_sur_100", "WHO-5", "onglet WHO-5", "calculé, 0 à 100", "calculé", "Score brut multiplié par 4.", "recalculé à l'import", "OMS 2024"),
    ("repere", "WHO-5", "onglet WHO-5", "texte calculé", "calculé", "Message si le score est sous 50, seuil de l'OMS pour un bien-être bas. Jamais un diagnostic.", "non importé", "OMS 2024 ; Topp et coll. 2015"),
    ("tes colonnes", "Critères personnels", "une note du jour, au choix", "nombre ou texte", "non", "Toute colonne ajoutée à droite de saisi_apres_coup devient un critère personnel.", "criteria + entry_values", ""),
]
for vals in who_rows:
    for j, v in enumerate(vals, start=1):
        c = wd.cell(row=rr, column=j, value=v)
        c.font = f(9)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.border = border
    rr += 1
for j, wdt in enumerate([16, 15, 14, 24, 13, 48, 30, 34], start=1):
    wd.column_dimensions[get_column_letter(j)].width = wdt
wd.freeze_panes = "B2"

# default font
for st in wb._named_styles:
    if st.name == "Normal":
        st.font = Font(name=FONT, size=10)

wb.active = 0
wb.save(OUT)
print("saved", OUT)
