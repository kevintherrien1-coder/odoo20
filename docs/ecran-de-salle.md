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

D'après le tutoriel officiel
[How to use a Raspberry Pi in kiosk mode](https://www.raspberrypi.com/tutorials/how-to-use-a-raspberry-pi-in-kiosk-mode/)
(Raspberry Pi OS 64 bits, bureau labwc ; la page n'est pas datée). Raspberry Pi 3 ou plus
récent.

1. Installer Raspberry Pi OS (64-bit) avec Raspberry Pi Imager, puis mettre à jour :

   ```
   sudo apt update
   sudo apt -y full-upgrade
   ```

2. Ouvrir le fichier de démarrage automatique :

   ```
   nano ~/.config/labwc/autostart
   ```

3. Y ajouter cette ligne, avec l'adresse de la salle, en gardant le `&` final :

   ```
   chromium "https://votre-site/ecran/CLE" --kiosk --noerrdialogs --disable-infobars --no-first-run --enable-features=OverlayScrollbar --start-maximized &
   ```

4. Redémarrer avec `sudo reboot`.

Non couvert par ce tutoriel, à régler et à vérifier sur l'appareil avec
`sudo raspi-config` : la connexion automatique au bureau et la désactivation de la mise en
veille de l'écran (« Screen Blanking »).

## Tablette

Ces réglages dépendent de l'appareil et n'ont pas été essayés.

1. Ouvrir l'adresse dans le navigateur et toucher « Plein écran ».
2. Désactiver la mise en veille et laisser la tablette branchée.
3. Verrouiller la tablette sur la page : « Accès guidé » sur iPad, épinglage d'écran ou
   application kiosque sur Android.
