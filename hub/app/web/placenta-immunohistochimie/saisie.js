// SPDX-License-Identifier: CC-BY-NC-SA-4.0
(() => {
  "use strict";

  let chargement;
  function referentiel() {
    chargement ??= fetch("/placenta-immunohistochimie/referentiel.json", {cache: "no-cache"})
      .then(reponse => {
        if (!reponse.ok) throw new Error("Référentiel indisponible");
        return reponse.json();
      }).catch(erreur => {
        chargement = undefined;
        throw erreur;
      });
    return chargement;
  }

  function element(balise, texte = "", classe = "") {
    const noeud = document.createElement(balise);
    noeud.textContent = texte;
    if (classe) noeud.className = classe;
    return noeud;
  }

  function bouton(texte, classe) {
    const entree = element("button", texte, classe);
    entree.type = "button";
    return entree;
  }

  function afficher(parent, prefixe, donnees, enregistrer) {
    const etude = element("div", "", "ihc-placenta");
    etude.id = prefixe;
    const titre = element("h4", "Étude immunohistochimique", "sousTitre");
    titre.id = prefixe + "_titre";
    etude.setAttribute("role", "region");
    etude.setAttribute("aria-labelledby", titre.id);
    parent.append(etude);
    etude.append(titre);
    const etat = element("p", "Chargement du référentiel…", "hint");
    etat.setAttribute("role", "status");
    etude.append(etat);
    referentiel().then(catalogue => {
      etat.remove();
      rendreFormulaire(etude, prefixe, catalogue, donnees, enregistrer);
    }).catch(() => {
      etat.textContent = "Le référentiel des anticorps est indisponible.";
      const reessayer = bouton("Réessayer", "btn ghost mini");
      reessayer.addEventListener("click", () => {
        etude.remove();
        afficher(parent, prefixe, donnees, enregistrer);
      });
      etude.append(reessayer);
    });
  }

  function rendreFormulaire(etude, prefixe, catalogue, donnees, enregistrer) {
    const contextes = new Set(Array.isArray(donnees?.contextes) ? donnees.contextes : []);
    const archives = Array.isArray(donnees?.anticorps) ? donnees.anticorps : [];
    const anticorps = new Map(archives.filter(item => typeof item?.id === "string" && typeof item.nom === "string")
      .map(item => [item.id, {...item}]));
    const autre = element("input");
    autre.type = "text";
    autre.value = donnees?.contexte_autre ?? "";

    function sauvegarder() {
      const saisie = {};
      if (contextes.size) saisie.contextes = [...contextes];
      if (contextes.has("autre") && autre.value.trim()) saisie.contexte_autre = autre.value;
      if (anticorps.size) saisie.anticorps = [...anticorps.values()].map(ligne => ({...ligne}));
      enregistrer(Object.keys(saisie).length ? saisie : null);
    }

    const contexte = element("fieldset", "", "field large");
    contexte.append(element("legend", "Contexte de l’étude"));
    const choix = element("div", "", "chips");
    const saisieAutre = element("label", "Précision du contexte", "ihc-autre");
    saisieAutre.append(autre);
    saisieAutre.hidden = !contextes.has("autre");
    autre.addEventListener("input", sauvegarder);
    for (const [id, nom] of Object.entries(catalogue.contextes)) {
      const etiquette = element("label", "", "chip");
      const entree = element("input");
      entree.type = "checkbox";
      entree.checked = contextes.has(id);
      etiquette.classList.toggle("on", entree.checked);
      entree.addEventListener("change", () => {
        etiquette.classList.toggle("on", entree.checked);
        if (entree.checked) contextes.add(id);
        else contextes.delete(id);
        saisieAutre.hidden = !contextes.has("autre");
        sauvegarder();
      });
      etiquette.append(entree, element("span", nom));
      choix.append(etiquette);
    }
    contexte.append(choix, saisieAutre);
    etude.append(contexte);

    const menu = element("details", "", "ihc-menu");
    const ouvrir = element("summary", "Ajouter un anticorps", "btn ghost");
    const recherche = element("input");
    recherche.type = "search";
    recherche.placeholder = "Rechercher un anticorps";
    recherche.setAttribute("aria-label", recherche.placeholder);
    const suggestions = element("div", "", "ihc-suggestions");
    const panneau = element("div", "", "ihc-menu-panneau");
    panneau.append(recherche, suggestions);
    menu.append(ouvrir, panneau);
    etude.append(menu);

    const resultats = element("div", "", "ihc-resultats");
    const entete = element("div", "", "ihc-ligne ihc-entete");
    entete.setAttribute("aria-hidden", "true");
    entete.append(element("span", "Anticorps"), element("span", "Positif (+)", "ihc-resultat-long"),
      element("span", "Négatif (−)", "ihc-resultat-long"), element("span", "Précisions"));
    resultats.append(entete);
    resultats.hidden = !anticorps.size;
    etude.append(resultats);

    function filtrer() {
      const terme = recherche.value.trim().toLowerCase();
      suggestions.replaceChildren();
      for (const item of catalogue.anticorps) {
        if (anticorps.has(item.id) || !item.nom.toLowerCase().includes(terme)) continue;
        const option = bouton(item.nom, "btn ghost");
        option.addEventListener("click", () => {
          const ligne = {id: item.id, nom: item.nom};
          anticorps.set(item.id, ligne);
          ajouterLigne(ligne);
          resultats.hidden = false;
          menu.open = false;
          ouvrir.focus();
          sauvegarder();
        });
        suggestions.append(option);
      }
      if (!suggestions.childElementCount) suggestions.append(element("p", "Aucun anticorps disponible.", "hint"));
    }

    function ajouterLigne(valeurs) {
      const ligne = element("div", "", "ihc-ligne");
      ligne.id = prefixe + "_anticorps_" + valeurs.id;
      const nom = element("strong", valeurs.nom);
      const choixResultats = new Map();
      for (const [resultat, symbole, libelle] of [["positif", "+", "Positif"], ["negatif", "−", "Négatif"]]) {
        const etiquette = element("label", "", "ihc-signe");
        const entree = element("input");
        entree.type = "checkbox";
        entree.setAttribute("aria-label", valeurs.nom + " " + libelle.toLowerCase());
        entree.checked = valeurs.resultat === resultat;
        choixResultats.set(resultat, entree);
        entree.addEventListener("change", () => {
          if (entree.checked) valeurs.resultat = resultat;
          else delete valeurs.resultat;
          for (const [code, caseResultat] of choixResultats) caseResultat.checked = valeurs.resultat === code;
          sauvegarder();
        });
        const signe = element("span", symbole);
        signe.setAttribute("aria-hidden", "true");
        etiquette.append(entree, signe);
        ligne.append(etiquette);
      }

      const precisions = element("textarea");
      precisions.rows = 1;
      precisions.setAttribute("aria-label", "Précisions — " + valeurs.nom);
      precisions.value = valeurs.precisions ?? "";
      precisions.addEventListener("input", () => {
        if (precisions.value.trim()) valeurs.precisions = precisions.value;
        else delete valeurs.precisions;
        sauvegarder();
      });
      const retirer = bouton("Retirer", "btn ghost mini");
      retirer.setAttribute("aria-label", "Retirer " + valeurs.nom);
      retirer.addEventListener("click", () => {
        anticorps.delete(valeurs.id);
        ligne.remove();
        resultats.hidden = !anticorps.size;
        filtrer();
        (menu.open ? recherche : ouvrir).focus();
        sauvegarder();
      });
      ligne.prepend(nom);
      ligne.append(precisions, retirer);
      resultats.append(ligne);
    }

    recherche.addEventListener("input", filtrer);
    recherche.addEventListener("keydown", event => {
      if (event.key !== "Enter") return;
      const options = [...suggestions.querySelectorAll("button")];
      const terme = recherche.value.trim().toLowerCase();
      const choixExact = options.find(option => option.textContent.toLowerCase() === terme);
      (choixExact ?? (options.length === 1 ? options[0] : null))?.click();
    });
    menu.addEventListener("toggle", () => {
      if (!menu.open) return;
      recherche.value = "";
      filtrer();
      recherche.focus();
    });
    menu.addEventListener("keydown", event => {
      if (event.key === "Escape" && menu.open) {
        menu.open = false;
        ouvrir.focus();
      }
    });
    for (const ligne of anticorps.values()) ajouterLigne(ligne);
  }

  window.PlacentaImmunohistochimie = {afficher};
})();
