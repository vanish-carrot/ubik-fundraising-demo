-- Segments de la base d'analyse, sous forme de vues.
-- Un segment ne contient que des identifiants aléatoires
-- la cible d'une campagne se calcule sans nom ni e-mail. 
-- La correspondance avec les personnes n'existe que dans Odoo (champ ref).
-- Appliqué par l'utilisateur analytics. CREATE OR REPLACE permet de
-- réappliquer le fichier sans erreur

-- Donateur·rices ponctuel·les un seul don. 
-- Cible d'une campagne qui invite à passer au don régulier.
-- Le refus de consentement n'est pas filtré ici, la liste noire
-- d'Odoo l'applique au moment de l'envoi.
CREATE OR REPLACE VIEW one_time_donors AS
SELECT donor_id
FROM donor_totals
WHERE donation_count = 1;
CREATE OR REPLACE VIEW one_time_donors AS
SELECT donor_id
FROM donor_totals
WHERE donation_count = 1;