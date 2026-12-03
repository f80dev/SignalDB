-- Initialisation SignalDB
-- Exécuté automatiquement par l'image postgres UNIQUEMENT au premier démarrage
-- (c.-à-d. quand /var/lib/postgresql/data est vide).
-- Requêtes idempotentes : sans effet si le rôle / la base existent déjà.

-- Rôle applicatif
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'hhoareau') THEN
        ALTER ROLE hhoareau WITH LOGIN SUPERUSER CREATEDB CREATEROLE PASSWORD 'CHANGE_ME_DB_PASSWORD';
    ELSE
        CREATE ROLE hhoareau WITH LOGIN SUPERUSER CREATEDB CREATEROLE PASSWORD 'CHANGE_ME_DB_PASSWORD';
    END IF;
END
$$;

-- Base de données (CREATE DATABASE interdit dans un bloc DO -> \gexec)
SELECT 'CREATE DATABASE signaldb OWNER hhoareau'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'signaldb')
\gexec

-- Droits sur la base
GRANT ALL PRIVILEGES ON DATABASE signaldb TO hhoareau;
