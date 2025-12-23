-- ===========================================
--  db_jobforgeek 
--  Version idempotente / Kubernetes Job (2025-11)
-- ===========================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- === Référentiels principaux ===

CREATE TABLE IF NOT EXISTS public."Region" (
    "idRegion" SERIAL PRIMARY KEY,
    code TEXT,
    nom VARCHAR(100) NOT NULL
);
COMMENT ON TABLE public."Region" IS 'Régions administratives françaises (niveau NUTS 2)';
COMMENT ON COLUMN public."Region".code IS 'Code INSEE ou code région (ex: 84, 93...)';
COMMENT ON COLUMN public."Region".nom IS 'Nom officiel de la région';

CREATE TABLE IF NOT EXISTS public."Departement" (
    "idDepartement" SERIAL PRIMARY KEY,
    code TEXT,
    nom VARCHAR(30)
);
COMMENT ON TABLE public."Departement" IS 'Départements français rattachés à une région';

CREATE TABLE IF NOT EXISTS public."Canton" (
    "idCanton" SERIAL PRIMARY KEY,
    code TEXT,
    nom VARCHAR(50)
);
COMMENT ON TABLE public."Canton" IS 'Cantons (ancienne division administrative)';

CREATE TABLE IF NOT EXISTS public."Academie" (
    "idAcademie" SERIAL PRIMARY KEY,
    code TEXT,
    nom VARCHAR(30)
);
COMMENT ON TABLE public."Academie" IS 'Académies scolaires (Éducation nationale)';

CREATE TABLE IF NOT EXISTS public."EPCI" (
    "idEPCI" SERIAL PRIMARY KEY,
    code TEXT,
    nom VARCHAR(100)
);
COMMENT ON TABLE public."EPCI" IS 'Établissements publics de coopération intercommunale (EPCI)';

CREATE TABLE IF NOT EXISTS public."NiveauEquipService" (
    "idNiveauEquipService" SERIAL PRIMARY KEY,
    valeur DOUBLE PRECISION,
    texte VARCHAR(100)
);
COMMENT ON TABLE public."NiveauEquipService" IS 'Niveau d’équipement en services pour les communes';

CREATE TABLE IF NOT EXISTS public."TypeCommune" (
    "idTypeCommune" SERIAL PRIMARY KEY,
    type VARCHAR(4),
    texte VARCHAR(100) NOT NULL
);
COMMENT ON TABLE public."TypeCommune" IS 'Typologie des communes (urbaine, rurale, etc.)';

-- === Villes ===

CREATE TABLE IF NOT EXISTS public."Ville" (
    "idVille" SERIAL PRIMARY KEY,
    nom VARCHAR(255) NOT NULL,
    "idTypeCommune" INTEGER REFERENCES public."TypeCommune"("idTypeCommune") ON DELETE SET NULL,
    "idRegion" INTEGER REFERENCES public."Region"("idRegion") ON DELETE SET NULL,
    "idDepartement" INTEGER REFERENCES public."Departement"("idDepartement") ON DELETE SET NULL,
    "idCanton" INTEGER REFERENCES public."Canton"("idCanton") ON DELETE SET NULL,
    "idAcademie" INTEGER REFERENCES public."Academie"("idAcademie") ON DELETE SET NULL,
    "idEPCI" INTEGER REFERENCES public."EPCI"("idEPCI") ON DELETE SET NULL,
    "codePostal" VARCHAR(6),
    "codeINSEE" VARCHAR(6),
    "superficieHectare" BIGINT,
    "superficieKm2" BIGINT,
    "altitudeMoy" DOUBLE PRECISION,
    "altitudeMini" DOUBLE PRECISION,
    "altitudeMaxi" DOUBLE PRECISION,
    gentile VARCHAR(255),
    "urlWikipedia" VARCHAR(255),
    "urlVilledereve" VARCHAR(255),
    "codePostaux" TEXT,
    "latitudeMairie" VARCHAR(255),
    "longitudeMairie" VARCHAR(255),
    "latitudeCentre" VARCHAR(255),
    "longitudeCentre" VARCHAR(255),
    polygones TEXT,
    "zoneEmploi" VARCHAR(6),
    "codeINSEECentreZoneEmploi" VARCHAR(6)
);
COMMENT ON TABLE public."Ville" IS 'Communes françaises avec informations géographiques, démographiques et liens open data';
COMMENT ON COLUMN public."Ville"."codeINSEE" IS 'Code INSEE unique à 5 ou 6 chiffres';
COMMENT ON COLUMN public."Ville".polygones IS 'Données géographiques (GeoJSON / texte brut)';

CREATE INDEX IF NOT EXISTS idx_ville_codeinsee ON public."Ville"("codeINSEE");

-- === Codes ROME ===

CREATE TABLE IF NOT EXISTS public."CodeROME" (
    "ID" BIGSERIAL PRIMARY KEY,
    code VARCHAR(10) NOT NULL,
    description VARCHAR(500),
    "codeOGR" VARCHAR(10)
);
COMMENT ON TABLE public."CodeROME" IS 'Codes ROME (Répertoire Opérationnel des Métiers et Emplois)';
COMMENT ON COLUMN public."CodeROME".code IS 'Code ROME ex: M1607 (Maintenance automobile)';

-- Tables persistantes de grille de densité
CREATE TABLE IF NOT EXISTS public."GrilleDensite"(
  "idGrilleDensite" serial PRIMARY KEY,
  valeur smallint UNIQUE NOT NULL,
  texte  text
);

-- === Variables ===

CREATE TABLE IF NOT EXISTS public."Variable" (
    "idVariable" SERIAL PRIMARY KEY,
    "idVille" INTEGER NOT NULL REFERENCES public."Ville"("idVille") ON DELETE CASCADE,
    annee BIGINT,
    population BIGINT,
    densite DOUBLE PRECISION,
    "idGrilleDensite" INTEGER REFERENCES public."GrilleDensite"("idGrilleDensite") ON DELETE SET NULL,
    "idNiveauEquipService" INTEGER REFERENCES public."NiveauEquipService"("idNiveauEquipService") ON DELETE SET NULL,
    "tailleUniteUrbaine" DOUBLE PRECISION,
    "typeUniteUrbaine" SMALLINT,
    "statutUniteUrbaine" CHAR(1)
);
COMMENT ON TABLE public."Variable" IS 'Variables quantitatives par commune (population, densité, unité urbaine, etc.)';
COMMENT ON COLUMN public."Variable".annee IS 'Année de la mesure ou du recensement';
COMMENT ON COLUMN public."Variable".population IS 'Population totale';

CREATE INDEX IF NOT EXISTS idx_variable_annee ON public."Variable"("annee");

-- === Notes et scores ===

CREATE TABLE IF NOT EXISTS public."CategorieNote" (
  "idCategorieNote" SERIAL PRIMARY KEY,
  "nom" TEXT NOT NULL UNIQUE
);
COMMENT ON TABLE public."CategorieNote" IS 'Catégories de notation (Culture, Dynamisme, Sécurité, etc.)';

CREATE TABLE IF NOT EXISTS public."ScoreVille" (
  "idScore" BIGSERIAL PRIMARY KEY,
  "idVille" INTEGER NOT NULL REFERENCES public."Ville"("idVille") ON DELETE CASCADE,
  "idCategorieNote" INTEGER NOT NULL REFERENCES public."CategorieNote"("idCategorieNote") ON DELETE CASCADE,
  "annee" INTEGER NOT NULL,
  "note_nationale" NUMERIC(5,2),
  "note_similaire" NUMERIC(5,2),
  "note_locale"    NUMERIC(5,2),
  "note_globale"   NUMERIC(5,2),
  CONSTRAINT scoreville_uk UNIQUE ("idVille","idCategorieNote","annee")
);
COMMENT ON TABLE public."ScoreVille" IS 'Notes attribuées par ville et par catégorie pour une année donnée';
COMMENT ON COLUMN public."ScoreVille".note_globale IS 'Note moyenne pondérée de la catégorie';

CREATE INDEX IF NOT EXISTS idx_scoreville_annee ON public."ScoreVille"("annee");

-- Index sur les référentiels
CREATE UNIQUE INDEX IF NOT EXISTS region_code_uidx
  ON public."Region"(code);

CREATE UNIQUE INDEX IF NOT EXISTS departement_code_uidx
  ON public."Departement"(code);

CREATE UNIQUE INDEX IF NOT EXISTS canton_code_uidx
  ON public."Canton"(code);

CREATE UNIQUE INDEX IF NOT EXISTS academie_code_uidx
  ON public."Academie"(code);

CREATE UNIQUE INDEX IF NOT EXISTS epci_code_uidx
  ON public."EPCI"(code);

CREATE UNIQUE INDEX IF NOT EXISTS typecommune_type_uidx
  ON public."TypeCommune"(type);

-- Index pour ON CONFLICT
CREATE UNIQUE INDEX IF NOT EXISTS ville_codeinsee_uidx
  ON public."Ville"("codeINSEE");

CREATE UNIQUE INDEX IF NOT EXISTS variable_ville_annee_uidx
  ON public."Variable"("idVille", annee);

-- Extension texte
CREATE EXTENSION IF NOT EXISTS unaccent;



CREATE TABLE IF NOT EXISTS public."GrilleDensiteMap"(
  k      text PRIMARY KEY,
  val    smallint NOT NULL UNIQUE,
  texte  text
);


GRANT USAGE ON SCHEMA public TO jobuser;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO jobuser;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO jobuser;


-- === FIN ===
