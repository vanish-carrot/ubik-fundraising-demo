-- ##############################
-- Schéma de la base d'analyse (ubik_analytics)
-- Le pipeline y range les dons pour la segmentation et les rapports.
-- RGPD : basé sur une stratégie de conception Privacy by Design (RGPD, article 25)
-- Cette base ne contient ni nom ni e-mail. Chaque personne y est représentée par un identifiant aléatoire.
-- Ce fichier est appliqué une seule fois, par l'utilisateur analytics, en dehors des scripts d'init de PostgreSQL : analytics est ainsi propriétaire des tables.
-- Il n'utilise pas IF NOT EXISTS : pour une table ou un index, cette option ferait passer une seconde exécution avec une simple notice, même si la structure existante diffère.
-- Sans elle, la seconde exécution échoue. Toute modification du schéma passe par un nouveau fichier numéroté (02-..., 03-...).
-- ##############################
CREATE TABLE donors (
    donor_id uuid PRIMARY KEY
);

CREATE TABLE donations (
    -- Identifiant fourni par la source, en clé primaire : charger deux fois le même don provoque une erreur. Eviter les doublons.
    donation_id text PRIMARY KEY,
    -- Pas de suppression en cascade : supprimer une personne qui a encore des dons provoque une erreur.
    donor_id uuid NOT NULL REFERENCES donors (donor_id),
    amount_cents integer NOT NULL CHECK (amount_cents > 0),
    donated_at date NOT NULL
);

CREATE INDEX donations_donor_id_idx ON donations (donor_id);

CREATE VIEW donor_totals AS
SELECT
    donor_id,
    count(*) AS donation_count,
    sum(amount_cents) AS total_cents
FROM donations
GROUP BY donor_id;