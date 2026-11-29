#!/usr/bin/env bash
##############################
# Initialisation de PostgreSQL
# Ne tourne qu'une seule fois, au premier démarrage, quand le volume pgdata est vide.
# Il doit rester exécutable (chmod +x). Sinon, l'image le charge dans son propre shell au lieu de l'exécuter.
# Il crée les deux utilisateurs et les deux bases décrits dans compose.yaml.
# Pour le rejouer : sudo docker compose down -v, puis sudo docker compose up -d db. Attention ! Ça efface toutes les données. Puis, sudo docker compose exec db psql -U postgres -d postgres -c "\l"
##############################
set -euo pipefail

# Les variables psql protègent contre l'injection SQL.
# Les utilisateurs n'ont aucun privilège : ni super-utilisateur, ni création de base ou d'utilisateur
# Par défaut, tout utilisateur peut se connecter à toute base.
# Le REVOKE retire ce droit : chaque utilisateur n'ouvre que sa base.
psql -v ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname postgres \
  -v odoo_user="$ODOO_DB_USER" \
  -v odoo_password="$ODOO_DB_PASSWORD" \
  -v odoo_db="$ODOO_DB_NAME" \
  -v analytics_user="$ANALYTICS_DB_USER" \
  -v analytics_password="$ANALYTICS_DB_PASSWORD" \
  -v analytics_db="$ANALYTICS_DB_NAME" \
  <<'EOSQL'
CREATE ROLE :"odoo_user" WITH LOGIN PASSWORD :'odoo_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE ROLE :"analytics_user" WITH LOGIN PASSWORD :'analytics_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE :"odoo_db" OWNER :"odoo_user" ENCODING 'UTF8' LC_COLLATE 'C' TEMPLATE template0;
CREATE DATABASE :"analytics_db" OWNER :"analytics_user" ENCODING 'UTF8' TEMPLATE template0;
REVOKE CONNECT, TEMPORARY ON DATABASE :"odoo_db" FROM PUBLIC;
REVOKE CONNECT, TEMPORARY ON DATABASE :"analytics_db" FROM PUBLIC;
EOSQL

# Odoo installe pg_trgm seulement quand il crée sa base lui-même.
# Ici, la base est créée à l'avance, et l'utilisateur odoo n'a pas le droit d'installer une extension.
psql -v ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname "$ODOO_DB_NAME" \
  <<'EOSQL'
CREATE EXTENSION IF NOT EXISTS pg_trgm;
EOSQL