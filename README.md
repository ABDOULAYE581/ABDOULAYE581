# CALY IT MALI — Services numériques

Site responsive en français, guide local, demandes clients et administration sécurisée.

## Technologies

Python 3.11+, Flask/Jinja, SQLite et Waitress. Frontend HTML/CSS/JavaScript natif. Argon2id pour les mots de passe, TOTP pour la 2FA du personnel, Fernet pour les clés 2FA et les sauvegardes. Aucun framework frontend ni compilation.

## Démarrer localement

```sh
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/flask --app app init-db
.venv/bin/waitress-serve --host=0.0.0.0 --port=8080 app:app
```

`init-db` conserve les comptes/demandes existants et migre le schéma de sécurité. Les anciennes sessions sont invalidées. Pas de compte ni de mot de passe par défaut.

## Créer le premier SUPER ADMIN

À exécuter dans un terminal privé sur le serveur :

```sh
ALLOW_SUPERADMIN_BOOTSTRAP=1 .venv/bin/flask --app app bootstrap-superadmin
```

Saisir son propre nom, son e-mail et une phrase de passe masquée. Cette procédure n’est autorisée qu’une fois. Ouvrir `/connexion`, configurer obligatoirement une application TOTP et conserver les codes de récupération affichés une seule fois. Les autres membres de l’équipe et leurs permissions se gèrent ensuite depuis un SUPER ADMIN connecté.

**Production : configurer d’abord les clés persistantes et HTTPS selon [docs/ADMIN_SECURITY.md](docs/ADMIN_SECURITY.md). Ne pas utiliser les clés locales d’aperçu pour de vrais comptes.**

## Routes

| Route | Accès et fonction |
|---|---|
| `/` | Site et diagnostic local |
| `/inscription`, `/connexion` | Compte client / authentification |
| `/connexion/verification`, `/connexion/configurer-2fa` | Étape MFA protégée du personnel |
| `/espace`, `/espace/demandes/<id>` | Ses demandes et messages |
| `/admin` | Personnel authentifié en 2FA, données selon permissions |
| `/admin/equipe` | SUPER ADMIN uniquement |
| `/admin/activite` | Journal et alertes, permission dédiée |
| `/admin/securite`, `/admin/verification` | Sessions, mot de passe et confirmation des actions sensibles |
| `/confidentialite` | Utilisation des données et limites |
| `/api/site` | Contenu public administrable, sans secret |

Rôles : SUPER ADMIN (total), ADMIN (permissions explicites), AGENT (demandes), CLIENT (ses demandes). Les comptes sont suspendus/réactivés, pas supprimés depuis le tableau de bord, pour conserver l’historique. Le dernier SUPER ADMIN actif est protégé en base.

## Organisation

- `app.py` : application et parcours existants.
- `security.py` : sécurité, RBAC, sessions serveur, 2FA, journaux, commandes.
- `templates/` : portail client/admin et pages publiques secondaires.
- `assets/css/` : styles du site, footer isolé et portail.
- `assets/js/` : diagnostic, guide local et interactions.
- `assets/images/` : logo, illustration et photos locales.
- `instance/` : base et clé locale privées, exclues de Git.
- `tools/generate_keys.py` : génération privée des secrets de production.
- `deploy/` : modèles de sauvegardes quotidiennes chiffrées à installer sur l’hébergeur.
- `tests/` : vérifications des parcours et de sécurité.

## Tests

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v
node tests/guide-engine.test.js
```

Procédures d’initialisation, matrice RBAC, sauvegardes, MFA et limites : **[docs/ADMIN_SECURITY.md](docs/ADMIN_SECURITY.md)**. Revue UI/UX : `docs/QUALITY_REVIEW.md`.

## Avant de publier

- Hébergement Python, HTTPS, proxy de confiance, stockage persistant et clés privées indépendantes.
- Activer le timer fourni, copier les sauvegardes hors site, tester les restaurations.
- Configurer une surveillance externe si nécessaire ; les alertes actuelles sont dans le tableau de bord/journal, pas envoyées par e-mail.
- Préparer le secours 2FA, les durées de conservation et les mentions légales.
- Vérifier les droits des photos, notamment Vecteezy (`assets/images/services/SOURCES.md`).
- Validation indépendante de sécurité avant exploitation réelle.

Ne pas servir le dépôt avec `python -m http.server` : cela ne gère pas les comptes et pourrait exposer les fichiers privés. Un hébergement statique GitHub Pages/Netlify Drop ne peut pas héberger le portail complet.

## Limites annoncées

Pas d’IA distante connectée, de messagerie temps réel, de vérification e-mail, de réinitialisation par e-mail, de paiement ou de pièces jointes. Le CMS modifie les services existants, leurs textes/prix et les informations prévues ; les images et la mise en page restent gérées dans les fichiers. Les journaux locaux ne sont pas immuables face à un administrateur de base de données.
