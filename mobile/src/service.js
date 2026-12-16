// Couche service : toute la communication avec l'API est ici, et nulle part ailleurs.
export class ErreurService extends Error {}

const MESSAGES = {
  401: 'Application non autorisee.',
  422: 'Avis vide ou trop long (1000 caracteres au maximum).',
  429: 'Trop de demandes, patientez une minute.',
};

export async function analyser(api, texte, delaiMs = 8000) {
  const controle = new AbortController();
  const minuteur = setTimeout(() => controle.abort(), delaiMs); // delai d'attente
  let r;
  try {
    r = await fetch(`${api.url}/v1/explain`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-API-Key': api.cle },
      body: JSON.stringify({ texte }),
      signal: controle.signal,
    });
  } catch (e) {
    throw new ErreurService(e.name === 'AbortError'
      ? 'Le service ne repond pas, reessayez.' : 'Pas de connexion au service.');
  } finally {
    clearTimeout(minuteur);
  }
  if (r.ok) return r.json(); // { sentiment, confiance, ecriture, mots, version_modele, id_requete }
  throw new ErreurService(MESSAGES[r.status] ?? `Erreur du service (${r.status}).`);
}
