# Écran de salle

Module `funeral_screen`. Un appareil laissé allumé dans une salle montre l'album du défunt
pendant la réservation de cette salle.

## Dans Odoo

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
- Servir le site en HTTPS. Sans HTTPS, la clé circule en clair et le navigateur refuse de
  garder l'écran allumé.

## Prérequis

L'appareil doit joindre le serveur Odoo. Le serveur de développement n'écoute que sur
l'ordinateur local (`localhost`) : un Raspberry Pi ou une tablette ne peut pas l'atteindre.
Utiliser le site en ligne. L'adresse affichée dans Odoo vient du paramètre `web.base.url`.

## Raspberry Pi

Le dossier `pi/room_screen/` transforme un Raspberry Pi OS **Lite** (sans bureau) en écran
de salle : Chromium seul, en plein écran. **Pas encore essayé sur un vrai Pi.**

| Appareil | Système à choisir | À savoir |
|---|---|---|
| Pi 2 B | Lite 32 bits | Pas de Wi-Fi intégré : câble réseau. Démarrage lent, bon pour les essais |
| Pi 4 ou 5 | Lite 64 bits (ou 32 bits) | Recommandé en salon. Une carte 32 bits démarre aussi sur un Pi 4 |

### Installation

1. Avec Raspberry Pi Imager, écrire **Raspberry Pi OS Lite** sur la carte. Dans les réglages
   d'Imager : nom de l'appareil (ex. `ecran-salon`), utilisateur et mot de passe, SSH
   activé, Wi-Fi au besoin.
2. Démarrer le Pi branché à l'écran et au réseau, puis copier le dossier depuis Windows :

   ```powershell
   scp -r C:/Dev/custom-addons/odoo20/pi/room_screen UTILISATEUR@ecran-salon.local:
   ```

3. Se connecter au Pi (`ssh UTILISATEUR@ecran-salon.local`) et installer :

   ```
   sudo bash room_screen/install.sh "https://votre-site/ecran/CLE"
   sudo reboot
   ```

### Changer l'adresse

Elle est dans `ecran.txt`, sur la partition de démarrage de la carte (visible depuis Windows
quand on y insère la carte ; `/boot/firmware/ecran.txt` sur le Pi). Le changement est pris en
compte en quelques secondes. Quiconque a la carte en main peut lire l'adresse.

N'importe quelle adresse `https://` fonctionne : pratique pour essayer le Pi avant que le
site soit en ligne. La surveillance de la page figée ne s'applique qu'aux adresses `/ecran/`.

### Protections

| Problème | Réaction |
|---|---|
| Pas de réseau au démarrage | Écran d'attente, puis la page dès que le serveur répond |
| Adresse remplacée ou désactivée avant le démarrage | Écran « Adresse introuvable » |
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
