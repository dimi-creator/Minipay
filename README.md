# MiniPay

Mini-système de paiement : comptes, soldes, paiements idempotents, historique.
Stack : Python 3.10+, Django, Django REST Framework, PostgreSQL.

## Installation
1. `python -m venv venv` puis `venv\Scripts\activate` (Windows) ou `source venv/bin/activate`
2. `pip install -r requirements.txt`
3. Créer la base : `psql -U postgres -c "CREATE DATABASE minipay;"`
4. Variables d'environnement (valeurs par défaut entre parenthèses) :
   DB_NAME (minipay), DB_USER (postgres), DB_PASSWORD (vide), DB_HOST (localhost), DB_PORT (5432)
   Option sans PostgreSQL : `DB_ENGINE=sqlite` (le test de concurrence est alors ignoré)
5. `python manage.py migrate`
6. `python manage.py runserver`

## Tests automatisés
`python manage.py test -v 2`
(PostgreSQL requis pour le test du scénario D : l'utilisateur doit pouvoir créer une base de test.)

## Test manuel (curl)
#IMPORTANT: ouvrez le terminal 1, faites: set DB_PASSWORD=........ (mot de passe postgreSQL), puis python manage.py runserver
terminal 2: Les commandes curl ci dessous sous CMD


# 1. Créer un compte
curl -X POST localhost:8000/accounts/ -H "Content-Type: application/json" -d "{\"owner\":\"Raoul\",\"balance\":100000}"
# 2. Payer 30 000 FCFA
curl -X POST localhost:8000/accounts/1/payments/ -H "Content-Type: application/json" -H "Idempotency-Key: abc-123" -d "{\"amount\":30000}"
# 3. Rejouer la même requête : 200, même référence, pas de second débit
# 4. Solde
curl localhost:8000/accounts/1/balance/
# 5. Payer un montant supérieur au solde (120 000 FCFA)
curl -X POST localhost:8000/accounts/1/payments/ -H "Content-Type: application/json" -H "Idempotency-Key: cbc-123" -d "{\"amount\":120000}" 
# 6. Détail d'un paiement
curl localhost:8000/payments/<reference>/
# 7. Historique
curl localhost:8000/accounts/1/payments/
# 8. paiements simultanés
start /b curl -s -X POST localhost:8000/accounts/1/payments/ -H "Content-Type: application/json" -H "Idempotency-Key: cbc-999" -d "{\"amount\":50000}" 
start /b curl -s -X POST localhost:8000/accounts/1/payments/ -H "Content-Type: application/json" -H "Idempotency-Key: cbc-111" -d "{\"amount\":40000}" 
# 9. Résultat attendu: un paiement en success et l'autre en failed(INSUFFICIENT_FUNDS) et en vérifiant la balance vous verrez un solde de 20000  si le 50000 est passé en prémier ou de 30000 si c'est 40000, mais jamais négatif. En dehors du test unitaire on peut tester les requetes simultannées avec un script dedié pour plus de fiabilité vu que curl prend quelques ms avant éxecution. 


## Codes de réponse
201 paiement créé | 200 rejeu idempotent | 422 solde insuffisant | 400 requête invalide | 404 introuvable | 500 erreur (rollback)