--
-- PostgreSQL database dump
--

-- Dumped from database version 17.4 (Debian 17.4-1.pgdg120+2)
-- Dumped by pg_dump version 17.4

-- Started on 2025-10-05 09:56:44 UTC

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

DROP DATABASE "db_jobforgeek";
--
-- TOC entry 3441 (class 1262 OID 24576)
-- Name: db_jobforgeek; Type: DATABASE; Schema: -; Owner: postgres
--

CREATE DATABASE "db_jobforgeek" WITH TEMPLATE = template0 ENCODING = 'UTF8' LOCALE_PROVIDER = libc LOCALE = 'en_US.utf8';


ALTER DATABASE "db_jobforgeek" OWNER TO postgres;

\connect "db_jobforgeek"

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- TOC entry 221 (class 1259 OID 32948)
-- Name: Academie; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."Academie" (
    "idAcademie" integer NOT NULL,
    code text,
    nom character varying(30)
);


ALTER TABLE public."Academie" OWNER TO postgres;

--
-- TOC entry 231 (class 1259 OID 33117)
-- Name: Academie_idAcademie_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."Academie" ALTER COLUMN "idAcademie" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."Academie_idAcademie_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 220 (class 1259 OID 32943)
-- Name: Canton; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."Canton" (
    "idCanton" integer NOT NULL,
    code text,
    nom character varying(50)
);


ALTER TABLE public."Canton" OWNER TO postgres;

--
-- TOC entry 230 (class 1259 OID 33106)
-- Name: Canton_idCanton_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."Canton" ALTER COLUMN "idCanton" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."Canton_idCanton_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 237 (class 1259 OID 33262)
-- Name: CodeROME; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."CodeROME" (
    "ID" bigint NOT NULL,
    code character varying(10) NOT NULL,
    description character varying(500),
    "codeOGR" character varying(10)
);


ALTER TABLE public."CodeROME" OWNER TO postgres;

--
-- TOC entry 238 (class 1259 OID 33269)
-- Name: CodeROME_ID_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."CodeROME" ALTER COLUMN "ID" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."CodeROME_ID_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 219 (class 1259 OID 32938)
-- Name: Departement; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."Departement" (
    "idDepartement" integer NOT NULL,
    code text,
    nom character varying(30)
);


ALTER TABLE public."Departement" OWNER TO postgres;

--
-- TOC entry 229 (class 1259 OID 33095)
-- Name: Departement_idDepartement_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."Departement" ALTER COLUMN "idDepartement" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."Departement_idDepartement_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 223 (class 1259 OID 32962)
-- Name: EPCI; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."EPCI" (
    "idEPCI" integer NOT NULL,
    code text,
    nom character varying(100)
);


ALTER TABLE public."EPCI" OWNER TO postgres;

--
-- TOC entry 232 (class 1259 OID 33128)
-- Name: EPCI_idEPCI_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."EPCI" ALTER COLUMN "idEPCI" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."EPCI_idEPCI_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 224 (class 1259 OID 32967)
-- Name: GrilleDensite; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."GrilleDensite" (
    "idGrilleDensite" integer NOT NULL,
    valeur smallint,
    texte character varying(100)
);


ALTER TABLE public."GrilleDensite" OWNER TO postgres;

--
-- TOC entry 233 (class 1259 OID 33139)
-- Name: GrilleDensite_idGrilleDensite_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."GrilleDensite" ALTER COLUMN "idGrilleDensite" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."GrilleDensite_idGrilleDensite_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 225 (class 1259 OID 32972)
-- Name: NiveauEquipService; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."NiveauEquipService" (
    "idNiveauEquipService" integer NOT NULL,
    valeur double precision,
    texte character varying(100)
);


ALTER TABLE public."NiveauEquipService" OWNER TO postgres;

--
-- TOC entry 234 (class 1259 OID 33151)
-- Name: NiveauEquipService_idNiveauEquipService_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."NiveauEquipService" ALTER COLUMN "idNiveauEquipService" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."NiveauEquipService_idNiveauEquipService_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 217 (class 1259 OID 32816)
-- Name: Region; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."Region" (
    "idRegion" integer NOT NULL,
    code text,
    nom character varying(100) NOT NULL
);


ALTER TABLE public."Region" OWNER TO postgres;

--
-- TOC entry 227 (class 1259 OID 33073)
-- Name: Region_idRegion_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."Region" ALTER COLUMN "idRegion" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."Region_idRegion_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 226 (class 1259 OID 32977)
-- Name: TypeCommune; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."TypeCommune" (
    "idTypeCommune" integer NOT NULL,
    type character varying(4),
    texte character varying(100) NOT NULL
);


ALTER TABLE public."TypeCommune" OWNER TO postgres;

--
-- TOC entry 228 (class 1259 OID 33084)
-- Name: TypeCommune_idTypeCommune_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."TypeCommune" ALTER COLUMN "idTypeCommune" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."TypeCommune_idTypeCommune_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 222 (class 1259 OID 32953)
-- Name: Variable; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."Variable" (
    "idVariable" integer NOT NULL,
    "idVille" bigint NOT NULL,
    annee bigint,
    population bigint,
    densite double precision,
    "idGrilleDensite" bigint,
    "idNiveauEquipService" bigint,
    "tailleUniteUrbaine" double precision,
    "typeUniteUrbaine" smallint,
    "statutUniteUrbaine" character(1)
);


ALTER TABLE public."Variable" OWNER TO postgres;

--
-- TOC entry 236 (class 1259 OID 33205)
-- Name: Variable_idVariable_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."Variable" ALTER COLUMN "idVariable" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."Variable_idVariable_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 218 (class 1259 OID 32821)
-- Name: Ville; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public."Ville" (
    "idVille" integer NOT NULL,
    nom character varying(255) NOT NULL,
    "idTypeCommune" bigint,
    "idRegion" bigint,
    "idDepartement" bigint,
    "idCanton" bigint,
    "idAcademie" bigint,
    "idEPCI" bigint,
    "codePostal" character varying(6),
    "codeINSEE" character varying(6),
    "superficieHectare" bigint,
    "superficieKm2" bigint,
    "altitudeMoy" double precision,
    "altitudeMini" double precision,
    "altitudeMaxi" double precision,
    gentile character varying(255),
    "urlWikipedia" character varying(255),
    "urlVilledereve" character varying(255),
    "codePostaux" text,
    "latitudeMairie" character varying(255),
    "longitudeMairie" character varying(255),
    "latitudeCentre" character varying(255),
    "longitudeCentre" character varying(255),
    polygones text,
    "zoneEmploi" character varying(6),
    "codeINSEECentreZoneEmploi" character varying(6)
);


ALTER TABLE public."Ville" OWNER TO postgres;

--
-- TOC entry 235 (class 1259 OID 33162)
-- Name: Ville_idVille_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public."Ville" ALTER COLUMN "idVille" ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public."Ville_idVille_seq"
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- TOC entry 3269 (class 2606 OID 33122)
-- Name: Academie Academie_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Academie"
    ADD CONSTRAINT "Academie_pkey" PRIMARY KEY ("idAcademie");


--
-- TOC entry 3267 (class 2606 OID 33111)
-- Name: Canton Canton_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Canton"
    ADD CONSTRAINT "Canton_pkey" PRIMARY KEY ("idCanton");


--
-- TOC entry 3281 (class 2606 OID 33268)
-- Name: CodeROME CodeROME_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."CodeROME"
    ADD CONSTRAINT "CodeROME_pkey" PRIMARY KEY ("ID", code);


--
-- TOC entry 3265 (class 2606 OID 33100)
-- Name: Departement Departement_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Departement"
    ADD CONSTRAINT "Departement_pkey" PRIMARY KEY ("idDepartement");


--
-- TOC entry 3273 (class 2606 OID 33133)
-- Name: EPCI EPCI_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."EPCI"
    ADD CONSTRAINT "EPCI_pkey" PRIMARY KEY ("idEPCI");


--
-- TOC entry 3275 (class 2606 OID 33144)
-- Name: GrilleDensite GrilleDensite_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."GrilleDensite"
    ADD CONSTRAINT "GrilleDensite_pkey" PRIMARY KEY ("idGrilleDensite");


--
-- TOC entry 3277 (class 2606 OID 33156)
-- Name: NiveauEquipService NiveauEquipService_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."NiveauEquipService"
    ADD CONSTRAINT "NiveauEquipService_pkey" PRIMARY KEY ("idNiveauEquipService");


--
-- TOC entry 3261 (class 2606 OID 33078)
-- Name: Region Region_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Region"
    ADD CONSTRAINT "Region_pkey" PRIMARY KEY ("idRegion");


--
-- TOC entry 3279 (class 2606 OID 33089)
-- Name: TypeCommune TypeCommune_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."TypeCommune"
    ADD CONSTRAINT "TypeCommune_pkey" PRIMARY KEY ("idTypeCommune");


--
-- TOC entry 3271 (class 2606 OID 33212)
-- Name: Variable Variable_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Variable"
    ADD CONSTRAINT "Variable_pkey" PRIMARY KEY ("idVariable");


--
-- TOC entry 3263 (class 2606 OID 33175)
-- Name: Ville Ville_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Ville"
    ADD CONSTRAINT "Ville_pkey" PRIMARY KEY ("idVille");


--
-- TOC entry 3288 (class 2606 OID 33145)
-- Name: Variable Variable_idGrilleDensite_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Variable"
    ADD CONSTRAINT "Variable_idGrilleDensite_fkey" FOREIGN KEY ("idGrilleDensite") REFERENCES public."GrilleDensite"("idGrilleDensite") ON DELETE CASCADE;


--
-- TOC entry 3289 (class 2606 OID 33157)
-- Name: Variable Variable_idNiveauEquipService_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Variable"
    ADD CONSTRAINT "Variable_idNiveauEquipService_fkey" FOREIGN KEY ("idNiveauEquipService") REFERENCES public."NiveauEquipService"("idNiveauEquipService") ON DELETE CASCADE;


--
-- TOC entry 3290 (class 2606 OID 33176)
-- Name: Variable Variable_idVille_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Variable"
    ADD CONSTRAINT "Variable_idVille_fkey" FOREIGN KEY ("idVille") REFERENCES public."Ville"("idVille") ON DELETE CASCADE;


--
-- TOC entry 3282 (class 2606 OID 33123)
-- Name: Ville Ville_idAcademie_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Ville"
    ADD CONSTRAINT "Ville_idAcademie_fkey" FOREIGN KEY ("idAcademie") REFERENCES public."Academie"("idAcademie") ON DELETE CASCADE;


--
-- TOC entry 3283 (class 2606 OID 33112)
-- Name: Ville Ville_idCanton_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Ville"
    ADD CONSTRAINT "Ville_idCanton_fkey" FOREIGN KEY ("idCanton") REFERENCES public."Canton"("idCanton") ON DELETE CASCADE;


--
-- TOC entry 3284 (class 2606 OID 33101)
-- Name: Ville Ville_idDepartement_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Ville"
    ADD CONSTRAINT "Ville_idDepartement_fkey" FOREIGN KEY ("idDepartement") REFERENCES public."Departement"("idDepartement") ON DELETE CASCADE;


--
-- TOC entry 3285 (class 2606 OID 33134)
-- Name: Ville Ville_idEPCI_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Ville"
    ADD CONSTRAINT "Ville_idEPCI_fkey" FOREIGN KEY ("idEPCI") REFERENCES public."EPCI"("idEPCI") ON DELETE CASCADE;


--
-- TOC entry 3286 (class 2606 OID 33079)
-- Name: Ville Ville_idRegion_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Ville"
    ADD CONSTRAINT "Ville_idRegion_fkey" FOREIGN KEY ("idRegion") REFERENCES public."Region"("idRegion") ON DELETE CASCADE;


--
-- TOC entry 3287 (class 2606 OID 33090)
-- Name: Ville Ville_idTypeCommune_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public."Ville"
    ADD CONSTRAINT "Ville_idTypeCommune_fkey" FOREIGN KEY ("idTypeCommune") REFERENCES public."TypeCommune"("idTypeCommune") ON DELETE CASCADE;



CREATE TABLE IF NOT EXISTS "CategorieNote" (
  "idCategorieNote" SERIAL PRIMARY KEY,
  "nom" TEXT NOT NULL UNIQUE  -- ex: "Culture", "Dynamisme", "Sécurité", etc.
);

-- 2) Scores par ville et par année
CREATE TABLE IF NOT EXISTS "ScoreVille" (
  "idScore" BIGSERIAL PRIMARY KEY,
  "idVille" INTEGER NOT NULL REFERENCES "Ville"("idVille") ON DELETE CASCADE,
  "idCategorieNote" INTEGER NOT NULL REFERENCES "CategorieNote"("idCategorieNote") ON DELETE CASCADE,
  "annee" INTEGER NOT NULL,
  "note_nationale" NUMERIC(5,2),
  "note_similaire" NUMERIC(5,2),
  "note_locale"    NUMERIC(5,2),
  "note_globale"   NUMERIC(5,2),
  CONSTRAINT scoreville_uk UNIQUE ("idVille","idCategorieNote","annee")
);


-- Completed on 2025-10-05 09:56:45 UTC

--
-- PostgreSQL database dump complete
--

