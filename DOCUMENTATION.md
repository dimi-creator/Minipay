# Fonctionnement et choix techniques

## Modèle
- Account(owner, balance) : solde en entier (FCFA sans centimes), jamais de float.
- Payment(reference UUID unique, account, idempotency_key, amount, status, failure_reason).
- Statuts : PENDING -> SUCCESS ou FAILED.

## Garanties
| Exigence | Mécanisme |
|---|---|
| Solde jamais négatif | Contrôle métier + CheckConstraint(balance >= 0) en base |
| Référence unique | UUID4 avec contrainte UNIQUE |
| Pas de double débit (rejeu) | Clé d'idempotence (header Idempotency-Key), UNIQUE(account, key), vérifiée sous verrou |
| Demandes simultanées | transaction.atomic + select_for_update sur le compte (sérialisation par compte) |
| Erreur en cours de traitement | Rollback complet : ni débit, ni paiement orphelin |
| Précision des montants | BigIntegerField |

## Choix
- Le verrou est posé avant la vérification d'idempotence, ce qui rend sûres même deux requêtes identiques simultanées.
- Un paiement refusé pour solde insuffisant est conservé en FAILED (traçabilité) et renvoie 422.
- PostgreSQL est utilisé car SQLite ne supporte pas les verrous de ligne.

## Limites / améliorations possibles
- Authentification, pagination de l'historique, journal d'écritures (ledger), enregistrement d'un paiement FAILED après un rollback technique.