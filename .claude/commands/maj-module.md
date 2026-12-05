---
description: Met à jour un module Odoo (-u, un seul redémarrage) et résume les erreurs
argument-hint: <nom_du_module>
---

Mets à jour le module `$ARGUMENTS` (arrête le serveur 8069 et le redémarre avec `-u`) :

```
powershell -NoProfile -ExecutionPolicy Bypass -File dev/odoo.ps1 up $ARGUMENTS
```

Résume ensuite le résultat : OK, ou chaque ERROR ou WARNING qui touche nos modules
(`funeral_*`), avec le fichier et la ligne en cause (journal `dev/odoo-8069.log`).
Ne corrige rien sans me demander.
