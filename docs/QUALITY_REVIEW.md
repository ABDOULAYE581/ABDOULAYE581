# Revue qualité — CALY IT MALI

## Constats et corrections

- **Navigation mobile :** liens directement visibles. Le mot « Menu » et le bouton hamburger ont été retirés à la demande du propriétaire, sans supprimer les liens.
- **Cohérence de marque :** logo partagé et mention « Services numériques » en en-tête.
- **Coordonnées :** les boutons générés après un diagnostic utilisent désormais le numéro administrable, comme le footer et WhatsApp.
- **Diagnostic :** les instructions restent liées au téléphone choisi au démarrage ; précautions renforcées pour les suppressions de photos synchronisées et les redémarrages d’iPhone.
- **Performance :** images Base64 sorties du HTML ; JavaScript de diagnostic séparé et différé. Le navigateur peut mettre les ressources en cache séparément. La page HTML passe d’environ 220 Ko à environ 64 Ko sans supprimer les fonctionnalités.
- **Erreurs :** pages françaises pour 400/403/404/413/429/500, avec actions de retour et sans détails techniques d’erreur interne.
- **Connexion :** retour vers la page protégée demandée avant connexion ; les espaces d’un mot de passe ne sont plus supprimés silencieusement.
- **Administration :** rejet des identifiants de client/service inexistants, plutôt qu’un faux message de réussite.
- **Sécurité :** politique CSP sans scripts inline exécutables, interdiction des permissions caméra/micro/localisation, absence de cache sur le contenu administrable, index SQLite et nettoyage des compteurs expirés.
- **Données :** page de confidentialité reliée au footer, au portail et aux formulaires ; aucune affirmation de conformité juridique complète.
- **Maintenance :** backend Python formaté, documentation de lancement corrigée, tests étendus.

## Vérifications

- Tests Python : autorisations, isolation des clients, CSRF, suspension, limitation des tentatives, mot de passe, redirection après connexion, en-têtes, cibles d’administration et liens du footer.
- Tests JavaScript : reconnaissance des besoins et consignes du guide de navigation.
- Contrôles navigateur Chromium : formats ordinateur, tablette et mobile ; navigation visible, onglets des services, diagnostic, assistant, accès client, confidentialité et absence de débordement horizontal.

## Limites conservées et annoncées

Pas d’IA distante connectée, de messagerie temps réel, de paiement, de pièce jointe, de vérification e-mail ni de récupération de mot de passe automatisée. Certains conseils restent génériques. Les droits d’utilisation des photos et les formalités d’exploitation restent à valider. La feuille de styles historique contient encore des règles qui mériteraient une consolidation future ; le footer est déjà isolé.

## Parcours utilisateur

Une section de questions fréquentes complète le parcours : choix du service, devis, espace client et limites du diagnostic. Elle repose sur `details/summary`, fonctionne au clavier et sans JavaScript. Les pages publiques, connexion, inscription, confidentialité et erreur ont été contrôlées dans Chromium aux largeurs 1440, 768, 390 et 320 px sans débordement horizontal. Les tests navigateur ont aussi exercé la fermeture Échap du menu, l’ouverture d’un service depuis le footer, le diagnostic iPhone, le guide et l’affichage du mot de passe.

## Administration renforcée

La sécurité a été refondue après cette revue initiale : Argon2id, quatre rôles et permissions vérifiées en base, sessions révocables, MFA obligatoire du personnel, réauthentification sensible, journal/alertes, protection du dernier SUPER ADMIN et sauvegardes chiffrées. Voir `ADMIN_SECURITY.md` pour la procédure exacte et les limites d’exploitation.

Contrôle navigateur des nouvelles pages administratives à 1440, 768, 390 et 320 px : aucun débordement horizontal sur le tableau de bord, l’équipe, le journal et la sécurité du compte. Connexion en deux étapes et refus agent/client vérifiés sur une base fictive isolée, sans création de comptes dans la base réelle.

Validation finale : **39 tests Python réussis**, **22 vérifications JavaScript réussies** ; contrôles de format/lint Python et dépendances satisfaits. La publication en production reste conditionnée aux étapes décrites dans le guide de sécurité.

## Finition visuelle — accueil sans photo

- Palette harmonisée bleu nuit / vert profond sur le site et le portail via `assets/css/refinements.css`, sans dépendance ni police distante.
- Accueil en deux colonnes sur ordinateur (présentation et diagnostic), empilé sur mobile. Aucune réintroduction de photo ou de bouton hamburger.
- Typographie, boutons, sélection Android/iPhone, champs, catégories et cartes affinés ; en-tête du diagnostic contrasté.
- États clavier visibles et préférence de réduction des animations respectée.
- Vérifications à 1440, 768, 390 et 320 px : aucun débordement ; diagnostic, guide et connexion opérationnels. Suite de 39 tests Python et 22 vérifications JavaScript réussie après modification.

## Présentation professionnelle — CALY IT MALI

- Navigation clarifiée : « Aide pratique » et « Notre méthode » ; sections identifiées pour les technologies d’assistance.
- Parcours d’accompagnement en liste ordonnée : description du besoin, clarification des options/devis et suivi dans l’espace client.
- Présentation des bons réflexes : contact direct, définition de la prestation et protection des accès. Aucun avis client, label, délai ou résultat commercial inventé.
- Catégories de services, cartes, titres et contact affinés dans la feuille de finition existante, sans nouvelle dépendance de production.
- Accueil sans photo et navigation sans hamburger conservés.
- Validation : **42 tests Python**, **22 vérifications JavaScript** ; navigateur Chromium à 1440, 768, 390 et 320 px sur accueil/connexion/inscription sans débordement. Onglets de services, diagnostic iPhone et réduction des animations vérifiés ; aucune erreur JavaScript détectée.

## Reprise après formulaire expiré

Les erreurs CSRF restent refusées (HTTP 400, aucune action rejouée) mais proposent désormais un lien GET sûr « Rouvrir le formulaire ». Le message explique le changement de session et le cas des cookies bloqués dans un aperçu intégré. Les retours de cache navigateur réouvrent la page et les doubles envois sont empêchés côté interface, sans relâcher les vérifications serveur. Validation : 44 tests Python, 22 vérifications JavaScript ; reprise après jeton invalide et connexion des deux comptes démo jusqu’à l’étape 2FA vérifiées dans Chromium.

## Correction des sessions dans l’aperçu intégré

Le mode explicite `CALY_EMBEDDED_PREVIEW=1` active des cookies HTTPS partitionnés (CHIPS), isolés des anciens cookies et séparés entre site principal et démo. La politique d’intégration n’autorise que les origines HTTPS Arena et le site lui-même. Les contrôles CSRF, MFA et RBAC restent en place.

Validation : **45 tests Python et 22 vérifications JavaScript réussis**. Un test navigateur en HTTPS local, dans une iframe d’un autre site avec restriction des cookies tiers activée, vérifie le rejet d’un faux jeton CSRF, la récupération du formulaire et la connexion des deux comptes démo jusqu’à la configuration 2FA. Les pages publiques et formulaires ont été revérifiés à 1440/768/390/320 px.

Test d’intégration optionnel, démo préalablement lancée sur 8081 avec `CALY_EMBEDDED_PREVIEW=1` :

```sh
npm install --prefix .cache/pro-review --no-audit --no-fund playwright-core @sparticuz/chromium
.venv/bin/python tests/check_embedded_preview.py
```

Ce test utilise un certificat jetable et un proxy TLS temporaire local sur 8443. Les noms de test Arena sont résolus localement par Chromium, sans contact avec les sites réels. La base de démonstration doit rester jetable. Le test ne confirme pas de code 2FA et n’active aucun facteur à la place du propriétaire.
