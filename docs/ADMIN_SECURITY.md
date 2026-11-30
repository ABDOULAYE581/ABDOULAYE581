# Administration sécurisée — CALY IT MALI

## Architecture et périmètre

Flask + SQLite + Waitress ; HTML/Jinja, CSS et JavaScript natif. `security.py` centralise Argon2id, RBAC, sessions serveur, MFA, réauthentification et journalisation. `app.py` conserve les parcours clients et le contenu public.

`init-db` migre explicitement l’ancien schéma (client/admin) vers le nouveau sans changer les identifiants ni supprimer les demandes. La migration vérifie les références SQLite et est idempotente. Les comptes de personnel existants doivent configurer la 2FA ; leurs mots de passe historiques Werkzeug sont acceptés puis migrés vers Argon2id après une authentification réussie. Aucune promotion automatique vers SUPER ADMIN.

## 1. Installation et secrets de production

Installer Python 3.11+ puis :

```sh
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Avant de créer des comptes de production, générer un fichier de configuration privé, sans afficher les secrets :

```sh
.venv/bin/python tools/generate_keys.py --output /chemin/prive/caly.env --data-dir /chemin/prive/donnees-caly
```

Le fichier doit rester hors du dépôt et des fichiers publics, mode `0600`. Il contient des clés indépendantes pour les sessions, la 2FA et les sauvegardes. Ne jamais le transmettre dans le chat, le copier dans le frontend ou l’ajouter à Git. Charger ce fichier dans le gestionnaire de services ou, dans un terminal de confiance :

```sh
set -a
. /chemin/prive/caly.env
set +a
.venv/bin/flask --app app init-db
```

En mode `CALY_ENV=production`, le démarrage échoue si `SECRET_KEY` (32 caractères minimum), `MFA_ENCRYPTION_KEY` ou `COOKIE_SECURE=1` manquent. Une clé Fernet invalide est refusée au démarrage. HTTPS est obligatoire : les cookies Secure ne fonctionnent pas en HTTP. Le mode local utilise une clé privée dans `instance/`, pas un secret universel.

**Ne régénérez pas les clés sur une base existante** : cela rendrait les clés 2FA ou les sauvegardes illisibles. Conserver les clés de chiffrement avec une sauvegarde de secours séparée ; leur rotation exige une migration dédiée. Une rotation du secret de session déconnecte les cookies existants.

## 2. Création initiale du SUPER ADMIN

Sur le serveur et dans un terminal privé accessible uniquement à l’exploitant :

```sh
ALLOW_SUPERADMIN_BOOTSTRAP=1 .venv/bin/flask --app app bootstrap-superadmin
```

La commande demande votre e-mail, votre nom et une phrase de passe personnelle (saisie masquée, confirmée). Aucun identifiant ou mot de passe prédéfini. La commande :

- n’est exposée par aucune route web ;
- exige l’autorisation locale explicite pour cette exécution ;
- refuse une adresse déjà utilisée, sans promouvoir un compte existant ;
- utilise un verrou SQLite pour éviter deux initialisations concurrentes ;
- refuse toute seconde initialisation dès qu’un SUPER ADMIN existe ;
- n’inscrit aucun mot de passe, e-mail ou secret 2FA dans les journaux applicatifs.

Une personne disposant d’un accès root ou en écriture à la base contrôle nécessairement le système : protéger SSH, les comptes système et les permissions de fichiers. Après initialisation, les comptes de personnel supplémentaires se créent exclusivement via un SUPER ADMIN connecté et récemment vérifié.

**Le compte réel de l’exploitant n’est pas créé automatiquement : ses identifiants doivent être saisis par lui, hors du chat.**

## 3. Connexion et 2FA obligatoire

1. Ouvrir `/connexion`, saisir votre e-mail et votre mot de passe.
2. Première connexion du personnel : configurer une application TOTP via la clé manuelle affichée dans la page protégée. Choisir 6 chiffres, période 30 secondes, code basé sur le temps. Synchroniser l’horloge du serveur et de l’appareil.
3. Confirmer un code pour activer la 2FA. Aucun accès administratif avant cette confirmation.
4. Conserver les huit codes de récupération hors ligne : affichage unique, 128 bits d’aléa chacun, une seule utilisation. Le serveur conserve leurs empreintes, pas leurs valeurs.
5. Connexions suivantes : mot de passe puis code TOTP ou code de récupération.

La clé TOTP est chiffrée côté serveur (Fernet). Aucun service externe de QR code. Un code TOTP déjà validé ne peut pas être rejoué, même dans sa fenêtre de validité. La dérive acceptée est d’un pas de 30 secondes. Un nouveau code peut donc être nécessaire après connexion pour une réauthentification sensible.

Les codes de récupération permettent une connexion, pas de contourner la vérification TOTP de la page de réauthentification. Aucun mécanisme de désactivation 2FA en un clic, ni de récupération par e-mail non vérifié. Prévoir un deuxième SUPER ADMIN de confiance et un protocole hors ligne contrôlé pour la perte totale de tous les facteurs.

## 4. Matrice d’autorisations

| Fonction | CLIENT | AGENT | ADMIN | SUPER ADMIN |
|---|---|---|---|---|
| Ses demandes et messages | Oui | Oui | Oui | Oui |
| Toutes les demandes et leur statut | Non | Oui | `tickets.manage` | Oui |
| Suspendre/réactiver les clients | Non | Non | `users.manage` | Oui |
| Modifier les services/prix | Non | Non | `services.manage` | Oui |
| Modifier accueil/coordonnées | Non | Non | `content.manage` | Oui |
| Journal et alertes | Non | Non | `audit.view` | Oui |
| Gérer personnel et permissions | Non | Non | Non | Oui |
| Sa sécurité et ses sessions de personnel | Non | Oui | Oui | Oui |

Les contrôles se font dans les routes, pas seulement dans les templates. Le rôle et les permissions sont relus depuis la base à chaque requête. Les champs `role` et `permissions` envoyés à l’inscription sont ignorés ; le compte créé est toujours CLIENT.

Le personnel est désactivé plutôt que supprimé afin de conserver l’historique. Une modification de rôle, de permissions ou de statut révoque ses sessions. Une opération sur son propre rôle est interdite dans l’interface de gestion. Des triggers SQLite empêchent la suppression, la suspension ou la rétrogradation du dernier SUPER ADMIN actif, y compris en cas de concurrence applicative.

Le CMS modifie les 18 services existants et les textes/coordonnées prévus ; ce n’est pas un éditeur de code ou de mise en page arbitraire. Le catalogue statique et les photos restent administrés dans les fichiers.

## 5. Sessions, verrouillage et opérations sensibles

- Token de session aléatoire ; seule son empreinte est conservée en base. Cookie signé, HttpOnly, SameSite=Lax, Secure en production.
- Déconnexion = révocation côté serveur : rejouer un ancien cookie ne rétablit pas l’accès.
- Expiration après 30 minutes d’inactivité pour le personnel, 60 minutes pour un client, huit heures absolues pour tous.
- Suspension, changement de permissions et rotation du mot de passe révoquent les sessions ; la rotation déconnecte aussi le compte courant.
- Confirmation mot de passe + nouveau code TOTP pour une fenêtre de cinq minutes avant modification du contenu, des services, des clients, des rôles ou des sessions.
- Étape MFA préalable limitée à cinq minutes ; aucune session administrative créée avant validation.
- Mot de passe : cinq essais par compte par tranche de quinze minutes (réinitialisé après vérification correcte), limite supplémentaire de 30 essais par IP. MFA et réauthentification : cinq essais par utilisateur par tranche de quinze minutes. Compteurs atomiques SQLite, réponse 429 et Retry-After.

Le verrouillage par compte peut être utilisé pour provoquer un déni d’accès temporaire : surveiller les alertes et protéger l’entrée réseau. À volume élevé, placer un rate limiter/WAF en amont et envisager PostgreSQL/Redis. Ne pas faire confiance à un en-tête X-Forwarded-For fourni par le public : configurer uniquement l’adresse précise d’un reverse proxy contrôlé dans Waitress.

## 6. Journaux et alertes

Connexions réussies/échouées, tentatives MFA, nouvel appareil/réseau, blocages, changements administratifs, rôles, suspensions et révocations sont enregistrés dans `audit_events`. Les adresses réseau et navigateurs sont représentés par des empreintes, pas affichés en clair.

Les alertes sont visibles dans le tableau de bord et `/admin/activite` avec pagination. Elles ne sont pas envoyées par e-mail/SMS ; aucun fournisseur de notification n’est encore connecté. Une nouvelle combinaison réseau/navigateur constitue un signal, pas une preuve d’intrusion. La table n’est pas un journal immuable face à un administrateur de la base : exporter vers un collecteur indépendant pour une exigence d’audit forte. Définir les durées de conservation avant production.

## 7. Sauvegardes chiffrées et planification

```sh
.venv/bin/flask --app app backup-db --directory /chemin/prive/sauvegardes --keep 14
.venv/bin/flask --app app verify-backup --file /chemin/prive/sauvegardes/fichier.sqlite3.enc
```

`BACKUP_ENCRYPTION_KEY` est obligatoire. La copie utilise l’API SQLite backup, vérifie l’intégrité, chiffre le résultat avec Fernet et écrit en mode 0600. La rétention ne touche que les fichiers de sauvegarde produits par cette commande. `verify-backup` déchiffre dans un répertoire temporaire privé et vérifie l’intégrité sans modifier la base active.

Les unités systemd `deploy/caly-backup.service` et `.timer` fournissent une planification quotidienne avec rétention de 14 copies. **Elles ne sont pas installées ni activées dans l’environnement d’aperçu.** Sur le serveur de production : adapter les chemins, créer un utilisateur système dédié `caly`, préparer `/var/lib/caly-bamba` et `/var/backups/caly-bamba` privés, configurer `/etc/caly-bamba.env`, puis installer les unités et activer le timer :

```sh
sudo systemctl daemon-reload
sudo systemctl enable --now caly-backup.timer
sudo systemctl start caly-backup.service
sudo systemctl list-timers caly-backup.timer
```

Copier les sauvegardes hors site. Tester périodiquement une restauration sur une copie isolée avec les mêmes clés MFA/session, puis révoquer toutes les sessions avant remise en service. La commande de vérification ne remplace pas un exercice complet de restauration. Ne pas écraser une base active pendant que le serveur tourne.

## 8. Validation avant production

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v
node tests/guide-engine.test.js
```

Tests : migration, bootstrap local, RBAC par requête, 2FA obligatoire, anti-rejeu, codes de récupération uniques, verrouillage/expiration, CSRF, XSS, SQLi, sessions révocables, dernier SUPER ADMIN, Argon2id, absence de secrets dans journaux/cookies, modification sensible, sauvegarde chiffrée et lecture d’une copie restaurée.

La production exige encore : HTTPS/reverse proxy de confiance, clés persistantes privées, installation du timer de sauvegarde, surveillance externe et notifications si nécessaires, procédure de secours 2FA, revue indépendante de sécurité, formalités de confidentialité/licences photos et politique de conservation. Pas de promesse « invulnérable » ni de mise en production sans cette validation.

## Démonstration jetable — jamais de données réelles

Le lanceur explicitement séparé `tools/run_demo.py --confirm-demo --port 8081` crée uniquement dans `instance/demo/` deux comptes fictifs (`superadmin@example.test` et `admin@example.test`). Leur mot de passe initial volontairement faible est `demo`, à la demande du propriétaire pour les essais. Le rôle ADMIN reçoit les cinq permissions existantes, sans gestion du personnel.

Cette exception ne modifie pas les validateurs de l’application normale, ni ses comptes, ni sa base. Le lanceur refuse `CALY_ENV=production`, utilise ses propres clés locales et un cookie distinct, et affiche un avertissement. Ces identifiants sont publics et ne doivent jamais servir en production. La 2FA reste obligatoire : chaque compte doit être configuré à sa première connexion. Une autre personne possédant les identifiants peut configurer cette démo avant vous ; elle ne constitue donc pas un espace privé. Ne pas y saisir de données personnelles, de véritables secrets ni de vraies demandes clients.

Pour changer le mot de passe démo après configuration de la 2FA : Sécurité de mon compte, puis mot de passe actuel et nouvelle phrase de passe forte. Ne pas réutiliser cette base comme base de production. Arrêter le serveur démo après les essais. Le lanceur ne réinitialise pas les mots de passe ou la 2FA des comptes déjà créés lors d’un redémarrage.

## Aperçu HTTPS intégré (cookies partitionnés)

Pour lancer dans l’iframe d’Arena, utiliser explicitement :

```sh
CALY_EMBEDDED_PREVIEW=1 .venv/bin/waitress-serve --host=0.0.0.0 --port=8080 app:app
CALY_EMBEDDED_PREVIEW=1 .venv/bin/python tools/run_demo.py --confirm-demo --port 8081
```

Ce mode exige un accès navigateur **HTTPS** via le proxy d’aperçu. Les cookies deviennent `Secure; HttpOnly; SameSite=None; Partitioned` (CHIPS), avec préfixe `__Host-`, sans domaine partagé et chemin `/`. Les noms distincts pour l’aperçu et la démo évitent les conflits avec les cookies historiques. Les cookies tiers ordinaires peuvent rester bloqués dans Chrome : les cookies partitionnés sont séparés par site d’intégration.

L’intégration n’est autorisée par `frame-ancestors` que pour le site lui-même et les origines HTTPS Arena (`arena.ai`, `arena.site` et leurs sous-domaines). Hors de ce mode explicite, la configuration classique SameSite=Lax et X-Frame-Options=SAMEORIGIN est conservée. Aucun jeton CSRF n’est ignoré ; les protections de rôle, session, MFA et réauthentification restent actives. Pour un hébergement autonome, ne pas activer ce mode sauf nécessité d’intégration précisément validée. Un navigateur ancien sans support adéquat des cookies partitionnés peut nécessiter une ouverture en nouvel onglet.
