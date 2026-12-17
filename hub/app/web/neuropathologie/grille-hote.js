// Adaptation de transport et de restitution. La grille de Rémi conserve son moteur.
function exporterLectureNeuropathologique() {
  const cadreObservable = nom => {
    const lignes = lignesGroupes([nom]).filter(l => !/^\s*Non regardés\s*:/.test(l));
    const presents = signesDe(nom).filter(x => E.signes[x.k] === POS);
    return lignes.flatMap(l => {
      const signe = presents.find(x => l.endsWith(" · " + x.l + " — PRÉSENT"));
      const dejaSepares = [...identifiantsPhysiologiques, "neuropathDiffere"];
      if (signe && dejaSepares.includes(signe.k)) return [];
      if (l.trim().startsWith("Absents :")) {
        const absents = SIGNES.filter(x => x.g === nom && E.signes[x.k] === NEG &&
          !dejaSepares.includes(x.k) && (etatGroupe(nom) !== "non" || !blocable(x)));
        return absents.length ? [{texte:"Absents : " + absents.map(x => x.l.toLowerCase()).join(" · ") + "."}] : [];
      }
      // La variante appartient à la rubrique physiologique, même si le
      // moteur natif l'affiche entre parenthèses dans le constat de cadre.
      const texte = l.trim().replace(/ \(variante normale : .*\)\.?$/, ".");
      if (!texte || texte === nom + ".") return [];
      return [{ texte, ...(signe ? { signe:signe.k } : {}) }];
    });
  };
  const doc = collecter();
  const gyration = MESURE.opts.find(option => option.k === E.mesure.opt);
  const physio = VARIANTES.filter(x => E.variantes[x.k]).map(x => x.l);
  for (const id of identifiantsPhysiologiques) {
    const signe = SIGNES.find(x => x.k === id);
    if (signe && E.signes[id])
      physio.push(signe.l + (E.signes[id] === POS ? " — PRÉSENT" : " — ABSENT"));
  }
  doc.restitution = {
    contexte: groupes().filter(horsLame).flatMap(cadreObservable),
    lame: groupes().filter(g => !horsLame(g)).flatMap(cadreObservable),
    macro_commun: [
      ...PRELEV.filter(x => E.prelev[x.k] && x.g?.startsWith("Gestes") && x.k !== "congele").map(x => x.l),
      ...TECHNIQUES.filter(t => gestesTechnique.includes(t.k) && E.techniques[t.k]).map(t => t.l),
      gyration ? "Gyration · " + gyration.l : "",
    ].filter(Boolean),
    physio,
    lectures: [
      [Object.keys(E.prelev).length, "Prélèvement", verdictPrelevement().txt],
      [E.blocs.length, "Blocs lus", E.blocs.join(", ")],
      [E.kcl || Object.keys(E.retention).length, "Rétention", verdictRetention().txt],
      [E.stade, "Maturation", verdictMaturation().txt],
      [E.mesure.def || Object.values(E.mesure.v).some(n => n != null),
       "Mesures et stade", verdictMesure().txt],
      [E.signes.neuropathDiffere === POS,
       "Renvoi", SIGNES.find(x => x.k === "neuropathDiffere").l],
    ].filter(([actif]) => actif).map(([, titre, texte]) => ({ titre, texte })),
    techniques: TECHNIQUES.filter(t => E.techniques[t.k] && !gestesTechnique.includes(t.k)).map(t => t.l),
    signes: SIGNES.filter(s => E.signes[s.k]).map(s => ({
      id:s.k, libelle:s.l, etat:E.signes[s.k], codes:codesDe(s),
      zone:identifiantsPhysiologiques.includes(s.k) || s.k === "neuropathDiffere" ? "commun" :
        horsLame(s.g) ? "contexte" : "lame",
    })),
    termes: Object.keys(E.foeto).map(id => ({ id, libelle:foetoLabel(id) })),
  };
  return doc;
}

// Le rapport original reste disponible dans la grille. L’hôte récupère aussi
// les constats structurés pour répartir le contexte et la lecture sur lame.
const ecouteGrille = recevoirHote;
window.removeEventListener("message", ecouteGrille);
window.addEventListener("message", e => {
  if (e.origin === window.origin && e.source === window.parent && e.data?.type === "grille:init")
    ecouteGrille(e);
});

// Présentation Bordeaux autour des contrôles et des règles natifs de la grille.
const voletMacro = document.documentElement.dataset.voletNeuro === "macro";
function rubrique(parent, titre, id) {
  const conteneur = document.createElement("details");
  conteneur.id = id;
  conteneur.className = "rubrique-neuro";
  const resume = document.createElement("summary");
  resume.textContent = titre;
  conteneur.append(resume);
  parent.append(conteneur);
  return conteneur;
}
function titreNeuro(parent, titre) {
  const h = document.createElement("h2");
  h.textContent = titre;
  parent.append(h);
}
function aider(conteneur, texte) {
  if (!texte) return;
  const aide = rubrique(conteneur, "Aide et références", "");
  aide.classList.add("aide-neuro");
  const p = document.createElement("p");
  p.textContent = texte;
  aide.append(p);
}
const pageNeuro = document.createElement("div");
pageNeuro.className = "page-neuro";
document.querySelector(".wrap").append(pageNeuro);
titreNeuro(pageNeuro, "Données systématiques communes");
const boutonsPrelevement = Array.from(document.querySelectorAll('#prelevement [data-act="prelev"]'));
const boutonsTechniques = Array.from(document.querySelectorAll('#techniques [data-act="tech"]'));
function repartirBoutons(conteneur, boutons, cles, definitions) {
  const boite = document.createElement("div");
  boite.className = "chips";
  conteneur.append(boite);
  for (const bouton of boutons.filter(b => cles.includes(b.dataset.k))) {
    // Conserver le conteneur d’origine pour le rafraîchissement des états natifs.
    const carte = document.createElement("div");
    boite.append(carte);
    carte.append(bouton);
    const definition = definitions.find(d => d.k === bouton.dataset.k);
    aider(carte, definition?.manque || definition?.q);
  }
}
// Les routines natives peignent les boutons par identifiant de conteneur.
// Les boutons déplacés gardent le même style et sont rafraîchis après peindre.
const peindreOriginal = peindre;
peindre = function() {
  peindreOriginal();
  for (const bouton of boutonsPrelevement)
    bouton.className = "chip" + (E.prelev[bouton.dataset.k] ? " on" : "");
  const suggestions = suggerer();
  for (const bouton of boutonsTechniques)
    bouton.className = "chip" + (E.techniques[bouton.dataset.k] ? " on" : suggestions[bouton.dataset.k] ? " sugg" : "");
};

let zoneAnormale;
let zoneNormale;
let etatBordeaux;
let ficheBordeaux;
const gestesTechnique = ["fixationZinc", "congelation", "pigmentIctere"];
const identifiantsPhysiologiques = ["laminationNormaleSousGyri", "laminaVermis", "laminaHemisphere", "sansMacrophagesMyeline"];
const conteneurSigne = id => Array.from(document.querySelectorAll("[data-k],[data-auto]"))
  .find(el => (el.dataset.act === "les" && el.dataset.k === id) || el.dataset.auto === id)?.closest(".item");
function cadreVisuel(nom) {
  const i = groupes().indexOf(nom);
  return $("grp_" + i)?.parentElement;
}

if (voletMacro) {
  const gestes = rubrique(pageNeuro, "Gestes de prélèvement et de fixation", "macro-gestes");
  gestes.append($("secPrelevement"));
  repartirBoutons($("secPrelevement"), boutonsPrelevement, ["basilaire", "duremere", "hypophyse", "yeux", "pigmentIct"], PRELEV);
  const titreGestes = document.createElement("h3");
  titreGestes.textContent = "Gestes à prévoir";
  $("secPrelevement").append(titreGestes);
  repartirBoutons($("secPrelevement"), boutonsTechniques, gestesTechnique, TECHNIQUES);
  // « Encéphale prélevé » et « Fragment congelé » sont pilotés par le formulaire macro.
  for (const bouton of boutonsPrelevement)
    if (!["basilaire", "duremere", "hypophyse", "yeux", "pigmentIct"].includes(bouton.dataset.k)) bouton.hidden = true;
  const gyration = rubrique(pageNeuro, "Gyration et repères macroscopiques", "macro-gyration");
  gyration.append($("secMaturation"));
  // Le choix gyral natif alimente toujours les règles sur lame.
  $("secMaturation").classList.add("seulement-gyration");
} else {
  const blocsLus = rubrique(pageNeuro, "Blocs examinés et échantillonnage", "micro-blocs");
  blocsLus.append($("secPrelevement"));
  const regions = rubrique(pageNeuro, "Régions anatomiques étudiées", "micro-regions");
  // Les nœuds restent dans une section active pour le gestionnaire natif.
  const regionSection = document.createElement("section");
  regions.append(regionSection);
  repartirBoutons(regionSection, boutonsPrelevement, ["etages", "hippocampe", "matriceGerm", "thalamus"], PRELEV);
  for (const bouton of boutonsPrelevement)
    if (PRELEV.find(p => p.k === bouton.dataset.k)?.g.startsWith("Gestes") || bouton.dataset.k === "encephalePreleve") bouton.hidden = true;
  const recevabilite = rubrique(pageNeuro, "Recevabilité de l’examen", "micro-recevabilite");
  recevabilite.append($("vPrelevement"));
  rubrique(pageNeuro, "Rétention, autolyse et artefacts", "micro-retention").append($("secRetention"));
  if ($("retDetail")) rubrique($("secRetention"), "Aide sur le critère de rétention", "micro-aide-retention").append($("retDetail"));
  const maturation = rubrique(pageNeuro, "Maturation en fonction du terme", "micro-maturation");
  const termeLecture = $("sa").closest(".field");
  termeLecture.querySelector("label").textContent = "Terme retenu pour la lecture (SA)";
  maturation.append(termeLecture, $("secMaturation"));
  const physio = rubrique(pageNeuro, "Structures transitoires et repères physiologiques", "micro-physiologie");
  const sectionPhysio = document.createElement("section");
  physio.append(sectionPhysio);
  for (const nom of groupes().filter(g => !horsLame(g))) {
    const variantes = cadreVisuel(nom)?.querySelector(".varRow");
    if (variantes) {
      const repere = document.createElement("h3");
      repere.textContent = nom;
      sectionPhysio.append(repere, variantes);
    }
  }
  for (const id of identifiantsPhysiologiques) {
    const signe = conteneurSigne(id);
    if (signe) sectionPhysio.append(signe);
  }
  const niveaux = rubrique(pageNeuro, "Niveaux médullaires examinés et orientation", "micro-moelle");
  const sectionMoelle = document.createElement("section");
  niveaux.append(sectionMoelle);
  sectionMoelle.append($("mesDefs"));
  repartirBoutons(sectionMoelle, boutonsPrelevement, ["moelleNiveaux", "moelleOrientee"], PRELEV);
  $("mesOpts").hidden = true; // Gyration saisie une seule fois dans la macroscopie.
  const techniques = rubrique(pageNeuro, "Étude histochimique et immunohistochimique", "micro-techniques");
  techniques.append($("secTechniques"));
  boutonsTechniques.filter(b => gestesTechnique.includes(b.dataset.k)).forEach(b => { b.hidden = true; });
}

const controles = document.createElement("div");
controles.className = "neuro-volets";
pageNeuro.append(controles);
for (const mode of ["normal", "anormal"]) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "chip";
  b.textContent = mode === "normal" ? "Normal" : "Anormal";
  b.dataset.mode = mode;
  b.onclick = () => ouvrirVoletBordeaux(mode);
  controles.append(b);
}
zoneNormale = document.createElement("div");
zoneAnormale = document.createElement("div");
zoneNormale.id = "neuro-normal";
zoneAnormale.id = "neuro-anormal";
zoneNormale.hidden = zoneAnormale.hidden = true;
pageNeuro.append(zoneNormale, zoneAnormale);
const renvoi = conteneurSigne("neuropathDiffere");
if (voletMacro) {
  rubrique(zoneAnormale, "Contexte hors lame", "macro-contexte").append($("secContexte"));
} else {
  zoneAnormale.append($("secSignes"));
  // Un cadre est dépliable sans écrire une réponse Oui, Non ou Absent.
  const noms = ["Cortex : migration, lamination et ligne médiane",
    "Fosse postérieure : cervelet, aqueduc et tronc cérébral", "Tube neural et moelle épinière",
    "Anomalies de maturation", "Lésions acquises : destruction, hémorragie et substance blanche",
    "Neurones : surcharge", "Motoneurones et chromatolyse"];
  const liste = $("signes");
  groupes().filter(g => !horsLame(g)).forEach((nom, i) => {
    const cadre = cadreVisuel(nom);
    if (!cadre) return;
    rubrique(liste, noms[i] || nom, "lecture-cadre-" + i).append(cadre);
  });
  const foeto = rubrique($("secSignes"), "Autres anomalies et recherche FOETO", "neuro-foeto");
  foeto.append($("foetoRech"), $("foeto"));
  const synthese = rubrique(pageNeuro, "Synthèse et compte rendu", "neuro-synthese");
  for (const [id, libelle] of [["secAssoc", "Associations"], ["secNegatifs", "Négatifs obligatoires"],
                               ["secCR", "Compte rendu et commentaire libre"]]) {
    const titre = document.createElement("h3");
    titre.textContent = libelle;
    synthese.append(titre, $(id));
  }
  if (renvoi) $("secCR").append(renvoi);
  repartirBoutons($("secCR"), boutonsPrelevement, ["renvoiNeuro"], PRELEV);
  $("btnExport").textContent = "Exporter la lecture en JSON";
  $("btnCopie").parentElement.append($("btnExport"));
  const noteTechniques = $("techNote");
  if (noteTechniques?.textContent) {
    aider($("secTechniques"), noteTechniques.textContent);
    noteTechniques.hidden = true;
  }
}

// Les détails bibliographiques restent disponibles au niveau du signe.
for (const note of pageNeuro.querySelectorAll(".lbl > .meta")) {
  if (note.textContent.length < 105) continue;
  aider(note.parentElement, note.textContent);
  note.hidden = true;
}

function ouvrirVoletBordeaux(mode) {
  if (!ficheBordeaux) return;
  const ancien = etatBordeaux;
  if (!ancien || ancien.mode !== mode) {
    etatBordeaux = {id:ficheBordeaux.id, titre:ficheBordeaux.titre, examen:ficheBordeaux.examen,
      mode, items:[], commentaire:""};
    if (ancien) {
      Object.assign(etatBordeaux, ancien.autre_volet || {});
      etatBordeaux.autre_volet = {items:ancien.items, commentaire:ancien.commentaire, notes:ancien.notes};
    }
  }
  afficherVoletBordeaux();
  envoyerEtatBordeaux();
}
function envoyerEtatBordeaux() {
  window.parent.postMessage({type:"bordeaux:etat", module:MODULE, etat:etatBordeaux}, window.origin);
}
function afficherVoletBordeaux() {
  const normal = etatBordeaux?.mode === "normal";
  zoneNormale.hidden = !normal;
  zoneAnormale.hidden = etatBordeaux?.mode !== "anormal";
  for (const bouton of controles.querySelectorAll("button"))
    bouton.setAttribute("aria-pressed", String(bouton.dataset.mode === etatBordeaux?.mode));
  zoneNormale.replaceChildren();
  if (normal) {
    let groupe = null;
    for (const x of ficheBordeaux.normaux) {
      if (x.groupe && groupe !== x.groupe) {
        const h = document.createElement("h3");
        h.textContent = x.groupe;
        zoneNormale.append(h);
      }
      groupe = x.groupe;
      const label = document.createElement("label");
      label.className = "normal-bordeaux";
      const entree = document.createElement("input");
      entree.type = x.nombre ? "number" : "checkbox";
      const valeur = etatBordeaux.items.find(v => v.id === x.id);
      if (x.nombre) {
        entree.min=0; entree.value=valeur?.mesure ?? "";
      } else {
        entree.checked = Boolean(valeur);
        if (x.unique) entree.dataset.unique=x.unique;
      }
      entree.onchange = () => {
        const choisi = x.nombre ? entree.value !== "" : entree.checked;
        etatBordeaux.items = etatBordeaux.items.filter(v => v.id !== x.id && !(choisi && x.unique && v.unique === x.unique));
        if (choisi) etatBordeaux.items.push({...x, presence:"present", mesure:x.nombre ? entree.value : null});
        if (choisi && x.unique) for (const autre of zoneNormale.querySelectorAll("[data-unique]"))
          if (autre !== entree && autre.dataset.unique === x.unique) autre.checked = false;
        envoyerEtatBordeaux();
      };
      label.append(entree, x.libelle);
      zoneNormale.append(label);
    }
    const note = document.createElement("textarea");
    note.rows = 2;
    note.placeholder = "Précisions pour le compte rendu";
    note.setAttribute("aria-label", note.placeholder);
    note.value = etatBordeaux.commentaire || "";
    note.oninput = () => {
      etatBordeaux.commentaire = note.value;
      envoyerEtatBordeaux();
    };
    zoneNormale.append(note);
  }
  let historique = document.getElementById("bordeaux-historique");
  historique?.remove();
  if (!zoneAnormale.hidden && (etatBordeaux.items.length || etatBordeaux.commentaire)) {
    historique = rubrique(zoneAnormale, "Anciennes constatations · lecture seule", "bordeaux-historique");
    const notes = document.createElement("pre");
    notes.style.whiteSpace = "pre-wrap";
    notes.textContent = [...etatBordeaux.items.map(x => (x.presence === "absent" ? "Noté absent · " : "") + x.libelle),
      etatBordeaux.commentaire].filter(Boolean).join("\n");
    historique.append(notes);
  }
}
function appliquerGestesBordeaux(gestes) {
  const correspondances = {preleve:"encephalePreleve", congelation:"congele"};
  let modifie = false;
  for (const [k,v] of Object.entries(correspondances)) {
    const avant = Boolean(E.prelev[v]);
    const apres = gestes[k] === "o";
    if (avant === apres) continue;
    if (apres) E.prelev[v] = true;
    else delete E.prelev[v];
    modifie = true;
  }
  if (modifie) peindre();
}
// Second écouteur après l’initialisation native contrôlée ci-dessus.
window.addEventListener("message", e => {
  if (e.origin !== window.origin || e.source !== window.parent || e.data?.type !== "grille:init") return;
  ficheBordeaux = e.data.fiche;
  etatBordeaux = e.data.etat || null;
  afficherVoletBordeaux();
  appliquerGestesBordeaux(e.data.gestes || {});
});
new ResizeObserver(() => {
  window.parent.postMessage({type:"bordeaux:hauteur", module:MODULE, hauteur:pageNeuro.offsetHeight + 20}, window.origin);
}).observe(pageNeuro);
