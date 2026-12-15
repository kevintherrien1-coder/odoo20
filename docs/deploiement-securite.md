# Déploiement : durcissement de la production

Complète [mise-en-ligne.md](mise-en-ligne.md) (liste avant l'ouverture d'un salon). Ici : ce que
le serveur doit faire pour que le SaaS tienne debout face à Internet. Aucun secret dans ce
fichier : mots de passe et clés vivent dans la configuration du serveur, jamais dans git.

## 1. Une base par salon

Décision de Kevin (13 décembre 2026) : **chaque salon a sa propre base Odoo**, jamais deux
salons dans la même base (les règles multi-société ne servent pas de cloison entre clients).

- Un sous-domaine par salon, du même nom que sa base : `troissaules.ofunero.ca` → base
  `troissaules`.
- `dbfilter = ^%d$` : Odoo prend la base du sous-domaine et rien d'autre. Un visiteur ne peut
  pas choisir la base d'un autre salon. L'écran de salle (Pi) et les liens des courriels
  supposent une seule base par adresse.
- Sauvegardes, filestore et restauration : par base. Tester une restauration une fois avant
  d'ouvrir.

## 2. Configuration d'Odoo (`odoo.conf` de production)

| Option | Valeur | Pourquoi |
|---|---|---|
| `dbfilter` | `^%d$` | une base par sous-domaine (section 1) |
| `list_db` | `False` | pas de liste des bases ni de gestionnaire de bases (`/web/database/*`) |
| `admin_passwd` | long, aléatoire, dans un coffre | mot de passe maître ; sans lui, pas de création ni de suppression de base |
| `proxy_mode` | `True` | Odoo derrière nginx : vraie adresse IP du client et schéma `https` |
| `http_interface` | `127.0.0.1` | Odoo n'écoute que nginx, jamais Internet directement |
| `workers` | ≥ 2 (selon les cœurs) | plusieurs processus ; une requête lente ne bloque pas tout le salon |
| `limit_time_cpu` / `limit_time_real` | valeurs par défaut ou plus basses | coupe une requête qui s'emballe |
| `limit_memory_soft` / `limit_memory_hard` | selon la mémoire | un processus trop gros est recyclé |
| `dev_mode` | vide | jamais `--dev` en production |
| `log_handler` | `werkzeug:WARNING` | les adresses `/ecran/…` et `/fleuriste/…` contiennent une clé secrète |
| `logfile` | fichier avec rotation, lisible par l'administrateur seulement | |

- Linux : `workers` ne fonctionne pas sous Windows.
- `gevent_port` (8072) seulement derrière nginx, pour `/websocket`.

## 3. nginx

### HTTPS seulement

- Port 80 : redirection 301 vers `https://`, rien d'autre.
- TLS 1.2 et 1.3 seulement, certificat Let's Encrypt (ou autre) renouvelé tout seul.
- `client_max_body_size 20m;` (photo de l'album jusqu'à 15 Mo).

### En-têtes de sécurité

```nginx
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header X-Frame-Options "SAMEORIGIN" always;
add_header Content-Security-Policy "frame-ancestors 'self'; base-uri 'self'; object-src 'none'; form-action 'self'" always;
```

- HSTS : ajouter `preload` seulement quand tous les sous-domaines sont en HTTPS pour de bon.
- CSP de base : `frame-ancestors 'self'` remplace X-Frame-Options dans les navigateurs récents
  (les deux restent, pour les vieux). Ne pas ajouter `script-src` sans essayer l'éditeur du site
  web, le portail et l'écran de salle : Odoo utilise des scripts en ligne.
- `Referrer-Policy` : les adresses de l'espace famille et des écrans ne partent pas vers
  d'autres sites.

### Limites de débit (`limit_req`)

Freins contre les robots et le devinage de mots de passe. Les plafonds d'Odoo
(condoléances, préarrangement) restent la dernière barrière ; nginx coupe avant.

```nginx
# Dans http { }
limit_req_zone $binary_remote_addr zone=ofunero_login:10m rate=10r/m;
limit_req_zone $binary_remote_addr zone=ofunero_forms:10m rate=5r/m;
limit_req_zone $binary_remote_addr zone=ofunero_device:10m rate=30r/m;

# Dans server { }
location = /web/login            { limit_req zone=ofunero_login burst=5 nodelay;  proxy_pass http://odoo; }
location = /web/reset_password   { limit_req zone=ofunero_login burst=3 nodelay;  proxy_pass http://odoo; }
location ~ ^/avis-de-deces/[^/]+/message$  { limit_req zone=ofunero_forms burst=3 nodelay; proxy_pass http://odoo; }
location ~ ^/prearrangement/             { limit_req zone=ofunero_forms burst=5 nodelay; proxy_pass http://odoo; }
location ~ ^/defunt/[^/]+/demande-acces/ { limit_req zone=ofunero_forms burst=3 nodelay; proxy_pass http://odoo; }
location = /soumission           { limit_req zone=ofunero_forms burst=5 nodelay;  proxy_pass http://odoo; }
location ^~ /ecran/appareil      { limit_req zone=ofunero_device burst=10 nodelay; proxy_pass http://odoo; }
```

- Réponse `limit_req_status 429;`.
- `/ecran/appareil` : un Pi appelle toutes les 30 s ; la limite laisse passer plusieurs écrans
  derrière la même adresse IP d'un salon. Ajuster si un salon a beaucoup d'écrans.
- Mêmes en-têtes `proxy_set_header` (`X-Forwarded-For`, `X-Forwarded-Proto`, `Host`) dans
  chaque `location`, sinon `proxy_mode` ne voit pas la vraie adresse.
- Ne pas journaliser `/ecran/` ni `/fleuriste/` dans `access_log` (clés dans l'adresse) :
  `location ^~ /ecran/ { access_log off; … }`.

## 4. Anti-robot dans Odoo

- Installer `google_recaptcha` (module standard d'Odoo Community) et entrer les clés dans
  Paramètres › Site Web. Tant qu'aucune clé n'est configurée, la vérification passe toujours :
  les formulaires publics n'ont que leur champ piège et les plafonds du serveur.
- Formulaires déjà branchés : condoléances (`funeral_condolence`), préarrangement
  (`funeral_prearrangement`), soumission (`funeral_online_request`).
- Plafonds côté serveur (dans le code, constantes en tête des contrôleurs) :
  - condoléances : messages en attente par avis, messages d'un même courriel par avis et par
    heure ;
  - préarrangement : demandes d'un même courriel par 24 h, demandes publiques par heure pour
    tout le salon.

## 5. Comptes et rôles

- Chaque employé a un rôle Ofunero (Employé, Conseiller ou Direction). Un utilisateur interne
  sans rôle ne voit aucun dossier.
- Administrateur Odoo (`admin`) : mot de passe long, double authentification (module `auth_totp`)
  pour la Direction et l'administrateur.
- Comptes clients sur invitation seulement (pas d'inscription libre).

## 6. Système

- Pare-feu : 22 (SSH par clé, pas de mot de passe), 80 et 443 ouverts ; PostgreSQL et les ports
  8069/8072 fermés à l'extérieur.
- PostgreSQL : un utilisateur sans droit superutilisateur pour Odoo.
- Mises à jour de sécurité du système automatiques ; mises à jour d'Odoo testées sur une copie.
- Sauvegardes chiffrées, hors du serveur, avec essai de restauration.
