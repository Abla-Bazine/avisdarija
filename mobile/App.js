// Ecran unique : saisir un avis en darija, l'envoyer a l'API, afficher le sentiment.
// Quatre etats : saisie, chargement, resultat, erreur.
import { StatusBar } from 'expo-status-bar';
import { useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';

import { API } from './src/config';
import { analyser } from './src/service';

const COULEURS = { positif: '#1b7a34', negatif: '#b42318', neutre: '#5f6b7a' };
const LIBELLES = { positif: 'Positif', negatif: 'Negatif', neutre: 'Neutre' };

export default function App() {
  const [texte, setTexte] = useState('');
  const [chargement, setChargement] = useState(false);
  const [resultat, setResultat] = useState(null);
  const [erreur, setErreur] = useState(null);

  async function envoyer() {
    if (texte.trim().length < 2) {
      setErreur("L'avis est trop court pour etre analyse.");
      return;
    }
    setChargement(true); setErreur(null); setResultat(null);
    try {
      setResultat(await analyser(API, texte.trim()));
    } catch (e) {
      setErreur(e.message);
    } finally {
      setChargement(false);
    }
  }

  return (
    <ScrollView contentContainerStyle={s.page}>
      <Text style={s.titre}>AvisDarija</Text>
      <Text style={s.aide}>Avis en darija, ecriture arabe ou arabizi</Text>
      <TextInput style={s.saisie} multiline value={texte} onChangeText={setTexte} maxLength={1000}
                 placeholder="ex. khdma mzyana, tbarklah 3likom" testID="saisie" />
      <Pressable style={[s.bouton, chargement && s.inactif]} onPress={envoyer} disabled={chargement}
                 testID="analyser">
        <Text style={s.texteBouton}>Analyser</Text>
      </Pressable>

      {chargement && <ActivityIndicator size="large" style={{ marginTop: 24 }} />}
      {erreur && <Text style={s.erreur} testID="erreur">{erreur}</Text>}
      {resultat && (
        <View style={s.carte} testID="resultat">
          <Text style={[s.sentiment, { color: COULEURS[resultat.sentiment] }]}>
            {LIBELLES[resultat.sentiment]}
          </Text>
          <Text style={s.detail}>
            confiance {resultat.confiance.toFixed(2)} · {resultat.ecriture} · modele v{resultat.version_modele}
          </Text>
          <Text style={s.aide}>Mots decisifs (bleu : vers ce sentiment, gris : contre) :</Text>
          <View style={s.mots}>
            {resultat.mots.map((m, i) => (
              <Text key={i} style={[s.mot, m.poids > 0 ? s.pour : s.contre]}>{m.mot}</Text>
            ))}
          </View>
          <Text style={s.ref}>ref. {resultat.id_requete}</Text>
        </View>
      )}
      <StatusBar style="auto" />
    </ScrollView>
  );
}

const s = StyleSheet.create({
  page: { padding: 24, paddingTop: 60, backgroundColor: '#f6f7f9', flexGrow: 1 },
  titre: { fontSize: 28, fontWeight: '700', color: '#1f3a5f' },
  aide: { color: '#5f6b7a', marginTop: 4, marginBottom: 8 },
  saisie: { backgroundColor: '#fff', borderColor: '#c5ccd6', borderWidth: 1, borderRadius: 8,
            minHeight: 100, padding: 12, fontSize: 16, textAlignVertical: 'top' },
  bouton: { backgroundColor: '#1f3a5f', borderRadius: 8, padding: 14, alignItems: 'center', marginTop: 12 },
  inactif: { opacity: 0.5 },
  texteBouton: { color: '#fff', fontSize: 16, fontWeight: '600' },
  erreur: { marginTop: 20, backgroundColor: '#fdecea', color: '#8a1c13', padding: 12, borderRadius: 8 },
  carte: { marginTop: 20, backgroundColor: '#fff', borderRadius: 8, padding: 16 },
  sentiment: { fontSize: 26, fontWeight: '700' },
  detail: { color: '#5f6b7a', marginVertical: 6 },
  mots: { flexDirection: 'row', flexWrap: 'wrap' },
  mot: { margin: 3, paddingHorizontal: 10, paddingVertical: 4, borderRadius: 12, overflow: 'hidden' },
  pour: { backgroundColor: '#dbeafe' },
  contre: { backgroundColor: '#eceff3', color: '#5f6b7a' },
  ref: { marginTop: 10, fontSize: 12, color: '#8a94a3' },
});
