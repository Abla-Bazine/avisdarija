"""Telecharge les deux jeux publics dans data/raw/ (a lancer une seule fois).

- MDMD : 42 000 commentaires Facebook, sentiment 1/2/3, langue (DAL, DAA, ...).
  https://huggingface.co/datasets/otmangi/MDMD
- MYC : 19 991 commentaires YouTube, polarite 1/-1 (fichier UTF-16).
  https://github.com/MouadJb/MYC  (Jbel et Jabrane, arXiv 2303.15987)
Les fichiers sont ensuite versionnes par DVC (dvc add), pas par Git.
"""
import urllib.request

from src.config import DATA_RAW

SOURCES = {
    "MDMD.csv": "https://huggingface.co/datasets/otmangi/MDMD/resolve/main/MDMD.csv",
    "MYC.csv": "https://raw.githubusercontent.com/MouadJb/MYC/main/DATA_CLEANED.csv",
}


def main():
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    for nom, url in SOURCES.items():
        cible = DATA_RAW / nom
        if cible.exists():
            print(f"{nom} deja present")
            continue
        urllib.request.urlretrieve(url, cible)
        print(f"{nom} : {cible.stat().st_size / 1024:.0f} Ko")


if __name__ == "__main__":
    main()
