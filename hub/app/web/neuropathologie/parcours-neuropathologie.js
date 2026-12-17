function parcoursNeuropathologie(source, fiches) {
  const contexte = $("secContexte");
  const ancien = $("etapes");
  const espace = document.createElement("section");
  espace.id = "parcours-neuropathologie";
  espace.inert = true;
  contexte.after(espace);
  const style = document.createElement("style");
  style.textContent = `
#parcours-neuropathologie nav{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
#parcours-neuropathologie nav button[aria-pressed=true]{color:white;background:#235c54}
#parcours-neuropathologie details{border:1px solid #bdd0cd;border-radius:8px;margin:8px 0;padding:8px 12px}
#parcours-neuropathologie summary{cursor:pointer;color:var(--drape);font-weight:650}
#parcours-neuropathologie iframe{width:100%;border:0;display:block}
#parcours-neuropathologie [hidden]{display:none!important}
#parcours-neuropathologie .neuro-photos{margin-block:12px}
#parcours-neuropathologie .neuro-photos h4{margin:8px 0}
#parcours-neuropathologie .sousTitre{margin-top:12px}
`;
  espace.append(style);
  const navigation = document.createElement("nav");
  navigation.setAttribute("aria-label", "Examen de l’encéphale");
  espace.append(navigation);
  const commun = document.createElement("div");
  const lectureCadre = document.createElement("div");
  const macroscopie = document.createElement("div");
  espace.append(commun, lectureCadre, macroscopie);
  const details = (parent, libelle, id) => {
    const bloc = document.createElement("details");
    bloc.id = id;
    const titre = document.createElement("summary");
    titre.textContent = libelle;
    bloc.append(titre);
    parent.append(bloc);
    return bloc;
  };
  const photos = details(commun, "Clichés photographiques", "neuro-cliches");
  const groupes = [
    ["Prélèvement et fixation", "prelevement", ["preleve", "fixation", "duree_fixation", "prelevement_detail"]],
    ["État de conservation et recevabilité macroscopique", "conservation", ["etat_reception", "consistance"]],
    ["Biométries", "biometries", [
      "masse_enc", "masse_cerv", "ratio_ce", "DOFD", "DOFG", "DT", "DTC", "HautVermis", "CC",
      "oeil_d_dt", "oeil_d_dap", "oeil_d_dc", "oeil_g_dt", "oeil_g_dap", "oeil_g_dc",
    ]],
    ["Prélèvements pour histologie et congélation", "histologie", ["blocs", "congelation", "prelev_detail"]],
  ];
  const anomalies = [
    ["Fosse postérieure", ["fosse_post"]],
    ["Aspect général et hémisphères cérébraux", ["symetrie", "aspect_detail"]],
    ["Méninges", ["meninges", "meninges_detail"]],
    ["Gyration", ["gyration", "gyration_detail"]],
    ["Polygone de Willis", ["willis", "willis_detail"]],
    ["Corps mamillaires", ["mamillaires"]],
    ["Colliculi", ["colliculi"]],
    ["Cervelet", ["cervelet_aspect", "cervelet_detail"]],
    ["Aqueduc de Sylvius", ["aqueduc", "aqueduc_detail"]],
    ["Tronc cérébral", ["tronc"]],
    ["Corps calleux", ["cc", "cc_detail"]],
    ["Système ventriculaire", ["ventricules"]],
    ["Globes oculaires", ["oculaire_detail"]],
    ["Tranches de l’hémisphère droit", ["thd", "thd_detail"]],
    ["Tranches de l’hémisphère gauche", ["thg", "thg_detail"]],
    ["Autres constatations", ["macro_detail", "commentaire"]],
  ];
  function deplacerChamps(parent, clefs) {
    for (const cle of clefs) parent.append($("ch_wrap_" + cle));
  }
  for (const [libelle, id, clefs] of groupes)
    deplacerChamps(details(commun, libelle, "neuro-" + id), clefs);
  commun.insertBefore(photos, $("neuro-biometries"));
  $("it_preleve").querySelector('[data-e="n"]').textContent = "Non prélevé";
  // Les éléments photographiques et leurs attributs d’origine gardent la région.
  for (const etape of ETAPES) {
    const galerie = $("ph_" + etape.id);
    const ajout = ancien.querySelector('[data-add="' + etape.id + '"]');
    const region = document.createElement("div");
    region.className = "neuro-photos";
    const titre = document.createElement("h4");
    titre.textContent = etape.t;
    region.append(titre, galerie, ajout);
    photos.append(region);
  }
  for (const [i, [libelle, clefs]] of anomalies.entries())
    deplacerChamps(details(macroscopie, libelle, "neuro-macro-" + i), clefs);
  // Un éventuel champ nouveau reste visible même s’il n’est pas encore réparti.
  for (const champ of ancien.querySelectorAll(".ch"))
    macroscopie.lastElementChild.append(champ);
  ancien.hidden = true;

  // Les contrôles d’examen restent accessibles sans ouvrir le volet Anormal.
  // Chaque bouton agit sur la même valeur et le même identifiant historiques.
  const limites = details(commun, "Limites de l’examen macroscopique", "neuro-limites");
  const controles = [];
  for (const etape of ETAPES) for (const champ of etape.champs) {
    if (champ.t !== "chips") continue;
    const groupe = $("ch_" + champ.id);
    for (const original of groupe.querySelectorAll("button[data-v]")) {
      if (!/^(Non vus?|Non analysable|Non prélevé|Non évaluable)$/.test(original.dataset.v)) continue;
      original.hidden = true;
      const bouton = document.createElement("button");
      bouton.type = "button";
      bouton.className = "mini";
      bouton.textContent = champ.l + " · " + original.dataset.v;
      controles.push([original, bouton]);
      bouton.onclick = () => {
        const val = original.dataset.v;
        const actuelle = chipsDe(champ.id);
        if (!actuelle.includes(val) && actuelle.length && !champ.multi &&
            !confirm("Remplacer la valeur renseignée par cette limite de l’examen ?")) return;
        const valeur = actuelle.includes(val) ? actuelle.filter(v => v !== val) :
          champ.multi ? [...actuelle, val] : [val];
        poserChips(champ.id, valeur);
        afficherLimites();
        majTallies();
        enregistrer();
      };
      limites.append(bouton);
    }
  }
  function afficherLimites() {
    for (const [original, bouton] of controles)
      bouton.setAttribute("aria-pressed", original.getAttribute("aria-pressed") || "false");
  }

  const relecture = details(espace, "Ancienne grille encéphale et moelle · lecture seule", "neuro-archives");
  relecture.hidden = true;
  const archive = document.createElement("pre");
  archive.style.whiteSpace = "pre-wrap";
  relecture.append(archive);
  let page = location.hash === "#neuro_micro-cerveau_moelle" ? "neuro_micro" : "fixation";
  let lecture = null;
  let cadre;
  let initialise = false;
  let numero;
  let choix = new Map();

  function fiche() { return fiches.find(f => f.examen === page); }
  function etat() { return choix.get(fiche().id); }
  function macroscopique() { return page === "fixation"; }
  function renseigneEtat(id) { return etatDe(id); }
  function gestes() {
    return { preleve: renseigneEtat("preleve"), congelation: renseigneEtat("congelation") };
  }
  function appliquerGestesHistoriques() {
    const p = lecture?.grille?.prelev || {};
    if (!etatDe("preleve") && p.encephalePreleve) poserEtat("preleve", "o");
    if (!etatDe("congelation") && p.congele) poserEtat("congelation", "o");
  }
  function synchroniserGestes() {
    if (initialise && cadre && numero === dossier) cadre.contentWindow.appliquerGestesBordeaux(gestes());
  }
  function collecterLecture() {
    if (initialise && cadre?.contentWindow?.dossier === dossier) {
      synchroniserGestes();
      const doc = cadre.contentWindow.exporterLectureNeuropathologique();
      const g = doc.grille;
      const utile = g.kcl || g.stade || g.cote || g.libre.trim() ||
        (doc.terme_sa != null && doc.terme_sa !== terme()) ||
        g.blocs.length || [g.signes, g.prelev, g.retention, g.variantes, g.techniques, g.foeto, g.groupes,
          g.negatifs, g.etendue]
          .some(o => Object.keys(o).length) || g.mesure.def || g.mesure.opt ||
        Object.values(g.mesure.v).some(n => n != null);
      lecture = utile ? doc : null;
    }
    return lecture;
  }
  function deconnecter() {
    cadre?.remove();
    cadre = null;
    numero = null;
    initialise = false;
  }
  function afficherOnglet() {
    commun.hidden = !macroscopique();
    macroscopie.hidden = !macroscopique() || etat()?.mode !== "anormal";
    navigation.querySelectorAll("button").forEach(b =>
      b.setAttribute("aria-pressed", String(b.dataset.page === page)));
    afficherLimites();
  }
  function monter() {
    deconnecter();
    afficherOnglet();
    if (!dossier || espace.inert) return;
    numero = dossier;
    cadre = document.createElement("iframe");
    cadre.id = fiche().id;
    cadre.title = fiche().titre;
    cadre.setAttribute("sandbox", "allow-scripts allow-same-origin allow-downloads");
    cadre.srcdoc = source.replace("<html lang=\"fr\">",
      '<html lang="fr" data-volet-neuro="' + (macroscopique() ? "macro" : "micro") + '">');
    lectureCadre.append(cadre);
  }

  for (const carte of fiches) {
    const bouton = document.createElement("button");
    bouton.type = "button";
    bouton.className = "btn";
    bouton.dataset.page = carte.examen;
    bouton.textContent = carte.examen === "fixation" ? "Macroscopie après fixation" : "Microscopie et moelle épinière";
    bouton.onclick = () => {
      if (page === carte.examen) return;
      collecterLecture();
      page = carte.examen;
      monter();
      enregistrer();
    };
    navigation.append(bouton);
  }

  window.addEventListener("message", e => {
    if (!cadre || e.source !== cadre.contentWindow || e.origin !== location.origin ||
        numero !== dossier || e.data?.module !== "grille_cerveau_moelle") return;
    if (e.data.type === "grille:prete") {
      const fenetre = cadre.contentWindow;
      fenetre.postMessage({ type:"grille:init", dossier, operateur:$("operateur").value, terme_sa:terme(),
        saisie:lecture, gestes:gestes(), fiche:fiche(), etat:etat() }, location.origin);
      initialise = true;
    } else if (e.data.type === "bordeaux:etat") {
      const doc = e.data.etat;
      if (doc.id !== fiche().id) return;
      choix.set(doc.id, doc);
      afficherOnglet();
      enregistrer();
    } else if (e.data.type === "bordeaux:hauteur") {
      cadre.style.height = Math.max(100, Math.ceil(e.data.hauteur)) + "px";
    } else if (e.data.type === "grille:saisie" && e.data.saisie?.dossier === dossier) {
      collecterLecture();
      enregistrer();
    }
  });
  document.addEventListener("click", e => {
    if (e.target.closest("#it_preleve, #it_congelation")) synchroniserGestes();
    if (e.target.closest("#parcours-neuropathologie")) afficherLimites();
  });
  function consulterArchive() {
    relecture.hidden = true;
    archive.textContent = "";
    const cas = dossier;
    if (!cas) return;
    fetch("/api/saisie/" + encodeURIComponent(cas) + "/grille_cerveau_moelle")
      .then(r => r.ok ? r.json() : null)
      .then(doc => {
        if (!doc || cas !== dossier) return;
        archive.textContent = doc.compte_rendu || JSON.stringify(doc.grille || doc, null, 2);
        relecture.hidden = false;
      }).catch(() => {});
  }

  return {
    collecter: collecterLecture,
    appliquer(doc) {
      deconnecter();
      lecture = doc?.lecture_encephale || null;
      appliquerGestesHistoriques();
      consulterArchive();
    },
    parcours: {
      collecter: () => fiches.flatMap(f => choix.has(f.id) ? [choix.get(f.id)] : []),
      appliquer(lignes = []) {
        choix = new Map(lignes.map(l => [l.id, l]));
        monter();
      },
      ouvrir(ok) {
        espace.inert = !ok;
        if (!ok) deconnecter();
        afficherOnglet();
      },
    },
  };
}
