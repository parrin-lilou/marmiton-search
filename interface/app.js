// Étape 6a : l'ACTION de la page (JavaScript).
// Le principe : on demande à l'API, on reçoit du JSON, on fabrique les cartes.
// L'API est décrite dans docs/contrats.md.

// La page tourne dans le NAVIGATEUR de l'utilisateur, hors de Docker : on appelle donc l'API par
// la même adresse que la page (localhost sur ton Mac), port 8000. Pas "api:8000", qui n'existe que dans Docker.
const API = `${window.location.protocol}//${window.location.hostname}:8000`;
const TAILLE = 12;            // recettes par page : 4 lignes de 3

// Ce que l'utilisateur a demandé. Les filtres et le tri s'ajouteront à l'étape 6b.
let recherche = { q: "", page: 1 };

// ------------------------------------------------------------------ 1. demander à l'API
async function chercher() {
  const parametres = new URLSearchParams({ q: recherche.q, page: recherche.page, taille: TAILLE });
  // Sans texte : les mieux notées d'abord, pour que la page ne soit jamais vide à l'ouverture
  parametres.set("tri", recherche.q ? "pertinence" : "note_desc");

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
  const texte = recherche.q ? ` pour « ${recherche.q} »` : "";
  document.getElementById("resume").textContent =
    `${donnees.total} recette${donnees.total > 1 ? "s" : ""}${texte}`;

  if (donnees.total === 0) {
    document.getElementById("resume").textContent = "";     // le message ci-dessous suffit
    afficherMessage(`Aucune recette trouvée pour « ${recherche.q} ». Essaie un autre mot.`);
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

// ------------------------------------------------------------------ 5. au démarrage
document.getElementById("formulaire").addEventListener("submit", (evenement) => {
  evenement.preventDefault();             // sinon le navigateur rechargerait toute la page
  recherche = { q: document.getElementById("q").value.trim(), page: 1 };
  chercher();
});

chercher();                               // à l'ouverture : toutes les recettes, mieux notées d'abord
