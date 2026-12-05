---
description: Lance les tests d'un module Odoo et résume les échecs
argument-hint: <nom_du_module>
---

Lance les tests du module `$ARGUMENTS` (port 8070, le serveur 8069 continue de tourner) :

```
powershell -NoProfile -ExecutionPolicy Bypass -File dev/odoo.ps1 test $ARGUMENTS
```

Donne le nombre de tests passés et échoués (ligne `odoo.tests.result`). Ignore les
`PermissionError ... .__gc` du filestore. Pour chaque échec : le test, la cause probable
et la correction proposée. Si le module n'a aucun test, dis-le et propose les premiers tests
à écrire.
