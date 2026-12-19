# Écran de salle

Module `funeral_screen`. Un appareil laissé allumé dans une salle montre l'album du défunt
pendant la réservation de cette salle.

## Jumeler un Raspberry Pi (recommandé)

1. Installer le Pi avec l'adresse du site (voir plus bas). Il affiche un code à 6 chiffres.
2. Dans Odoo, « Écrans » puis « Ajouter un écran » : le code, un nom, la salle (ou une
   adresse libre).
3. En moins d'une minute, le Pi montre la salle.

La fiche de l'écran donne son statut et offre « Recharger », « Capture d'écran » et
« Redémarrer ». Le Pi appelle Odoo toutes les 30 secondes : aucun port à ouvrir au salon.

« Capture d'écran » : le Pi photographie sa page à son prochain appel et l'envoie ; actualiser la
fiche après moins d'une minute. Seule la dernière capture est gardée (elle peut montrer l'album
d'un défunt), visible par l'équipe. C'est ce que le Pi envoie à la télé, pas ce que la télé
affiche : une télé éteinte ou sur la mauvaise entrée ne paraît pas.

| Statut | Sens |
|---|---|
| En ligne | Appel reçu depuis moins de 2 minutes |
| Page figée | Le Pi répond, mais la page n'appelle plus Odoo |
| Hors ligne | Aucun appel depuis 2 minutes (débranché, réseau, gel) |

La Direction (et les administrateurs) jumelle et configure, dans « Réglages du salon » ; toute
l'équipe voit le statut (« Ma journée », « Écrans des salles ») et peut recharger ou redémarrer.
Une commande non reçue en 5 minutes est abandonnée. Retirer un écran coupe son accès : le Pi
affiche de nouveau un code.

## Sans jumelage : une adresse par salle

1. Ouvrir la salle (menu « Salles »), section « Écran de la salle ».
2. « Générer l'adresse de l'écran », puis copier l'adresse (`/ecran/<clé>`).
3. Au besoin, ajuster les délais (30 minutes avant, 15 minutes après).

| Situation | Écran |
|---|---|
| Aucune réservation dans la plage | Nom de la société et de la salle |
| Réservation avec un défunt | « En souvenir de », photo, puis tout l'album (8 secondes par vue) |
| Case « Album sur l'écran de la salle » décochée | Accueil |
| Réservation annulée | Accueil, au plus 30 secondes plus tard |

- La réservation en cours passe avant la suivante, qui passe avant celle qui vient de finir.
- Une photo ajoutée ou retirée apparaît ou disparaît au plus 30 secondes plus tard ; le
  diaporama reprend alors au début.
- Sans réseau, le diaporama continue jusqu'à la fin de la plage.

## Sécurité

- Toute personne qui connaît l'adresse voit ce que l'écran montre. Ne pas l'envoyer par
  courriel.
- Hors de la plage, les photos ne sont plus servies.
- La page ne charge aucun service externe du site (statistiques, code personnalisé).
- « Remplacer l'adresse » coupe l'ancienne immédiatement (appareil perdu, adresse partagée).
- La clé figure dans les journaux du serveur Web : en limiter l'accès.
- Chaque Pi jumelé a sa propre clé secrète, créée à son premier démarrage ; Odoo n'en garde
  que l'empreinte. Le code de jumelage expire après une heure et au plus 50 appareils peuvent
  attendre d'être jumelés.
- Une carte SD clonée après son premier démarrage emporte la clé : effacer
  `/var/lib/ofunero-screen/key` sur la copie.
- Servir le site en HTTPS. Sans HTTPS, la clé circule en clair et le navigateur refuse de
  garder l'écran allumé.

## Prérequis

L'appareil doit joindre le serveur Odoo. Le serveur de développement n'écoute que sur
l'ordinateur local (`localhost`) : un Raspberry Pi ou une tablette ne peut pas l'atteindre.
Utiliser le site en ligne. L'adresse affichée dans Odoo vient du paramètre `web.base.url`.
Le site doit désigner une seule base (`dbfilter`) : le Pi n'est pas connecté et n'en choisit pas.

## Raspberry Pi

Le dossier `pi/room_screen/` transforme un Raspberry Pi OS **Lite** (sans bureau) en écran
de salle : Chromium seul, en plein écran. Essayé sur un Pi 2 B (affichage d'une page) ; le
reste des protections ne l'a pas encore été sur un vrai Pi. Le curseur est masqué.

| Appareil | Système à choisir | À savoir |
|---|---|---|
| Pi 2 B | Lite 32 bits | Pas de Wi-Fi intégré : câble réseau. Démarrage lent, bon pour les essais |
| Pi 4 ou 5 | Lite 64 bits (ou 32 bits) | Recommandé en salon. Une carte 32 bits démarre aussi sur un Pi 4 |

### Installation sans SSH (recommandée pour un Pi 4 ou 5)

1. Avec Raspberry Pi Imager, choisir **Raspberry Pi OS Lite (64-bit)** dans la liste et écrire la
   carte. Dans les réglages : nom de l'appareil, utilisateur et mot de passe, Wi-Fi au besoin,
   SSH (pour dépanner).
2. Retirer puis réinsérer la carte dans le PC (lecteur « bootfs »), puis, depuis Windows :

   ```powershell
   powershell -ExecutionPolicy Bypass -File C:/Dev/custom-addons/odoo20/pi/prepare_card.ps1 -Adresse https://votre-site
   ```

3. Mettre la carte dans le Pi et le brancher à l'écran et au réseau. Il s'installe seul
   (Internet requis, plusieurs minutes, texte à l'écran), puis redémarre sur l'écran de salle.
   Tant que l'installation échoue (réseau absent), il réessaie chaque minute. Le journal est
   dans `room_screen/installation.log` sur la carte.

Pas encore essayé sur un vrai Pi.

### Installation par SSH

1. Avec Raspberry Pi Imager, écrire **Raspberry Pi OS Lite** sur la carte. Dans les réglages
   d'Imager : nom de l'appareil (ex. `ecran-salon`), utilisateur et mot de passe, SSH
   activé, Wi-Fi au besoin.
2. Démarrer le Pi branché à l'écran et au réseau, puis copier le dossier depuis Windows :

   ```powershell
   scp -r C:/Dev/custom-addons/odoo20/pi/room_screen UTILISATEUR@ecran-salon.local:
   ```

3. Se connecter au Pi (`ssh UTILISATEUR@ecran-salon.local`) et installer :

   ```
   sudo bash room_screen/install.sh "https://votre-site"
   sudo reboot
   ```

### Changer l'adresse

Elle est dans `ecran.txt`, sur la partition de démarrage de la carte (visible depuis Windows
quand on y insère la carte ; `/boot/firmware/ecran.txt` sur le Pi). Le changement est pris en
compte en quelques secondes. Quiconque a la carte en main peut lire l'adresse.

Avec l'adresse du site seule (`https://votre-site`), le Pi se jumelle et se gère ensuite dans
Odoo. Une adresse complète (avec un chemin, ex. `/ecran/<clé>`) est affichée telle quelle, sans
jumelage ni statut ; un site qui n'est pas Odoo aussi. La surveillance de la page figée ne
s'applique qu'aux adresses `/ecran/`.

Pour mettre à jour un Pi déjà installé : refaire la copie, `install.sh`, puis `sudo reboot`.

### Protections

| Problème | Réaction |
|---|---|
| Pas de réseau au démarrage | Écran d'attente, puis la page dès que le serveur répond |
| Adresse remplacée ou désactivée avant le démarrage | Écran « Adresse introuvable » |
| Odoo injoignable | Le Pi garde la dernière page et la dernière consigne |
| Chromium plante | Relancé par le système après 5 secondes |
| Page muette 3 minutes et serveur joignable | Rechargée ; au troisième silence, Chromium redémarre |
| Chromium ne répond plus 3 minutes | Redémarré |
| Système gelé | Le watchdog matériel redémarre le Pi |
| Réseau perdu en cours de diaporama | Rien n'est rechargé : le diaporama continue |

### Dépanner

```
systemctl status room-screen-kiosk room-screen-watcher
journalctl -u room-screen-kiosk -u room-screen-watcher -b
```

Sur place, avec un clavier, `Ctrl+Alt+F2` ouvre une console.

Capture d'écran à la main, sans Odoo (utile quand le Pi n'est pas jumelé) : sur le Pi,

```
sudo -u ecran XDG_RUNTIME_DIR=/run/user/$(id -u ecran) WAYLAND_DISPLAY=wayland-0 grim /tmp/capture.png
```

puis, depuis Windows :

```powershell
scp UTILISATEUR@ecran-salon.local:/tmp/capture.png .
```

Accès à distance (facultatif), par Raspberry Pi Connect :

```
sudo apt install rpi-connect-lite
loginctl enable-linger
rpi-connect on
rpi-connect signin
```

## Tablette

Ces réglages dépendent de l'appareil et n'ont pas été essayés.

1. Ouvrir l'adresse dans le navigateur et toucher « Plein écran ».
2. Désactiver la mise en veille et laisser la tablette branchée.
3. Verrouiller la tablette sur la page : « Accès guidé » sur iPad, épinglage d'écran ou
   application kiosque sur Android.
