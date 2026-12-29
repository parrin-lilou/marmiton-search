// Étape 6 : l'ACTION de la page (JavaScript).
// Le principe : on demande à l'API, on reçoit du JSON, on fabrique les cartes ET les filtres.
// L'API est décrite dans docs/contrats.md.
// 6a : recherche, cartes, pages.  6b : filtres à gauche et tri.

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
    const donnees = await reponse.json();       // { total, page, taille, resultats, filtres, depuis_cache }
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
  // « Pertinence » seulement quand on a tapé un mot : sans mot, toutes les recettes sont aussi pertinentes
  tri.options[0].disabled = !recherche.q;
  tri.options[0].textContent = recherche.q ? "Pertinence" : "Pertinence (tape d'abord un mot)";
  tri.value = triEffectif();

  const texte = recherche.q ? ` pour « ${recherche.q} »` : "";
  document.getElementById("resume").textContent =
    `${donnees.total} recette${donnees.total > 1 ? "s" : ""}${texte}`;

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
  const carte = document.createElement("article");
  carte.className = "carte";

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
  } else {
    ligne1.append("Pas encore d'avis");   // recette récente : personne ne l'a encore notée
  }
  if (recette.temps_total !== null) ligne1.append(`  ·  ⏱ ${duree(recette.temps_total)}`);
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

chercher();                               // à l'ouverture : toutes les recettes, mieux notées d'abord
