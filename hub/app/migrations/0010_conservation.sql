-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Réserve le stockage de la métadonnée des dossiers portables antérieurs.
-- Les bases Bordeaux déjà migrées à la version 10 ont cette colonne.
ALTER TABLE dossiers ADD COLUMN macro_refaite TEXT;
