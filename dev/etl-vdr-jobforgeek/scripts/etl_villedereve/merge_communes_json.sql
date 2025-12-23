-- =====================================================
-- MERGE COMMUNES / VILLE / GRILLE DENSITE / VARIABLES
-- Année courante : current_setting('app.year')
-- =====================================================

SET CONSTRAINTS ALL DEFERRED;

-- =========================
-- 1) STAGING depuis stg_commune_json
-- =========================
DROP TABLE IF EXISTS stg_clean_json;
CREATE TEMP TABLE stg_clean_json AS
WITH rows AS (
  SELECT
    CASE
      WHEN jsonb_typeof(s.doc) = 'object' AND (s.doc ? 'data') THEN s.doc->'data'
      WHEN jsonb_typeof(s.doc) = 'array' THEN s.doc
      ELSE jsonb_build_array(s.doc)
    END AS arr
  FROM stg_commune_json s
  WHERE s.batch_year = current_setting('app.year')::int
)
SELECT t.*
FROM rows r
CROSS JOIN LATERAL jsonb_to_recordset(r.arr) AS t(
    code_insee           text,
    nom_standard         text,
    typecom              text,
    typecom_texte        text,
    reg_code             text,
    reg_nom              text,
    dep_code             text,
    dep_nom              text,
    canton_code          text,
    canton_nom           text,
    epci_code            text,
    epci_nom             text,
    code_postal          text,
    codes_postaux        text,
    academie_code        text,
    academie_nom         text,
    zone_emploi          text,
    code_insee_centre_zone_emploi   text,
    population           bigint,
    superficie_hectare   bigint,
    superficie_km2       bigint,
    densite              double precision,
    altitude_moyenne     double precision,
    altitude_minimale    double precision,
    altitude_maximale    double precision,
    latitude_mairie      text,
    longitude_mairie     text,
    latitude_centre      text,
    longitude_centre     text,
    polygone             text,
    grille_densite       text,
    gentile              text,
    url_wikipedia        text,
    url_villedereve      text
);

CREATE INDEX IF NOT EXISTS stg_clean_json_code_idx ON stg_clean_json(code_insee);
ANALYZE stg_clean_json;

-- =========================
-- 2) Référentiels mini (région / département / canton / académie / EPCI / type commune)
-- =========================

CREATE TEMP TABLE t_region  (code text PRIMARY KEY, nom text) ON COMMIT DROP;
CREATE TEMP TABLE t_dept    (code text PRIMARY KEY, nom text) ON COMMIT DROP;
CREATE TEMP TABLE t_canton  (code text PRIMARY KEY, nom text) ON COMMIT DROP;
CREATE TEMP TABLE t_academie(code text PRIMARY KEY, nom text) ON COMMIT DROP;
CREATE TEMP TABLE t_epci    (code text PRIMARY KEY, nom text) ON COMMIT DROP;
CREATE TEMP TABLE t_typecom (type text PRIMARY KEY, texte text) ON COMMIT DROP;

INSERT INTO t_region
SELECT DISTINCT reg_code, reg_nom
FROM stg_clean_json
WHERE reg_code IS NOT NULL;

INSERT INTO t_dept
SELECT DISTINCT dep_code, dep_nom
FROM stg_clean_json
WHERE dep_code IS NOT NULL;

INSERT INTO t_canton
SELECT DISTINCT canton_code, canton_nom
FROM stg_clean_json
WHERE canton_code IS NOT NULL;

INSERT INTO t_academie
SELECT DISTINCT academie_code, academie_nom
FROM stg_clean_json
WHERE academie_code IS NOT NULL;

INSERT INTO t_epci
SELECT epci_code AS code,
       MIN(NULLIF(TRIM(epci_nom), '')) AS nom
FROM stg_clean_json
WHERE epci_code IS NOT NULL
GROUP BY epci_code;

INSERT INTO t_typecom
SELECT DISTINCT typecom, typecom_texte
FROM stg_clean_json
WHERE typecom IS NOT NULL;

-- Upsert référentiels permanents
INSERT INTO public."Region"(code, nom)
SELECT code, nom FROM t_region
ON CONFLICT (code) DO UPDATE
SET nom = EXCLUDED.nom;

INSERT INTO public."Departement"(code, nom)
SELECT code, nom FROM t_dept
ON CONFLICT (code) DO UPDATE
SET nom = EXCLUDED.nom;

INSERT INTO public."Canton"(code, nom)
SELECT code, nom FROM t_canton
ON CONFLICT (code) DO UPDATE
SET nom = EXCLUDED.nom;

INSERT INTO public."Academie"(code, nom)
SELECT code, nom FROM t_academie
ON CONFLICT (code) DO UPDATE
SET nom = EXCLUDED.nom;

INSERT INTO public."EPCI"(code, nom)
SELECT code, nom FROM t_epci
ON CONFLICT (code) DO UPDATE
SET nom = EXCLUDED.nom;

INSERT INTO public."TypeCommune"(type, texte)
SELECT type, COALESCE(NULLIF(texte, ''), type)
FROM t_typecom
ON CONFLICT (type) DO UPDATE
SET texte = COALESCE(EXCLUDED.texte, public."TypeCommune".texte);

-- Maps techniques (code -> id)
DROP TABLE IF EXISTS map_region;
CREATE TEMP TABLE map_region AS
SELECT r."idRegion" AS id, r.code
FROM public."Region" r
JOIN t_region t ON t.code = r.code;

DROP TABLE IF EXISTS map_dept;
CREATE TEMP TABLE map_dept AS
SELECT d."idDepartement" AS id, d.code
FROM public."Departement" d
JOIN t_dept t ON t.code = d.code;

DROP TABLE IF EXISTS map_canton;
CREATE TEMP TABLE map_canton AS
SELECT c."idCanton" AS id, c.code
FROM public."Canton" c
JOIN t_canton t ON t.code = c.code;

DROP TABLE IF EXISTS map_academie;
CREATE TEMP TABLE map_academie AS
SELECT a."idAcademie" AS id, a.code
FROM public."Academie" a
JOIN t_academie t ON t.code = a.code;

DROP TABLE IF EXISTS map_epci;
CREATE TEMP TABLE map_epci AS
SELECT e."idEPCI" AS id, e.code
FROM public."EPCI" e
JOIN t_epci t ON t.code = e.code;

DROP TABLE IF EXISTS map_type;
CREATE TEMP TABLE map_type AS
SELECT tc."idTypeCommune" AS id, tc.type
FROM public."TypeCommune" tc
JOIN t_typecom t ON t.type = tc.type;

-- =========================
-- 3) Upsert VILLE (fallback nom si vide)
-- =========================

WITH v_src AS (
  SELECT
    NULLIF(TRIM(code_insee), '') AS code_insee,
    NULLIF(nom_standard, '')     AS nom_standard,
    typecom,
    reg_code, dep_code, canton_code, academie_code, epci_code,
    code_postal, codes_postaux, zone_emploi, code_insee_centre_zone_emploi,
    gentile, url_wikipedia, url_villedereve,
    latitude_mairie, longitude_mairie,
    latitude_centre, longitude_centre,
    polygone,
    superficie_hectare, superficie_km2,
    altitude_moyenne, altitude_minimale, altitude_maximale
  FROM stg_clean_json
),
v_clean AS (
  SELECT
    code_insee,
    COALESCE(nom_standard, 'INSEE ' || code_insee) AS nom_standard,
    typecom,
    reg_code, dep_code, canton_code, academie_code, epci_code,
    code_postal, codes_postaux, zone_emploi, code_insee_centre_zone_emploi,
    gentile, url_wikipedia, url_villedereve,
    latitude_mairie, longitude_mairie,
    latitude_centre, longitude_centre,
    polygone,
    superficie_hectare, superficie_km2,
    altitude_moyenne, altitude_minimale, altitude_maximale
  FROM v_src
  WHERE code_insee IS NOT NULL
)
INSERT INTO public."Ville"(
  "nom",
  "idTypeCommune",
  "idRegion",
  "idDepartement",
  "idCanton",
  "idAcademie",
  "idEPCI",
  "codePostal",
  "codePostaux",
  "zoneEmploi",
  "codeINSEECentreZoneEmploi",
  "codeINSEE",
  "superficieHectare",
  "superficieKm2",
  "altitudeMoy",
  "altitudeMini",
  "altitudeMaxi",
  gentile,
  "urlWikipedia",
  "urlVilledereve",
  "latitudeMairie",
  "longitudeMairie",
  "latitudeCentre",
  "longitudeCentre",
  polygones
)
SELECT
  v.nom_standard,
  mt.id,
  mr.id,
  md.id,
  mc.id,
  ma.id,
  me.id,
  v.code_postal,
  v.codes_postaux,
  v.zone_emploi,
  v.code_insee_centre_zone_emploi,
  v.code_insee,
  NULLIF(v.superficie_hectare, 0),
  NULLIF(v.superficie_km2, 0),
  v.altitude_moyenne,
  v.altitude_minimale,
  v.altitude_maximale,
  v.gentile,
  v.url_wikipedia,
  v.url_villedereve,
  v.latitude_mairie,
  v.longitude_mairie,
  v.latitude_centre,
  v.longitude_centre,
  v.polygone
FROM v_clean v
LEFT JOIN map_type   mt ON mt.type = v.typecom
LEFT JOIN map_region mr ON mr.code = v.reg_code
LEFT JOIN map_dept   md ON md.code = v.dep_code
LEFT JOIN map_canton mc ON mc.code = v.canton_code
LEFT JOIN map_academie ma ON ma.code = v.academie_code
LEFT JOIN map_epci   me ON me.code = v.epci_code
ON CONFLICT ("codeINSEE") DO UPDATE SET
  "nom"               = EXCLUDED."nom",
  "idTypeCommune"     = COALESCE(EXCLUDED."idTypeCommune", public."Ville"."idTypeCommune"),
  "idRegion"          = COALESCE(EXCLUDED."idRegion",      public."Ville"."idRegion"),
  "idDepartement"     = COALESCE(EXCLUDED."idDepartement", public."Ville"."idDepartement"),
  "idCanton"          = COALESCE(EXCLUDED."idCanton",      public."Ville"."idCanton"),
  "idAcademie"        = COALESCE(EXCLUDED."idAcademie",    public."Ville"."idAcademie"),
  "idEPCI"            = COALESCE(EXCLUDED."idEPCI",        public."Ville"."idEPCI"),
  "codePostal"        = EXCLUDED."codePostal",
  "codePostaux"       = EXCLUDED."codePostaux",
  "zoneEmploi"        = EXCLUDED."zoneEmploi",
  "codeINSEECentreZoneEmploi" = EXCLUDED."codeINSEECentreZoneEmploi",
  "superficieHectare" = EXCLUDED."superficieHectare",
  "superficieKm2"     = EXCLUDED."superficieKm2",
  "altitudeMoy"       = EXCLUDED."altitudeMoy",
  "altitudeMini"      = EXCLUDED."altitudeMini",
  "altitudeMaxi"      = EXCLUDED."altitudeMaxi",
  gentile             = EXCLUDED.gentile,
  "urlWikipedia"      = EXCLUDED."urlWikipedia",
  "urlVilledereve"    = EXCLUDED."urlVilledereve",
  "latitudeMairie"    = EXCLUDED."latitudeMairie",
  "longitudeMairie"   = EXCLUDED."longitudeMairie",
  "latitudeCentre"    = EXCLUDED."latitudeCentre",
  "longitudeCentre"   = EXCLUDED."longitudeCentre",
  polygones           = EXCLUDED.polygones;

-- =========================
-- 4) Grille Densité : Map + référentiel fixe
-- =========================

-- Réserver 0 pour le libellé vide dans la map
INSERT INTO public."GrilleDensiteMap"(k, val, texte)
VALUES ('', 0, '')
ON CONFLICT (k) DO NOTHING;

-- Upsert incrémental des libellés bruts vus dans le JSON
WITH dedup AS (
  SELECT DISTINCT
    COALESCE(grille_densite, '')                        AS texte_src,
    lower(trim(unaccent(COALESCE(grille_densite, '')))) AS k_norm
  FROM stg_clean_json
),
new_keys AS (
  SELECT d.k_norm, d.texte_src
  FROM dedup d
  LEFT JOIN public."GrilleDensiteMap" m ON m.k = d.k_norm
  WHERE m.k IS NULL
),
assigned_new AS (
  SELECT
    nk.k_norm,
    nk.texte_src,
    (COALESCE((SELECT MAX(val) FROM public."GrilleDensiteMap"), 0)
     + ROW_NUMBER() OVER (ORDER BY nk.k_norm))::smallint AS val
  FROM new_keys nk
)
INSERT INTO public."GrilleDensiteMap"(k, val, texte)
SELECT k_norm, val, texte_src
FROM assigned_new
ON CONFLICT (k) DO NOTHING;

-- Référentiel métier fixe (0..7)
INSERT INTO public."GrilleDensite"(valeur, texte) VALUES
  (0, ''),
  (1, 'Bourgs ruraux'),
  (2, 'Ceintures urbaines'),
  (3, 'Centres urbains intermédiaires'),
  (4, 'Grands centres urbains'),
  (5, 'Petites villes'),
  (6, 'Rural à habitat dispersé'),
  (7, 'Rural à habitat très dispersé')
ON CONFLICT (valeur) DO UPDATE
SET texte = EXCLUDED.texte;

-- Map densité (valeur -> idGrille)
DROP TABLE IF EXISTS map_grille;
CREATE TEMP TABLE map_grille AS
SELECT "idGrilleDensite" AS id, valeur
FROM public."GrilleDensite";

-- =========================
-- 5) Source VARIABLE (population, densité, idGrille) + numérotation batch
-- =========================

DROP TABLE IF EXISTS t_var_src;
CREATE TEMP TABLE t_var_src AS
WITH src AS (
  SELECT
    s.*,
    lower(trim(unaccent(COALESCE(s.grille_densite, '')))) AS k_norm
  FROM stg_clean_json s
),
resolved AS (
  SELECT
    v."idVille"                               AS idVille,
    current_setting('app.year')::int          AS annee,
    NULLIF(src.population, 0)::bigint         AS population,
    NULLIF(src.densite::double precision,0.0) AS densite,
    m.val                                     AS val_resolue
  FROM src
  JOIN public."Ville" v
    ON v."codeINSEE" = TRIM(src.code_insee)
  LEFT JOIN public."GrilleDensiteMap" m
    ON m.k = src.k_norm
)
SELECT
  r.idVille,
  r.annee,
  r.population,
  r.densite,
  mg.id AS idGrille
FROM resolved r
LEFT JOIN map_grille mg
  ON mg.valeur = r.val_resolue;

DROP TABLE IF EXISTS t_var_src_num;
CREATE TEMP TABLE t_var_src_num AS
SELECT
  idVille,
  annee,
  population,
  densite,
  idGrille,
  row_number() OVER (ORDER BY idVille) AS rn
FROM t_var_src;

CREATE INDEX IF NOT EXISTS t_var_src_num_rn_idx ON t_var_src_num(rn);
