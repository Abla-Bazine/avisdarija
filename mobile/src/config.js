// Adresse et cle de l'API : le seul fichier qui change selon l'endroit ou tourne l'application.
//   navigateur du poste (npm run web) : http://localhost:8010
//   emulateur Android                 : http://10.0.2.2:8010
//   telephone sur le meme wifi        : http://IP_DU_POSTE:8010  (lancer l'API avec --host 0.0.0.0)
// Port 8010 : sur ce poste, 8000 est pris par un conteneur Airbyte quand Docker tourne.
// La cle d'une application mobile n'est pas un secret (elle est dans l'application installee) :
// elle identifie l'application et permet de la limiter ou de la revoquer, pas d'authentifier une personne.
// Les valeurs viennent de mobile/.env (EXPO_PUBLIC_API_URL, EXPO_PUBLIC_API_KEY), non versionne.
export const API = {
  url: process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8010',
  cle: process.env.EXPO_PUBLIC_API_KEY ?? '',
};
