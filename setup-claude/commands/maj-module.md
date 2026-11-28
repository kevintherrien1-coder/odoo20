---
description: Met à jour un module Odoo (-u) et résume les erreurs
argument-hint: <nom_du_module>
---

Mets à jour le module `$ARGUMENTS` :

```
C:/Dev/Odoo20/.venv/Scripts/python.exe C:/Dev/Odoo20/odoo-bin -c C:/Dev/Odoo20/odoo.conf -u $ARGUMENTS --stop-after-init
```

Résume ensuite le résultat : OK, ou chaque ERROR ou WARNING qui touche nos modules
(`funeral_*`), avec le fichier et la ligne en cause. Ne corrige rien sans me demander.
