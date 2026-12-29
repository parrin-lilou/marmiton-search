# Étape 6a : la boîte de l'interface. nginx = un petit serveur web qui envoie nos 3 fichiers
# (index.html, style.css, app.js) au navigateur. Pas de Python ici : la page tourne dans le navigateur.
FROM nginx:1.27-alpine
COPY index.html style.css app.js /usr/share/nginx/html/
