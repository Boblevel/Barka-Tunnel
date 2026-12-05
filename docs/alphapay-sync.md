# Synchronisation AlphaPay depuis la référence VPS

Base : validation/lot53-145, commit 37522e7229c53a5f3258310ed1ca25bcf4518523.
Archive BARKA-ALPHAPAY-REFERENCE.zip : empreintes conformes au manifeste. Il s'agit d'une reconstruction du correctif déployé, pas d'un nouvel export après déploiement. Le déploiement, l'enregistrement du webhook et la synchronisation des secrets sont confirmés par l'utilisateur.

## Changements repris

Adaptateur payment_gateway.py, vérification serveur des sessions et transactions, unicité d'une transaction par commande, webhook signé, réconciliation périodique, choix de passerelle dans les tarifs, migrations additives et présence VPN de l'archive.
Saspay reste la valeur par défaut ; aucun choix enregistré n'est écrasé. Les commandes en cours conservent leur fournisseur.

## Préservation

Les fonctions GitHub absentes de l'archive sont conservées : renouvellement multi-mois avec contrôle de concurrence, suppression filtrée des revendeurs, guides MP4/YouTube et présentation des codes.
Aucun changement Android, version APK, tarif de base, configuration VPN, secret ou donnée client. Les modules saspay.py, config.py, security.py et plans.py sont inchangés.

## Triple vérification

1. Manifeste conforme, syntaxe Python valide et différences ciblées examinées.
2. 305 tests backend réussis, 3 tests supplémentaires réussis (transaction utilisée deux fois, secret manquant, présence VPN), 13 suites JavaScript réussies.
3. Garde de déploiement : référence reconnue, fichiers inconnus refusés ; aucun changement dans les fichiers protégés ci-dessus. Tests simulés uniquement, sur bases temporaires.

Le contrôle HTTPS public est bloqué par le proxy de cet environnement (`x-openai-site-blocked`). Aucune validation indépendante du webhook public n'est annoncée. Les paiements réels Orange Money/Moov depuis Barka restent à tester.

## Livraison

L'écriture GitHub a été refusée par la connexion (403 Resource not accessible by integration). Le navigateur disponible n'est pas connecté. Aucun fichier n'a été publié et aucun workflow distant n'a été lancé.
Le script de synchronisation crée une branche dédiée et y pousse un commit ; le workflow ajouté exécute uniquement les tests. Aucun déploiement VPS ni build APK n'est déclenché. Ne pas lancer l'ancien workflow APK pour cette synchronisation.

Après publication, examiner la branche `sync/alphapay-vps-reference`. Ne pas fusionner vers la branche de déploiement avant d'avoir adapté son ancien mécanisme de livraison, qui n'installe pas le nouveau module AlphaPay.
