-- SPDX-License-Identifier: AGPL-3.0-or-later
ALTER TABLE dossiers ADD COLUMN configuration_placenta TEXT
    CHECK (configuration_placenta IN ('singleton', 'bcba_separes', 'bcba_fusionnes', 'mcba', 'mcma'));
