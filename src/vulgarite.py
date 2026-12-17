"""Filtre des avis grossiers ou insultants, pour tout ce qui est montre a l'ecran (Orange, demos).

Le modele, lui, est entraine sur toutes les donnees : les avis reels contiennent des gros mots,
et il doit savoir les classer. Ce filtre ne sert qu'a l'affichage.

Le filtre travaille mot par mot (pas sur des morceaux de mots), pour ne pas ecarter des mots
corrects qui contiennent les memes lettres. Il retire aussi les articles colles au mot
(l-, el-, al-, ال, و...). Il prefere ecarter un avis correct de trop qu'en laisser passer un grossier.
"""
import re

# Mots entiers (apres minuscules, sans lettres repetees, sans article).
_MOTS = {
    # darija en arabizi
    "khra", "khara", "5ra", "5ara", "zeb", "zebi", "zbi", "zab", "zbb", "zboub", "zamel", "zaml", "zml",
    "zwamel", "zwaml", "9ahba", "qahba", "kahba", "9a7ba", "q7ab", "9hab", "9a7ab", "qhab", "9wad", "qwad",
    "9awad", "tabon", "tbon", "tboun", "tabboun", "tbnmok", "tbnmk", "tabonmok", "nmok", "nikmok", "nik",
    "nikk", "niki", "nikom", "n7wi", "nhwi", "n7wik", "nhwik", "n7wih", "chmata", "chmatta", "mskhot",
    "mskhout", "msakhet", "7mar", "hmar", "7mir", "hmir", "7mara", "hmara", "kelb", "klb", "klab", "kleb",
    "bghel", "bghal", "7ayawan", "hayawan", "mkelekh", "mkalekh", "mkalkh", "tfo", "tfou", "tfouh", "t9ewed",
    "tqewed", "bzoula", "7wa", "n7wa",
    "97ab", "97ba", "q7ba", "zabi", "zbel", "zbal", "azaml", "azamel", "kalb", "kilab", "l7as", "l7ass",
    "in3al", "yn3al", "yan3al", "n3al", "n3el", "na3lato", "na3lat", "na3latou", "t9awd", "t9wd", "t9awdo",
    "tqawd", "mamak", "ummak", "mmk", "mmok",
    "in3l", "yl3n", "maskhota", "maskhot", "imaskhak", "ymaskhak", "9hba", "qhba", "lmok", "l9lawi", "9lawi",
    "qlawi", "da3ara", "da3ira", "toz", "tozz", "khanz", "khanez", "wsekh", "mwesekh",
    # darija en ecriture arabe
    "خرا", "خراء", "زب", "زبي", "زبك", "زامل", "زوامل", "قحبة", "قحبه", "قحاب", "كحبة", "قواد", "طبون",
    "طبونمك", "نيك", "نيكو", "نيكمك", "نحوي", "نحويك", "شماتة", "شرموطة", "شرموط", "شراميط", "مسخوط",
    "مساخط", "حمار", "حمير", "حمارة", "كلب", "كلاب", "كلبة", "بغل", "حيوان", "حيوانات", "مكلخ", "تفو",
    "عطاي", "بزولة", "كس", "كسمك", "منيوك",
    "ينعل", "انعل", "نعلة", "نعله", "نعلت", "لعنة", "لعنه", "لعنك", "لمك", "امك", "امسخك", "مسخك", "قرد",
    "قرود", "قروده", "قرودة", "لحاس", "لحاسة", "لحاسين", "زبل", "بوجعران", "تقود", "تقودو", "تقوادت",
    "يلعن", "تناكت", "تناك", "يمسخك", "يمسخ", "خريه", "خرية", "كلبه", "قلاوي", "عاهره", "عاهرة", "يحويه",
    "يحوي", "حوا", "اتفو", "دعارة", "دعاره", "وسخ", "موسخ", "خانز", "عتروس", "خنزير", "خنازير",
    # francais et anglais, frequents dans les commentaires
    "merde", "putain", "pute", "putes", "salope", "salopes", "salop", "connard", "connards", "conne", "con",
    "cons", "nique", "niquer", "niquez", "fdp", "ntm", "encule", "enculé", "encules", "enculés", "bordel",
    "batard", "bâtard", "batards", "pd", "enfoire", "enfoiré", "fuck", "fucking", "fucked", "shit", "bitch",
    "bitches", "wtf", "asshole", "bastard",
}
# Debuts de mots assez longs pour ne correspondre qu'a des gros mots (zaml -> zamla, zamlin...).
_DEBUTS = ("9ahb", "qahb", "kahb", "9a7b", "zaml", "zwaml", "n7wi", "nhwi", "nikm", "tbnm", "tabon", "t9awd", "tqawd", "تقحب", "قحب", "تقواد", "يتقود", "ينعل", "na3lat",
           "chmat", "charmot", "قحب", "زوامل", "شرموط", "شراميط", "طبون", "نيكم", "منيوك", "fuck", "encul",
           "salop", "connard")
_ARTICLES = ("wal", "wel", "wl", "al", "el", "l", "w", "b", "f", "fl", "bl",
             "وال", "بال", "فال", "ال", "و", "ف", "ب", "ل")
_MOT = re.compile(r"[\w؀-ۿ]+")
_HARAKAT = re.compile(r"[ً-ٟـ]")   # voyelles et allongement (tatweel)


def _formes(mot: str):
    """Le mot, sa version sans lettres repetees (zebiii -> zebi), et sans article."""
    mot = _HARAKAT.sub("", mot.lower())
    court = re.sub(r"(.)\1{2,}", r"\1", mot)
    formes = {mot, court, re.sub(r"(.)\1+", r"\1", mot)}
    for f in list(formes):
        for a in _ARTICLES:
            if f.startswith(a) and len(f) - len(a) >= 2:
                formes.add(f[len(a):])
    return formes


def est_vulgaire(texte: str) -> bool:
    for mot in _MOT.findall(str(texte)):
        for f in _formes(mot):
            if f in _MOTS or f.startswith(_DEBUTS):
                return True
    return False


# Racines cherchees a l'interieur des mots, pour attraper conjugaisons, pluriels et mots colles
# (ya9hba, tbnomkom, يمسخكم...). Ecarte aussi des mots corrects : a utiliser quand on peut se
# permettre de perdre des avis (exploration dans Orange), pas pour juger un avis precis.
_RACINES = (
    "9hb", "qhb", "q7b", "97b", "9a7b", "kahb", "zeb", "zab", "zml", "zaml", "zamel", "nik", "n7w", "nhw",
    "khra", "5ra", "t9wd", "t9awd", "tqawd", "9wad", "qwad", "mok", "zbi", "zbb", "tbn", "tabon", "chmat",
    "n3al", "n3l", "l3n", "maskh", "msakh", "mskh", "kalb", "kelb", "klab", "7mar", "hmar", "7mir", "9lawi",
    "qlawi", "merd", "pute", "puta", "salop", "fuck", "shit", "bitch", "toz", "wsekh", "wsakh", "khanz",
    "bghel", "l7as", "da3ar", "mouk", "9a7e", "qa7e", "9ahe", "9aha", "qaha", "9awad", "qawad", "9wd", "khnzir",
    "khanzir", "nayak", "nayek", "nayk", "9rod", "9rd", "9ird", "qird", "na3l", "mklkh", "kalakh", "klkh", "mkl5",
    "skhot", "skhout", "ymsak", "lymsak", "9liw", "qliw", "lmk", "dyouth", "diyouth", "tfo",
    "قحب", "كحب", "زب", "نيك", "نحوي", "نحويك", "خرا", "خري", "طبن", "زامل", "زمل", "قواد", "قود", "شرموط",
    "شراميط", "عاهر", "لعن", "نعل", "مسخ", "كلب", "حمار", "حمير", "قلاو", "تناك", "حوي", "زبل", "وسخ",
    "عطاي", "بزول", "منيوك", "خنزير", "خنازير", "عتروس", "تفو", "دعار", "قرد", "قرود", "لحاس",
    "ديوث", "لحيس", "سافل", "سفال", "كرد", "مكلخ", "مقلخ", "قليو", "لمك", "فمك", "خنز",
)


def est_suspect(texte: str) -> bool:
    """Plus strict qu'est_vulgaire : un mot qui contient une racine grossiere suffit."""
    if est_vulgaire(texte):
        return True
    for mot in _MOT.findall(str(texte)):
        for f in _formes(mot):
            if any(r in f for r in _RACINES):
                return True
    return False
