// Saisie par organe. Le catalogue ne fournit jamais de réponse par défaut.
function parcoursBordeaux(catalogue) {
  const panel = document.createElement("section");
  panel.id = "parcours";
  panel.inert = true;
  panel.className = "off";
  panel.innerHTML = `<style>
#parcours .org{border-top:1px solid #cbd9d7;padding:12px 0}
#parcours .entete,#parcours .choix{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
#parcours .entete strong,#parcours .choix span{flex:1;min-width:145px}
#parcours button{padding:7px 12px;min-height:36px;color:#234a47;background:#fff;border:1px solid #96b4ae;border-radius:8px;cursor:pointer;font:inherit;font-size:14px}
#parcours button[aria-pressed=true]{background:#17665c;color:white;border-color:#17665c}
#parcours button.alerte[aria-pressed=true]{background:#8c4026;border-color:#8c4026}
#parcours .choix{line-height:1.45;margin:0;padding:8px 4px;border-bottom:1px solid #e6eceb;color:inherit;font-size:15px;letter-spacing:normal;text-transform:none}
#parcours input[type=checkbox]{width:19px;height:19px;flex-shrink:0;accent-color:#17665c}
#parcours h3{margin:18px 0 6px;font-size:15px;color:#225f59}
#parcours .lecture{border-left:3px solid #bdd6d0;padding:0 12px;margin:12px 0}
#parcours small{display:block;color:#546665;font:12px/1.5 system-ui}
#parcours .avis{color:#86401d}
#parcours textarea,#parcours input[type=search]{width:100%;margin-top:7px;padding:10px;border:1px solid #b6c8c3;border-radius:6px;background:white;color:#163f3d}
#parcours [hidden]{display:none!important}
#parcours .lecture label{white-space:normal}
#parcours .lecture input[type=number]{max-width:95px}
#parcours .anatomie{margin:12px 0;border:1px solid #bdcecd;border-radius:8px;padding:8px 12px}
#parcours .anatomie summary{cursor:pointer;color:#164e49;font-size:17px;font-weight:650;padding:7px 0}
#parcours .anatomie summary small{display:inline;margin-left:10px}
#parcours .fin{display:flex;justify-content:space-between;margin-top:8px}
</style><h2>Parcours par organe</h2>
<p class="note">Choisir un volet, puis sélectionner les constatations à restituer. Un volet seul ne produit aucun texte. « Absent » ne transmet aucun code positif.</p>`;
  const etapes = document.getElementById("etapes");
  const suite = document.createElement("h2");
  suite.textContent = "Saisies complémentaires et anciennes rubriques";
  (document.getElementById("normauxAutopsie")||etapes).before(panel,suite);
  const etats = new Map();
  function ajouter(parent,tag,texte,classe){
    const el = document.createElement(tag);
    if(texte) el.textContent = texte;
    if(classe) el.className = classe;
    parent.append(el);
    return el;
  }
  function bouton(parent,texte,action,actif,classe){
    const el = ajouter(parent,"button",texte,classe);
    el.type="button";
    if(actif!==undefined) el.setAttribute("aria-pressed",String(actif));
    el.onclick=action;
    return el;
  }
  function dessiner(){
    panel.querySelectorAll(".org").forEach(el=>el.remove());
    catalogue.forEach((fiche,index)=>{
      const org=ajouter(panel,"div","","org");
      org.id=fiche.id;
      const entete=ajouter(org,"div","","entete");
      ajouter(entete,"strong",fiche.titre);
      const compte=ajouter(entete,"small");
      let etat=etats.get(fiche.id);
      const notesRemplies=()=>Object.values(etat?.notes||{}).some(v=>v.trim());
      function maj(){
        const n = etat.items.length;
        compte.textContent=(n ? n+" sélection"+(n===1?"":"s") : "")+(etat.commentaire || notesRemplies() ? " · note" : "");
      }
      function sauver(){ maj(); enregistrer(); }
      function ouvrir(mode){
        if(mode==="anormal" && etat?.mode!==mode && typeof cochesTrame!=="undefined"){
          const anciens=fiche.normaux.filter(x=>cochesTrame.has(x.id));
          if(anciens.length){
            if(!confirm("Des phrases normales sont déjà cochées dans les rubriques complémentaires. Les décocher pour passer à Anormal ?")) return;
            anciens.forEach(x=>cochesTrame.delete(x.id));
            afficherTrameAutopsie();
          }
        }
        if(etat && etat.mode!==mode && (etat.items.length || etat.commentaire || notesRemplies()) &&
          !confirm("Changer de volet effacera les constatations et la note de cet organe dans cette saisie. Continuer ?")) return;
        if(!etat || etat.mode!==mode){
          etat={id:fiche.id,titre:fiche.titre,examen:fiche.examen,sections:fiche.sections||[],mode,items:[],commentaire:""};
          etats.set(fiche.id,etat);
          etat.replie=false;
        } else etat.replie=!etat.replie;
        afficher();
        sauver();
      }
      const normal=bouton(entete,"Normal",()=>ouvrir("normal"),false);
      const anormal=bouton(entete,"Anormal",()=>ouvrir("anormal"),false,"alerte");
      const corps=ajouter(org,"div","","lecture");
      function afficher(){
        corps.replaceChildren();
        const norm=etat?.mode==="normal";
        normal.setAttribute("aria-pressed",String(norm));
        anormal.setAttribute("aria-pressed",String(etat?.mode==="anormal"));
        corps.hidden=!etat || etat.replie;
        if(!etat){ compte.textContent="";return; }
        maj();
        if(corps.hidden) return;
        const liste=norm?fiche.normaux:fiche.signes;
        if(norm && fiche.avis) ajouter(corps,"p",fiche.avis,"avis");
        if(!norm && !liste.length) ajouter(corps,"p","Aucun item codé dédié retrouvé pour cet examen. Saisie libre à valider.","avis");
        if(!norm && liste.length && !liste.some(x=>x.codes.length)) ajouter(corps,"p","Items disponibles sans code associé.","note");
        let recherche;
        if(liste.length>10){
          recherche=ajouter(corps,"input");
          recherche.type="search";
          recherche.placeholder="Filtrer les constatations ou les codes";
          recherche.oninput=()=>{
            const filtre=recherche.value.toLowerCase().trim();
            for(const g of corps.querySelectorAll(".famille")){
              for(const ligne of g.querySelectorAll(".choix"))
                ligne.hidden=!(ligne.textContent+" "+g.dataset.titre).toLowerCase().includes(filtre);
              g.hidden=!g.querySelector(".choix:not([hidden])");
            }
          };
        }
        const anatomie = new Map();
        if(!norm && fiche.sections){
          for(const partie of fiche.sections){
            const details=ajouter(corps,"details","","anatomie");
            const titre=ajouter(details,"summary",partie);
            const compteur=ajouter(titre,"small");
            const zone=ajouter(details,"div");
            anatomie.set(partie,zone);
            const info=()=>{compteur.textContent=etat.items.filter(v=>v.section===partie).length+" sélection(s)"+(etat.notes?.[partie]?" · note":"");};
            info();
            details.addEventListener("click",()=>queueMicrotask(info));
            details.addEventListener("input",()=>queueMicrotask(info));
            details.open=true;
            if(!liste.some(x=>x.section===partie && !x.complement))
              ajouter(zone,"small","Aucun signe pathologique spécifique codé retrouvé pour cet examen.","avis");
            const libre=ajouter(details,"textarea");
            libre.rows=2;libre.placeholder=partie+" · saisie libre";
            libre.setAttribute("aria-label",libre.placeholder);
            libre.value=etat.notes?.[partie]||"";
            libre.oninput=()=>{etat.notes??={};etat.notes[partie]=libre.value;sauver();};
          }
        }
        const groupes=new Map();
        for(const x of liste){
          const cleGroupe=JSON.stringify([x.section,x.groupe]);
          if(!groupes.has(cleGroupe)){
            const g=ajouter(anatomie.get(x.section)||corps,"div","","famille");
            g.dataset.titre=[x.section,x.groupe].join(" ");
            if(x.groupe) ajouter(g,"h3",x.groupe);
            groupes.set(cleGroupe,g);
          }
          const simple=norm || x.complement;
          const ligne=ajouter(groupes.get(cleGroupe),simple?"label":"div","","choix");
          ligne.dataset.item=x.id;
          const valeur=()=>etat.items.find(v=>v.id===x.id);
          function saisir(presence,mesure=null){
            etat.items=etat.items.filter(v=>v.id!==x.id && !(presence && x.unique && v.unique===x.unique));
            if(presence) etat.items.push({...x,presence,mesure});
            sauver();
          }
          if(simple){
            const champ=ajouter(ligne,"input");
            champ.type=x.nombre?"number":"checkbox";
            if(x.nombre){
              champ.min=0;champ.step=x.step||1;if(x.max!=null) champ.max=x.max;champ.value=valeur()?.mesure??"";
              champ.oninput=()=>saisir(champ.value!==""?"present":null,champ.value);
            } else {
              champ.checked=!!valeur();
              if(x.unique) champ.dataset.unique=x.unique;
              champ.onchange=()=>{
                if(x.unique && champ.checked) for(const autre of corps.querySelectorAll("[data-unique]"))
                  if(autre!==champ && autre.dataset.unique===x.unique) autre.checked=false;
                saisir(champ.checked?"present":null);
              };
            }
            const lib=ajouter(ligne,"span",x.libelle);
            if(x.codes?.length) ajouter(lib,"small",x.codes.join(" · "));
          } else {
            const lib=ajouter(ligne,"span",x.libelle);
            if(x.synonymes) ajouter(lib,"small",x.synonymes.join(" · "));
            ajouter(lib,"small",[x.grossissement,...x.codes].filter(Boolean).join(" · "));
            for(const [cle,mot] of [["present","Présent"],["absent","Absent"]]){
              const b=bouton(ligne,mot,()=>{
                saisir(valeur()?.presence===cle?null:cle);
                for(const autre of ligne.querySelectorAll("button")) autre.setAttribute("aria-pressed",String(autre.dataset.etat===valeur()?.presence));
              },valeur()?.presence===cle);
              b.dataset.etat=cle;
              b.setAttribute("aria-label",mot+" · "+x.libelle);
            }
          }
        }
        const note=ajouter(corps,"textarea");
        note.rows=2; note.placeholder="Précisions pour le compte rendu";
        note.setAttribute("aria-label","Précisions · "+fiche.titre);
        note.value=etat.commentaire;
        note.oninput=()=>{ etat.commentaire=note.value; sauver(); };
        const fin=ajouter(corps,"div","","fin");
        bouton(fin,"Effacer ce volet",()=>{
          if((etat.items.length || etat.commentaire || notesRemplies()) && !confirm("Effacer la saisie de ce volet ?")) return;
          etats.delete(fiche.id);etat=null;afficher();enregistrer();
        });
        bouton(fin,"Terminer",()=>{
          etat.replie=true; afficher();
          (document.getElementById(catalogue[index+1]?.id)||org).scrollIntoView({block:"center"});
        });
      }
      afficher();
    });
  }
  dessiner();
  return {
    couvre(id,option){return catalogue.find(f=>f.id===id)?.normaux.some(x=>x.id===option);},
    ouvrir(ok){panel.inert=!ok;panel.classList.toggle("off",!ok);},
    appliquer(lignes=[]){
      etats.clear();
      for(const entree of lignes) etats.set(entree.id,{...structuredClone(entree),replie:true});
      dessiner();
    },
    collecter(){
      return catalogue.filter(f=>etats.has(f.id)).map(f=>{
        const {replie,...donnees}=etats.get(f.id);
        const ordre=(donnees.mode==="normal"?f.normaux:f.signes).map(x=>x.id);
        return {...donnees,items:donnees.items.slice().sort((a,b)=>ordre.indexOf(a.id)-ordre.indexOf(b.id))};
      });
    }
  };
}
