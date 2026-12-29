// Étape 6 : l'ACTION de la page (JavaScript).
// Le principe : on demande à l'API, on reçoit du JSON, on fabrique les cartes ET les filtres.
// L'API est décrite dans docs/contrats.md.
// 6a : recherche, cartes, pages.  6b : filtres à gauche et tri.  6c : fiche d'une recette.

// La page tourne dans le NAVIGATEUR de l'utilisateur, hors de Docker : on appelle donc l'API par
// la même adresse que la page (localhost sur ton Mac), port 8000. Pas "api:8000", qui n'existe que dans Docker.
const API = `${window.location.protocol}//${window.location.hostname}:8000`;
const TAILLE = 12;            // recettes par page : 4 lignes de 3

// Les 4 filtres « à cocher », ceux dont l'API renvoie les compteurs
const FILTRES = ["categorie", "type_plat", "difficulte", "cout"];
// Pour difficulté et coût, un ordre logique est plus clair que l'ordre des compteurs
const ORDRE = {
  difficulte: ["Très facile", "Facile", "Moyenne", "Difficile"],
  cout: ["Bon marché", "Moyen", "Assez cher"],
};

// LA FICHE DE RECHERCHE : tout ce que l'utilisateur a choisi. Chaque clic la modifie,
// puis on l'envoie entière à l'API.
function rechercheVide(q = "") {
  return {
    q, page: 1,
    tri: "",                    // "" = tri par défaut (voir triEffectif)
    categorie: [], type_plat: [], difficulte: [], cout: [],   // plusieurs valeurs = OU
    note_min: "", temps_max: "",
  };
}
let recherche = rechercheVide();

// Sans texte, « Pertinence » ne veut rien dire : on trie alors par note
function triEffectif() {
  if (!recherche.tri || (recherche.tri === "pertinence" && !recherche.q)) {
    return recherche.q ? "pertinence" : "note_desc";
  }
  return recherche.tri;
}

// ------------------------------------------------------------------ 1. demander à l'API
async function chercher() {
  // La fiche devient l'adresse : ?q=courgette&difficulte=Facile&difficulte=Très facile&tri=...
  const parametres = new URLSearchParams({ q: recherche.q, page: recherche.page, taille: TAILLE, tri: triEffectif() });
  for (const filtre of FILTRES) {
    for (const valeur of recherche[filtre]) parametres.append(filtre, valeur);   // répétable
  }
  if (recherche.note_min) parametres.set("note_min", recherche.note_min);
  if (recherche.temps_max) parametres.set("temps_max", recherche.temps_max);

  try {
    const reponse = await fetch(`${API}/recherche?${parametres}`);
    if (!reponse.ok) throw new Error(`L'API a répondu ${reponse.status}`);
    const donnees = await reponse.json();       // { total, page, taille, resultats, filtres, depuis_cache, approximatif }
    afficher(donnees);
  } catch (erreur) {
    console.error(erreur);
    document.getElementById("resume").textContent = "";
    afficherMessage("Le serveur ne répond pas. Vérifie que l'API est lancée, puis réessaie dans un instant.");
  }
}

// ------------------------------------------------------------------ 2. afficher la réponse
function afficher(donnees) {
  // Les filtres sont redessinés à CHAQUE réponse : leurs compteurs changent avec la recherche
  afficherFiltres(donnees.filtres);
  const tri = document.getElementById("tri");
  tri.options[0].disabled = !recherche.q;       // « Pertinence » seulement quand on a tapé un mot
  tri.value = triEffectif();

  const texte = recherche.q ? ` pour « ${recherche.q} »` : "";
  const nombre = `${donnees.total} recette${donnees.total > 1 ? "s" : ""}`;
  document.getElementById("resume").textContent = donnees.approximatif
    // Étape 7 : un mot n'existait dans aucune recette, l'API a cherché les mots proches
    ? `Aucune recette avec « ${recherche.q} ». Voici les plus proches : ${nombre}`
    : `${nombre}${texte}`;

  if (donnees.total === 0) {
    document.getElementById("resume").textContent = "";     // le message ci-dessous suffit
    afficherMessage(filtresActifs()
      ? "Aucune recette ne correspond à tous ces choix. Essaie d'enlever un filtre."
      : `Aucune recette trouvée pour « ${recherche.q} ». Essaie un autre mot.`);
    return;
  }
  document.getElementById("message").hidden = true;
  document.getElementById("cartes").replaceChildren(...donnees.resultats.map(fabriquerCarte));
  afficherPages(donnees.total);
}

function afficherMessage(texte) {
  const message = document.getElementById("message");
  message.textContent = texte;
  message.hidden = false;
  document.getElementById("cartes").replaceChildren();
  document.getElementById("pages").replaceChildren();
}

// ------------------------------------------------------------------ 3. une carte = une recette
function fabriquerCarte(recette) {
  // La carte est un LIEN vers « #recette/22983 » : cliquer change l'adresse, et la partie 7 ouvre la fiche
  const carte = document.createElement("a");
  carte.className = "carte";
  carte.href = `#recette/${encodeURIComponent(recette.id)}`;

  // La photo (ou un rectangle gris si Marmiton n'en donnait pas)
  if (recette.image) {
    const image = document.createElement("img");
    image.src = recette.image;
    image.alt = recette.titre;
    image.loading = "lazy";               // ne charge la photo que quand on s'en approche
    // Si la photo ne se charge pas (lien cassé, pas d'Internet) : le rectangle gris à la place
    image.addEventListener("error", () => image.replaceWith(element("div", "", "sans-photo")));
    carte.append(image);
  } else {
    carte.append(element("div", "", "sans-photo"));
  }

  const texte = element("div", "", "carte-texte");
  texte.append(element("h2", recette.titre));

  // Ligne 1 : la note et le temps. Ligne 2 : la difficulté (comme sur la maquette)
  const ligne1 = element("p", "", "ligne");
  if (recette.note !== null) {
    ligne1.append(element("span", "★ ", "etoile"), `${virgule(recette.note)} (${recette.nb_avis} avis)`);
  }
  if (recette.temps_total !== null) {
    ligne1.append(`${recette.note !== null ? "  ·  " : ""}⏱ ${duree(recette.temps_total)}`);
  }
  texte.append(ligne1);
  if (recette.difficulte) texte.append(element("p", recette.difficulte, "ligne"));

  carte.append(texte);
  return carte;
}

// Crée une balise avec son texte. textContent (et jamais innerHTML) : un titre de recette
// contenant du code HTML s'affiche comme du texte, il ne peut pas s'exécuter dans la page.
function element(balise, texte, classe) {
  const el = document.createElement(balise);
  el.textContent = texte;
  if (classe) el.className = classe;
  return el;
}

function virgule(nombre) { return String(nombre).replace(".", ","); }      // 4.7 -> 4,7

function duree(minutes) {                                                  // 70 -> 1 h 10
  if (minutes < 60) return `${minutes} min`;
  const heures = Math.floor(minutes / 60), reste = minutes % 60;
  return reste ? `${heures} h ${String(reste).padStart(2, "0")}` : `${heures} h`;
}

// ------------------------------------------------------------------ 4. les boutons de page
function afficherPages(total) {
  const nbPages = Math.ceil(total / TAILLE);     // 57 recettes / 12 = 4,75 -> 5 pages
  const zone = document.getElementById("pages");
  zone.replaceChildren();
  if (nbPages <= 1) return;

  const bouton = (texte, page, actif = false) => {
    const b = element("button", texte);
    b.disabled = page < 1 || page > nbPages;
    if (actif) b.className = "active";
    b.addEventListener("click", () => allerPage(page));
    return b;
  };

  zone.append(bouton("‹ Précédent", recherche.page - 1));
  // Toujours la 1re et la dernière page, plus 2 pages de chaque côté de la page actuelle.
  // Des « … » remplacent les numéros sautés :  1 … 4 5 [6] 7 8 … 112
  let precedent = 0;
  for (const p of numerosAfficher(recherche.page, nbPages)) {
    if (p > precedent + 1) zone.append(element("span", "…", "points"));
    zone.append(bouton(String(p), p, p === recherche.page));
    precedent = p;
  }
  zone.append(bouton("Suivant ›", recherche.page + 1));
}

function numerosAfficher(actuelle, nbPages) {
  const numeros = [];
  for (let p = 1; p <= nbPages; p++) {
    if (p === 1 || p === nbPages || Math.abs(p - actuelle) <= 2) numeros.push(p);
  }
  return numeros;
}

function allerPage(page) {
  recherche.page = page;
  chercher();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

// ------------------------------------------------------------------ 5. les filtres (étape 6b)
function afficherFiltres(compteurs) {
  for (const filtre of ["categorie", "difficulte", "cout"]) {
    afficherCases(filtre, compteurs[filtre]);
  }
  afficherTypesDePlat(compteurs.type_plat);
  document.getElementById("effacer").hidden = !filtresActifs();
}

// Les valeurs à montrer : celles que l'API a comptées (jamais de 0), PLUS celles qui sont cochées.
// Une case cochée doit rester visible, même si plus aucune recette ne lui correspond (sinon on ne
// pourrait plus la décocher). C'est la « précision » notée dans docs/contrats.md.
function valeursAMontrer(filtre, compteurs) {
  const valeurs = Object.keys(compteurs);       // déjà de la plus fréquente à la moins fréquente
  for (const cochee of recherche[filtre]) {
    if (!valeurs.includes(cochee)) valeurs.push(cochee);
  }
  const ordre = ORDRE[filtre];
  if (ordre) {
    const rang = (v) => (ordre.includes(v) ? ordre.indexOf(v) : ordre.length);
    valeurs.sort((a, b) => rang(a) - rang(b));
  }
  return valeurs;
}

// Catégorie, difficulté, coût : une case à cocher par valeur, avec son compteur
function afficherCases(filtre, compteurs) {
  const zone = document.getElementById(`filtre-${filtre}`);
  const valeurs = valeursAMontrer(filtre, compteurs);
  if (valeurs.length === 0) {
    zone.replaceChildren(element("p", "Aucun choix pour cette recherche", "vide"));
    return;
  }
  zone.replaceChildren(...valeurs.map((valeur) => {
    const caseACocher = document.createElement("input");
    caseACocher.type = "checkbox";
    caseACocher.checked = recherche[filtre].includes(valeur);
    caseACocher.addEventListener("change", () => basculer(filtre, valeur));
    const label = document.createElement("label");
    label.append(caseACocher, valeur, element("span", String(compteurs[valeur] ?? 0), "compteur"));
    return label;
  }));
}

// Type de plat : il y en a des centaines, donc une liste déroulante.
// Chaque type choisi devient une pastille ; le × l'enlève.
function afficherTypesDePlat(compteurs) {
  const zone = document.getElementById("filtre-type_plat");
  const pastilles = element("div", "", "pastilles");
  for (const type of recherche.type_plat) {
    const croix = element("button", "×");
    croix.type = "button";
    croix.title = `Enlever « ${type} »`;
    croix.addEventListener("click", () => basculer("type_plat", type));
    const pastille = element("span", type, "pastille");
    pastille.append(croix);
    pastilles.append(pastille);
  }

  const liste = document.createElement("select");
  liste.append(new Option("Choisir un type de plat…", ""));
  for (const [type, nombre] of Object.entries(compteurs)) {
    if (!recherche.type_plat.includes(type)) liste.append(new Option(`${type} (${nombre})`, type));
  }
  liste.disabled = liste.options.length === 1;
  liste.addEventListener("change", () => basculer("type_plat", liste.value));
  zone.replaceChildren(pastilles, liste);
}

// Cocher ou décocher une valeur, puis relancer la recherche depuis la page 1
function basculer(filtre, valeur) {
  const valeurs = recherche[filtre];
  recherche[filtre] = valeurs.includes(valeur) ? valeurs.filter((v) => v !== valeur) : [...valeurs, valeur];
  relancer();
}

function filtresActifs() {
  return FILTRES.some((f) => recherche[f].length > 0) || recherche.note_min || recherche.temps_max;
}

function relancer() {
  recherche.page = 1;           // de nouveaux filtres = de nouveaux résultats : on repart de la page 1
  positionDansLaListe = 0;
  // Une recherche tapée pendant qu'une fiche est ouverte : on revient à la liste
  if (window.location.hash.startsWith("#recette/")) window.location.hash = "";
  chercher();
}

// ------------------------------------------------------------------ 6. au démarrage
// La barre de recherche : un nouveau texte garde les filtres et le tri choisis
document.getElementById("formulaire").addEventListener("submit", (evenement) => {
  evenement.preventDefault();             // sinon le navigateur rechargerait toute la page
  recherche.q = document.getElementById("q").value.trim();
  relancer();
});

// La petite croix dans la barre (ou tout effacer au clavier) : on revient à « toutes les recettes ».
// L'événement "input" se déclenche à chaque changement du texte ; on ne relance que s'il devient vide.
document.getElementById("q").addEventListener("input", (evenement) => {
  if (evenement.target.value.trim() === "" && recherche.q !== "") {
    recherche.q = "";
    relancer();
  }
});

// Le menu de tri
document.getElementById("tri").addEventListener("change", (evenement) => {
  recherche.tri = evenement.target.value;
  relancer();
});

// Note minimum et temps maximum : des boutons ronds, écrits dans index.html
for (const nom of ["note_min", "temps_max"]) {
  for (const bouton of document.querySelectorAll(`input[name="${nom}"]`)) {
    bouton.addEventListener("change", () => { recherche[nom] = bouton.value; relancer(); });
  }
}

// « Tout effacer » : remet les filtres à zéro, mais garde le texte tapé
document.getElementById("effacer").addEventListener("click", () => {
  recherche = rechercheVide(recherche.q);
  for (const bouton of document.querySelectorAll('input[value=""]')) bouton.checked = true;
  chercher();
});

// ------------------------------------------------------------------ 7. la fiche d'une recette (étapes 6c et 6d)
// L'adresse dit ce qu'il faut montrer :  localhost:8080/#recette/22983  -> la fiche ;  sinon -> la liste.
// Comme ça, le bouton « Précédent » du navigateur marche, et on peut copier le lien d'une recette.
const FAUSSE_DATE = "2006-10-23";   // date de la migration du site Marmiton, pas la vraie date de publication
let positionDansLaListe = 0;        // pour retrouver l'endroit où on était dans la liste
let ficheAffichee = null;           // l'id de la fiche à l'écran (pour ne pas mélanger les réponses)
// « Profondeur » d'une fiche = combien de fiches on a ouvertes depuis la liste (1 = ouverte depuis la liste,
// 2 = une recette similaire de celle-ci…). Elle est rangée dans l'historique du navigateur (history.state),
// pour que « Retour aux résultats » sache de combien de pas reculer. 0 = fiche ouverte par un lien copié.
function profondeur() {
  return (history.state && history.state.profondeur) || 0;
}

function suivreAdresse() {
  const morceaux = window.location.hash.match(/^#recette\/(.+)$/);
  if (morceaux) {
    ouvrirFiche(decodeURIComponent(morceaux[1]));
  } else {
    montrerListe();
  }
}

function montrerListe() {
  document.getElementById("fiche").hidden = true;
  document.getElementById("liste").hidden = false;
  window.scrollTo(0, positionDansLaListe);
}

async function ouvrirFiche(id) {
  ficheAffichee = id;
  if (!document.getElementById("liste").hidden) positionDansLaListe = window.scrollY;
  const fiche = document.getElementById("fiche");
  document.getElementById("liste").hidden = true;
  fiche.hidden = false;
  fiche.replaceChildren(boutonRetour(), element("p", "Chargement…", "message"));
  window.scrollTo(0, 0);

  try {
    // L'AUTRE adresse de l'API : la recette complète (ingrédients, étapes, auteur…)
    const reponse = await fetch(`${API}/recettes/${encodeURIComponent(id)}`);
    if (reponse.status === 404) {
      fiche.replaceChildren(boutonRetour(), element("p", "Cette recette n'existe pas (ou plus).", "message"));
      return;
    }
    if (!reponse.ok) throw new Error(`L'API a répondu ${reponse.status}`);
    fiche.replaceChildren(boutonRetour(), fabriquerFiche(await reponse.json()));
    chargerSimilaires(id);                  // APRÈS la fiche : elle n'attend pas les similaires
  } catch (erreur) {
    console.error(erreur);
    fiche.replaceChildren(boutonRetour(), element("p", "Le serveur ne répond pas. Réessaie dans un instant.", "message"));
  }
}

function boutonRetour() {
  const bouton = element("button", "← Retour aux résultats", "retour");
  bouton.type = "button";
  bouton.addEventListener("click", () => {
    if (profondeur() > 0) {
      history.go(-profondeur());            // recule d'autant de fiches qu'on en a ouvert : retour à la liste
    } else {
      window.location.hash = "";            // fiche ouverte par un lien copié : on va à la liste
    }
  });
  return bouton;
}

function fabriquerFiche(r) {
  const corps = element("div", "", "fiche-corps");
  if (r.image) {
    const photo = document.createElement("img");
    photo.src = r.image;
    photo.alt = r.titre;
    photo.className = "fiche-photo";
    photo.addEventListener("error", () => photo.remove());
    corps.append(photo);
  }

  const texte = element("div", "", "fiche-texte");
  texte.append(element("p", [r.categorie, r.type_plat].filter(Boolean).join(" · "), "fiche-categorie"));
  texte.append(element("h1", r.titre));

  // La ligne d'infos : chaque info n'est affichée que si on la connaît
  const infos = element("div", "", "infos");
  const info = (fort, suite = "", avant = "") => {
    const span = element("span", "");
    span.append(avant, element("strong", fort), suite);
    infos.append(span);
  };
  if (r.temps_total !== null) info(duree(r.temps_total), " au total");
  if (r.portions !== null) info(String(r.portions), r.portions > 1 ? " personnes" : " personne");
  if (r.note !== null) info(`★ ${virgule(r.note)}`, ` (${r.nb_avis} avis)`);
  if (r.difficulte) info(r.difficulte, "", "Difficulté : ");
  if (r.cout) info(r.cout, "", "Coût : ");
  // La date, sauf la fausse date de migration (857 recettes sur 1 336 l'ont)
  if (r.date_publication && !r.date_publication.startsWith(FAUSSE_DATE)) {
    info(r.date_publication.slice(0, 10).split("-").reverse().join("/"), " (publication)");   // 2015-05-20 -> 20/05/2015
  }
  texte.append(infos);

  // Ingrédients à gauche, étapes à droite
  const liste = (balise, lignes) => {
    const l = document.createElement(balise);
    l.append(...lignes.map((ligne) => element("li", ligne)));
    return l;
  };
  const ingredients = element("section", "");
  ingredients.append(element("h2", "Ingrédients"), liste("ul", r.ingredients));
  const etapes = element("section", "");
  etapes.append(element("h2", "Préparation"), liste("ol", r.etapes));      // ol = liste numérotée
  const colonnes = element("div", "", "colonnes");
  colonnes.append(ingredients, etapes);
  texte.append(colonnes);


  // En bas : l'auteur, et le lien vers la vraie page Marmiton (ouverte dans un nouvel onglet)
  const pied = element("div", "", "fiche-pied");
  const auteur = element("span", "Recette proposée par ");
  auteur.append(element("strong", r.auteur || "Anonyme"));
  const lien = element("a", "Voir la recette sur Marmiton ↗");
  lien.href = r.url;
  lien.target = "_blank";
  lien.rel = "noopener";
  pied.append(auteur, lien);
  texte.append(pied);

  corps.append(texte);
  return corps;
}

// ------------------------------------------------------------------ 8. les recettes similaires (étape 6d)
// La 3e adresse de l'API (étape 7 de Camille) : les recettes qui ressemblent, au format des cartes.
async function chargerSimilaires(id) {
  try {
    const reponse = await fetch(`${API}/recettes/${encodeURIComponent(id)}/similaires?taille=4`);
    if (!reponse.ok) return;                // pas de similaires : la fiche reste telle quelle
    const { resultats } = await reponse.json();
    // Vide, ou l'utilisateur a déjà ouvert une autre fiche entre-temps : on n'affiche rien
    if (!resultats.length || ficheAffichee !== id) return;

    const bloc = element("section", "", "similaires");
    const cartes = element("div", "", "cartes");
    for (const recette of resultats) {
      const carte = fabriquerCarte(recette);
      carte.addEventListener("click", (evenement) => {
        evenement.preventDefault();         // on change l'adresse nous-mêmes, pour noter la profondeur
        const suivante = profondeur() > 0 ? profondeur() + 1 : 0;
        history.pushState({ profondeur: suivante }, "", carte.getAttribute("href"));
        suivreAdresse();                    // pushState ne déclenche pas « hashchange » : on ouvre à la main
      });
      cartes.append(carte);
    }
    bloc.append(element("h2", "Recettes similaires"), cartes);
    document.getElementById("fiche").append(bloc);
  } catch (erreur) {
    console.error(erreur);                  // les similaires sont un bonus : une erreur ne gêne pas la fiche
  }
}

// Chaque fois que l'adresse change (clic sur une carte de la liste, « Précédent »…)
window.addEventListener("hashchange", (evenement) => {
  // Une fiche qu'on vient d'ouvrir depuis la LISTE n'a pas encore de profondeur : c'est la 1re
  const depuisLaListe = !new URL(evenement.oldURL).hash.startsWith("#recette/");
  if (window.location.hash.startsWith("#recette/") && !history.state && depuisLaListe) {
    history.replaceState({ profondeur: 1 }, "");
  }
  suivreAdresse();
});

chercher();                               // à l'ouverture : toutes les recettes, mieux notées d'abord
suivreAdresse();                          // et si l'adresse contient déjà #recette/…, on ouvre la fiche
