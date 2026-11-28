---
description: Lance les tests d'un module Odoo et résume les échecs
argument-hint: <nom_du_module>
---

Lance les tests du module `$ARGUMENTS` :

```
C:/Dev/Odoo20/.venv/Scripts/python.exe C:/Dev/Odoo20/odoo-bin -c C:/Dev/Odoo20/odoo.conf -u $ARGUMENTS --test-enable --test-tags /$ARGUMENTS --stop-after-init
```

Donne le nombre de tests passés et échoués. Pour chaque échec : le test, la cause probable
et la correction proposée. Si le module n'a aucun test, dis-le et propose les premiers tests
à écrire.
