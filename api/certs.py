"""Cree un certificat HTTPS local (autorite de test trustme) pour lancer l'API en HTTPS.

    python api/certs.py
    uvicorn api.app.main:app --port 8443 --ssl-keyfile api/certs/cle.pem --ssl-certfile api/certs/cert.pem

Le client doit faire confiance a api/certs/ca.pem (ex. requests.get(..., verify="api/certs/ca.pem")).
En production, le HTTPS est assure par la passerelle (Ingress) avec un certificat reconnu.
"""
from pathlib import Path

import trustme

dossier = Path(__file__).resolve().parent / "certs"
dossier.mkdir(exist_ok=True)
ca = trustme.CA()
cert = ca.issue_cert("localhost", "127.0.0.1")
ca.cert_pem.write_to_path(str(dossier / "ca.pem"))
cert.private_key_pem.write_to_path(str(dossier / "cle.pem"))
cert.cert_chain_pems[0].write_to_path(str(dossier / "cert.pem"))
print("certificats ecrits dans", dossier)
