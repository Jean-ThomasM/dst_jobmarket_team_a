from fastapi import FastAPI, Query, HTTPException
from contextlib import contextmanager
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from typing import Optional
import psycopg2
import os
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
import json

GOLD_SCHEMA = os.environ.get("PG_SCHEMA_GOLD", "ft_gold")
GOLD_OFFRE_TABLE = f"{GOLD_SCHEMA}.offre"

# Catégories VDR à exposer (orthographes exactes)
VDR_CATEGORIES = [
    "Accessibilité & transport",
    "Climat en 2050",
    "Dynamisme",
    "Coût de la vie",
    "Qualité de vie",
    "Sport",
    "Santé",
    "Education",
    "Loisirs",
]


api = FastAPI(
    title="JobForGeek API",
    description="API pour le projet JoBMarket",
    version="production v1.0.1b",
    root_path="/api"
)

# Configuration CORS pour autoriser la connexion via l'ingress
origins = [
    "http://jobforgeek.local",  # frontend via Ingress
    "http://localhost",         # utile en dev local
    "http://127.0.0.1"
]

api.add_middleware(
    CORSMiddleware,
    allow_origins=origins,      # domaines autorisés
    allow_credentials=True,
    allow_methods=["*"],        # GET, POST, PUT, DELETE, etc.
    allow_headers=["*"],        # Autoriser tous les headers
)


# -------------------------------
# Context manager pour la DB
# -------------------------------

@contextmanager
def get_db_cursor():
    """
    Fournit un curseur PostgreSQL et gère automatiquement la fermeture de la connexion.
    Usage :
        with get_db_cursor() as cur:
            cur.execute(...)
            rows = cur.fetchall()
    """
    conn = psycopg2.connect(
        host=os.environ.get("DB_HOST"),
        port=os.environ.get("DB_PORT", 5432),
        dbname=os.environ.get("DB_NAME"),
        user=os.environ.get("DB_USER"),
        password=os.environ.get("DB_PASSWORD")
    )
    cur = conn.cursor()
    try:
        yield cur
        conn.commit()  # si on veut supporter INSERT/UPDATE
    finally:
        cur.close()
        conn.close()





# -------------------------------
# Endpoints sous /api, le traefik redirige toutes les requetes /api  du front vers le service-fastapi
# -------------------------------

@api.get('/health')
def health():
    """Vérifie la santée de l'api"""
    return {
        "status": "ok",
        "message": "API is running"
    }


@api.get("/health_db")
def health_db():
    """Vérification de la connection à la DB Postgres"""
    try:
        with get_db_cursor() as cur:
            cur.execute("SELECT 1;")
            cur.fetchone()
        return {
            "health_db": "[OK] Database postgres connexion success",
            "db_status": "ok"
        }
    except Exception as e:
        return {
            "health_db": "[ERROR] Database postgres connexion failed",
            "db_status": f"error: {str(e)}"
        }


@api.get("/get_villes")
def get_villes():
    """Retourne la liste unique des villes présentes dans les offres"""
    try:
        with get_db_cursor() as cur:
            cur.execute(
                f"""
                SELECT DISTINCT ville
                FROM {GOLD_OFFRE_TABLE}
                WHERE ville IS NOT NULL
                ORDER BY ville
                """
            )
            rows = cur.fetchall()

        # Retourner la liste sous forme simple
        villes = [r[0] for r in rows]
        return {"count": len(villes), "villes": villes}

    except Exception as e:
        return {"error": str(e)}


@api.get("/get_entreprises")
def get_entreprises():
    """Retourne la liste unique des entreprises présentes dans les offres"""
    try:
        with get_db_cursor() as cur:
            cur.execute(
                f"""
                SELECT DISTINCT entreprise_nom
                FROM {GOLD_OFFRE_TABLE}
                WHERE entreprise_nom IS NOT NULL
                ORDER BY entreprise_nom
                """
            )
            rows = cur.fetchall()

        # Retourner la liste sous forme simple
        entreprises = [r[0] for r in rows]
        return {"count": len(entreprises), "entreprises": entreprises}

    except Exception as e:
        return {"error": str(e)}



@api.get("/searchjobs")
def searchjobs(
    # option du endpoint, A CHANGER EN FONCTION DES COLONNES DES TABLES
    search: Optional[str] = Query(None),
    typecontrat: Optional[str] = Query(None),
    alternance: Optional[str] = Query(None),
    salaire_min_an: Optional[float] = Query(None),
    teletravail: Optional[str] = Query(None), # pour le moment pas de colonne dédiée dans la base
    ville_std: Optional[str] = Query(None),
    #secteur: Optional[str] = Query(None),    # pour le moment pas de colonne dédiée dans la base
    #horaires: Optional[str] = Query(None),   # pour le moment pas de colonne dédiée dans la base
    etudes: Optional[str] = Query(None),      # pour le moment pas de colonne dédiée dans la base
    entreprise_nom: Optional[str] = Query(None),
    #date_pub_timestamp: Optional[str] = Query(None) #pour le moment pas normalisé !
):
    """Recherche dynamique des offres selon les critères du formulaire."""
    try:
        with get_db_cursor() as cur:
            # RAJOUTER LATTITUDE ET LONGITUDE ET LAFFICHER SUR LA CARTE !
            sql = f"""
                SELECT
                    offer_id AS offre_id,
                    appellation_libelle AS appellationlibelle,
                    COALESCE(entreprise_nom, 'Non renseigné') AS entreprise_nom
                FROM {GOLD_OFFRE_TABLE}
                WHERE 1=1
            """
            params = []

            # -------------------------
            # Recherche à partir du champs de recherche dans la page web <input type="text" name="search" placeholder="Rechercher..."/>
            # -------------------------
            if search:
                sql += """
                    AND (
                        unaccent(rome_libelle) ILIKE unaccent(%s)
                        OR unaccent(title) ILIKE unaccent(%s)
                        OR unaccent(description) ILIKE unaccent(%s)
                        OR unaccent(competences_txt) ILIKE unaccent(%s)
                    )
                """
                # unaccent permet de ne pas prendre en compte les accens
                # ILIKE est par nature insensible à la casse
                like = f"%{search}%"
                params.extend([like, like, like, like])

            # -------------------------
            # Filtres correspondants aux balises <select name="..."> du fomulaire dans la page web
            # -------------------------
            if typecontrat and typecontrat not in ("default", "undefined"):
                sql += " AND type_contrat_code = %s"
                params.append(typecontrat)

            # gestion de alternance
            if alternance and alternance not in ("default", "undefined"):
                if alternance.lower() == "true":
                    sql += " AND alternance = TRUE"
                elif alternance.lower() == "false":
                    sql += " AND alternance = FALSE"
            # default ou undefined → ne rien faire


            if salaire_min_an and salaire_min_an not in ("default", "undefined"):
                try:
                    salaire_val = float(salaire_min_an)
                    sql += " AND salaire_min >= %s"
                    params.append(salaire_val)
                except ValueError:
                    pass  # ignore si ce n'est pas convertible en float


            # pour le moment pas de colonne dédiée dans la base
            if teletravail and teletravail not in ("default", "undefined"): # le mot devrait apparaitre dans le description car pas de colonnes dédiiées
                sql += " AND unaccent(description) ILIKE unaccent(%s)"
                params.append(f"%{teletravail}%")


            if ville_std and ville_std not in ("default", "undefined"):
                sql += " AND ville = %s"
                params.append(ville_std)

            # pour le moment pas de colonne dédiée dans la base
            # if secteur and secteur not in ("default", "undefined"):
            #     sql += " AND secteur = %s"
            #     params.append(secteur)

            # pour le moment pas de colonne dédiée dans la base
            # if horaires and horaires not in ("default", "undefined"):
            #     sql += " AND horaires = %s"
            #     params.append(horaires)

            # pour le moment pas de colonne dédiée dans la base, cherche dans description
            if etudes and etudes not in ("default", "undefined"):
                sql += " AND unaccent(description) ILIKE unaccent(%s)"
                params.append(f"%{etudes}%")

            if entreprise_nom and entreprise_nom not in ("default", "undefined"):
                sql += " AND entreprise_nom = %s"
                params.append(entreprise_nom)
 
            # peut pas tester pour le moment car il faut normaliser la colonne !
            # if date_pub_timestamp and date_pub_timestamp != "default" and date_pub_timestamp != "undefined":
                
            #     # ce mois
            #     if date_pub_timestamp == "current":
            #         sql += " AND DATE_TRUNC('month', date_pub_timestamp) = DATE_TRUNC('month', NOW())"

            #     # mois dernier
            #     elif date_pub_timestamp == "last":
            #         sql += " AND DATE_TRUNC('month', date_pub_timestamp) = DATE_TRUNC('month', NOW() - INTERVAL '1 month')"

            #     # 3 derniers mois
            #     elif date_pub_timestamp == "last_3":
            #         sql += " AND date_pub_timestamp >= DATE_TRUNC('month', NOW() - INTERVAL '2 months')"

            #     # plus de 3 mois
            #     elif date_pub_timestamp == "before_3":
            #         sql += " AND date_pub_timestamp < DATE_TRUNC('month', NOW() - INTERVAL '2 months')"
                # Tous tes filtres utilisent directement la fonction SQL (DATE_TRUNC(...)), il n’y a pas de %s dans la requête.
                # Donc params.append(date_pub_timestamp) est inutile et va même créer une erreur si tu exécutes cur.execute(sql, tuple(params)).

            sql += " ORDER BY quality_score DESC NULLS LAST, date_pub_timestamp DESC"
            cur.execute(sql, tuple(params))
            rows = cur.fetchall()

        results = [
            {
                "id": r[0],
                "appellationlibelle": r[1],
                "entreprise_nom": r[2] if r[2] is not None else "Non renseigné"
            }
            for r in rows
        ]
        return {"count": len(results), "data": results}

    except Exception as e:
        return {"error": str(e)}



@api.get("/loadjobdetails/{job_id}")
def load_job_details(job_id: str):
    """Retourne les détails d'un job via son ID""" # pour les charger dans la page web (passe le relais au script dev\frontend-jobforgeek\web-app\static\js\loadJobDetails.js)
    try:
        # print("JOB ID RECU :", job_id, type(job_id))
        with get_db_cursor() as cur:
            sql = f"""
                SELECT
                    offer_id AS offre_id,
                    rome_code AS rome,
                    rome_code AS romecode,
                    rome_libelle AS romelibelle,
                    appellation_libelle AS appellationlibelle,
                    appellation_libelle AS appellation_libelle,
                    departement AS dept_std,
                    code_insee AS insee_commune,
                    ville AS ville_std,
                    postal_code AS codepostal,
                    latitude,
                    longitude,
                    title AS intitule,
                    description,
                    entreprise_nom,
                    entreprise_description,
                    type_contrat_code AS typecontrat,
                    nature_contrat_code AS naturecontrat,
                    alternance,
                    accessible_th AS accessibleth,
                    offres_manque_candidats AS offresmanquecandidats,
                    url_origine,
                    salaire_libelle,
                    salaire_commentaire,
                    salaire_min AS salaire_min_an,
                    salaire_max AS salaire_max_an,
                    quality_score AS quality_score_global,
                    secteur_activite_label AS secteur_activite_label,
                    competences_txt,
                    langues_txt,
                    formations_txt,
                    qualites_txt,
                    salaire_complements_txt,
                    gold_loaded_at AS refreshed_at
                FROM {GOLD_OFFRE_TABLE}
                WHERE offer_id = %s
            """
            cur.execute(sql, (str(job_id),))

            row = cur.fetchone()
            if not row:
                return {"error": "Job not found"}

            # Récupération des noms de colonnes
            colnames = [desc[0] for desc in cur.description]

            # Construction du dict : {colonne: valeur}
            result = dict(zip(colnames, row))

            # Enrichissement avec les scores VDR (dernière année par catégorie)
            city_scores = []
            vdr_city_name = None
            vdr_code_insee = result.get("insee_commune")
            if vdr_code_insee:
                try:
                    vdr_sql = """
                        WITH ranked AS (
                            SELECT
                                sv."idVille",
                                sv."idCategorieNote",
                                sv."annee",
                                sv."note_globale",
                                ROW_NUMBER() OVER (
                                    PARTITION BY sv."idCategorieNote"
                                    ORDER BY sv."annee" DESC
                                ) AS rn
                            FROM public."ScoreVille" sv
                            JOIN public."Ville" v ON v."idVille" = sv."idVille"
                            WHERE v."codeINSEE" = %s
                        )
                        SELECT
                            v."nom" AS ville_nom,
                            v."codeINSEE" AS code_insee,
                            cn."nom" AS categorie,
                            r."note_globale",
                            r."annee"
                        FROM ranked r
                        JOIN public."CategorieNote" cn ON cn."idCategorieNote" = r."idCategorieNote"
                        JOIN public."Ville" v ON v."idVille" = r."idVille"
                        WHERE r.rn = 1
                          AND cn."nom" = ANY(%s)
                        ORDER BY cn."nom";
                    """
                    cur.execute(vdr_sql, (vdr_code_insee, VDR_CATEGORIES))
                    vdr_rows = cur.fetchall()
                    city_scores = [
                        {
                            "categorie": r[2],
                            "note_globale": r[3],
                            "annee": r[4]
                        }
                        for r in vdr_rows
                    ]
                    if vdr_rows:
                        vdr_city_name = vdr_rows[0][0]
                except Exception:
                    # Si l'enrichissement VDR échoue, on renvoie quand même l'offre.
                    city_scores = []

        result["vdr_city_name"] = vdr_city_name
        result["vdr_code_insee"] = vdr_code_insee
        result["vdr_city_scores"] = city_scores

        return {"data": result}

    except Exception as e:
        return {"error": str(e)}





@api.get("/exportpdf/{job_id}")
def export_pdf(job_id: str):
    """
    Génère un PDF pour une offre donnée et le renvoie en téléchargement.
    """
    try:
        # Récupération des données du job depuis la DB
        with get_db_cursor() as cur:
            sql = f"""
                SELECT
                    offer_id AS offre_id,
                    appellation_libelle AS appellationlibelle,
                    entreprise_nom,
                    ville AS ville_std,
                    postal_code AS codepostal,
                    type_contrat_code AS typecontrat,
                    alternance,
                    salaire_libelle AS salairelibelle,
                    description
                FROM {GOLD_OFFRE_TABLE}
                WHERE offer_id = %s
            """
            cur.execute(sql, (str(job_id),))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Job not found")

            colnames = [desc[0] for desc in cur.description]
            job_data = dict(zip(colnames, row))

        # Création du PDF en mémoire
        pdf_buffer = BytesIO()
        c = canvas.Canvas(pdf_buffer, pagesize=A4)
        width, height = A4

        # ===== Titre de l'offre =====
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, height - 50, f"Offre {job_data['offre_id']} - {job_data.get('appellationlibelle', '')}")

        # ===== Informations principales =====
        c.setFont("Helvetica", 12)
        y = height - 80
        c.drawString(50, y, f"Entreprise: {job_data.get('entreprise_nom', 'Non renseigné')}")
        y -= 20
        c.drawString(50, y, f"Ville: {job_data.get('ville_std', 'Non renseigné')} ({job_data.get('codepostal', '')})")
        y -= 20
        c.drawString(50, y, f"Type contrat: {job_data.get('typecontrat', 'Non renseigné')}")
        y -= 20
        alternance = job_data.get('alternance')
        c.drawString(50, y, f"Alternance: {'oui' if alternance else 'non'}")
        y -= 20
        salaire_libelle = job_data.get('salairelibelle')
        salaire_text = f"{salaire_libelle}" if salaire_libelle else "Non indiqué"
        c.drawString(50, y, f"Salaire: {salaire_text}")
        y -= 30

        # ===== Description =====
        c.drawString(50, y, "Description:")
        y -= 20
        description = job_data.get('description', 'Non renseigné')
        text_obj = c.beginText(50, y)
        text_obj.setFont("Helvetica", 11)

        # Découper le texte en lignes pour éviter de dépasser la marge
        max_chars_per_line = 90
        for paragraph in description.splitlines():
            while len(paragraph) > max_chars_per_line:
                text_obj.textLine(paragraph[:max_chars_per_line])
                paragraph = paragraph[max_chars_per_line:]
            text_obj.textLine(paragraph)
            text_obj.textLine("")  # ligne vide entre paragraphes

        c.drawText(text_obj)

        c.showPage()
        c.save()
        pdf_buffer.seek(0)

        # ===== Retour du PDF directement au client =====
        return StreamingResponse(
            pdf_buffer,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=offre_{job_id}.pdf"}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la génération du PDF : {str(e)}")


@api.get("/city_polygon/{code_insee}")
def get_city_polygon(code_insee: str):
    """
    Retourne le polygone d'une ville sous forme:
    {
        "code_insee": "74010",
        "coords": [[lat, lon], ...]
    }
    """
    try:
        with get_db_cursor() as cur:
            cur.execute("""
                SELECT polygones
                FROM public."Ville"
                WHERE "codeINSEE"=%s
            """, (code_insee,))

            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Polygone introuvable")

            coords = row[0]
            if isinstance(coords, str):
                coords = json.loads(coords)

        # Vérification rapide format
        if not isinstance(coords, list):
            raise HTTPException(status_code=500, detail="Format de polygone invalide")

        return {
            "code_insee": code_insee,
            "coords": coords
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@api.get("/city_scores_categories/{code_insee}")
def get_city_scores_categories(code_insee: str):
    """
    Retourne l'évolution de la note_globale par catégorie pour une ville
    (code INSEE) sur les 4 dernières années disponibles pour cette ville,
    avec en plus la moyenne nationale (toutes villes) pour la même catégorie
    et la même année.

    Format de sortie :
    {
      "data": [
        {
          "category_id": 1,
          "category_label": "Sécurité",
          "data": [
            {"year": 2022, "city_score": 6.5, "avg_score": 6.9},
            {"year": 2023, "city_score": 7.1, "avg_score": 7.0},
            ...
          ]
        },
        ...
      ]
    }
    """
    try:
        with get_db_cursor() as cur:
            sql = """
                -- Années à considérer (4 dernières années où la ville a des scores)
                WITH city_years AS (
                    SELECT DISTINCT s."annee"
                    FROM public."ScoreVille" s
                    JOIN public."Ville" v ON v."idVille" = s."idVille"
                    WHERE v."codeINSEE" = %s
                    ORDER BY s."annee" DESC
                    LIMIT 4
                ),

                -- Scores de la ville pour ces années
                city_scores AS (
                    SELECT
                        c."idCategorieNote" AS category_id,
                        c."nom"             AS category_label,
                        s."annee"           AS year,
                        s."note_globale"    AS city_score
                    FROM public."ScoreVille" s
                    JOIN public."CategorieNote" c
                        ON c."idCategorieNote" = s."idCategorieNote"
                    JOIN public."Ville" v
                        ON v."idVille" = s."idVille"
                    JOIN city_years cy
                        ON cy."annee" = s."annee"
                    WHERE v."codeINSEE" = %s
                      AND s."note_globale" IS NOT NULL
                ),

                -- Moyenne nationale pour les mêmes catégories / années
                avg_scores AS (
                    SELECT
                        s."idCategorieNote" AS category_id,
                        s."annee"           AS year,
                        AVG(s."note_globale") AS avg_score
                    FROM public."ScoreVille" s
                    JOIN city_years cy
                        ON cy."annee" = s."annee"
                    WHERE s."note_globale" IS NOT NULL
                    GROUP BY s."idCategorieNote", s."annee"
                )

                SELECT
                    cs.category_id,
                    cs.category_label,
                    cs.year,
                    cs.city_score,
                    a.avg_score
                FROM city_scores cs
                LEFT JOIN avg_scores a
                    ON a.category_id = cs.category_id
                   AND a.year = cs.year
                ORDER BY cs.category_label, cs.year;
            """
            # 2 fois %s dans la requête => (code_insee, code_insee)
            cur.execute(sql, (code_insee, code_insee))
            rows = cur.fetchall()
            colnames = [desc[0] for desc in cur.description] if cur.description else []

        if not rows:
            return {"data": []}

        categories: dict[int, dict] = {}
        for row in rows:
            rec = dict(zip(colnames, row))
            cid = rec["category_id"]
            if cid not in categories:
                categories[cid] = {
                    "category_id": cid,
                    "category_label": rec["category_label"],
                    "data": []
                }
            categories[cid]["data"].append(
                {
                    "year": rec["year"],
                    "city_score": float(rec["city_score"]) if rec["city_score"] is not None else None,
                    "avg_score": float(rec["avg_score"]) if rec["avg_score"] is not None else None,
                }
            )

        return {"data": list(categories.values())}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
