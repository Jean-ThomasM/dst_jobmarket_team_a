// exemple de retour de l'endpoint loadjobdetails
	
// Response body
// Download
// {
//   "data": {
//     "offre_id": "0094648", // FAIT
//     "run_id": "20251121_0835",
//     "rome": "m1805",
//     "romecode": "m1805",
//     "romelibelle": "Développeur / Développeuse Informatique", // FAIT
//     "appellationlibelle": "Programmeur Industriel / Programmeuse Industrielle", // FAIT
//     "dept_std": "13",
//     "insee_commune": "13087",
//     "ville_std": "Rousset", // FAIT
//     "codepostal": "13790",
//     "latitude": 43.480571, // FAIT
//     "longitude": 5.622049, // FAIT
//     "intitule": "Ingénieur Informatique Industrielle - Dev C++ Cdi Client Final H/F",  // FAIT
//     "description": "POSTE : Ingénieur Informatique Industrielle - Dev C++ CDI Client Final H/F\nDESCRIPTION : Nous recherchons pour le compte de notre client spécialisé dans le secteur industriel basé à Rousset, un Ingénieur informatique industrielle (F/H)\n\nNous recherchons un(e) Ingénieur(e) en informatique industrielle pour rejoindre notre équipe au sein du bureau d'étude Software. Vous êtes en charge de développer, améliorer et maintenir les logiciels.\n\nVous travaillez en étroite collaboration avec les services automatisme, mise en service et support client. Selon votre profil, nous pourrons vous proposer un rôle complémentaire de team leader.\n\nMissions principales sont de :\n- Concevoir et développer des logiciels stables et évolutifs, étudier des cahiers des charges clients et participer à la définition de spécifications, débugger et qualifier les logiciels sur machine, assurer le support technique et la maintenance des logiciels existants.\n- Rédiger des rapports techniques et participer à la rédaction des notices, suivre les évolutions technologiques et les bonnes pratiques dans le domaine du développement logiciel.\nPROFIL : Diplôme d'Ingénieur en informatique industrielle (Bac +5), vous avez une expérience de 5 années minimum dans un poste similaire. Leader d'équipe serait plus.\n\nCompétences techniques souhaitées, connaissance des langages : C++, C#, Visual Basic\nOutils de développement : Visual studio, Git, Azure\nProtocoles de communication (TCP/IP, RS232)\nPilotage et surveillance de périphériques tels que : Robots, Camera, Lecteur RFID\nMaîtrise de l'anglais (communication écrite et conversation téléphonique).\n\nEst un plus :\nTravail dans un environnement normalisé, idéalement le semi-conducteur SECS/GEM.\nQualités personnelles :\nEsprit d'analyse et de synthèse.\nRigueur(se), sens de l'organisation et capacité à travailler en équipe.\nBonne capacité de communication, à la fois écrite et orale.\nProactivité et capacité à résoudre des problèmes complexes.\n\nTickets restaurant, mutuelle, 14 RTT/an (semaine de 37h40)\nDéplacements occasionnels à l'international.",// FAIT
//     "entreprise_nom": "Expectra", // FAIT
//     "typecontrat": "CDI",  // FAIT
//     "naturecontrat": "Contrat Travail",
//     "alternance": false, // FAIT
//     "accessibleth": false,
//     "offresmanquecandidats": null,
//     "salaire_libelle": "Annuel de 45000,00 Euros à 50000,00 Euros",
//     "salaire_min_an": 45000, // FAIT
//     "salaire_max_an": 50000, // FAIT
//     "salaire_mid_an": 47500,
//     "quality_score_global": 35,
//     "annee": 2025,
//     "mois_yyyymm": 202507,
//     "trimestre": 3,
//     "competences_txt": "", // FAIT
//     "langues_txt": "", // FAIT
//     "formations_txt": "",
//     "qualites_txt": "",
//     "salaire_complements_txt": "",
//     "refreshed_at": "2025-11-21T11:42:45.755341+00:00"
//   }
// }



async function loadJobDetails(jobId) {
    try {
        // Appel endpoint FastAPI qui retourne les détails d'un job
        const response = await fetch(`http://jobforgeek.local/api/loadjobdetails/${jobId}`);
        const json = await response.json();

        if (json.error) {
            console.error("Erreur API :", json.error);
            return;
        }

        const data = json.data;

        // Remplissage des divs de détails

        // titre de l'offre      
        document.getElementById("data_titre").textContent = `${data.offre_id || ""} - ${data.appellationlibelle || ""}`;

        // id de l'offre
        document.getElementById("data_offre_id").textContent = data.offre_id || "";
        
        // le libelle rome
        document.getElementById("data_romelibelle").textContent = data.romelibelle || "";

        // l'intitule du poste
        document.getElementById("data_intitule").textContent = data.intitule || "";

        // ville de la mission
        document.getElementById("data_ville").textContent = `${data.ville_std || "non indiqué"} (${data.codepostal || "non indiqué"})`;

        if (data.insee_commune && typeof window.drawCityPolygon === "function") {
            window.drawCityPolygon(data.insee_commune);
        }

        // Graphiques de notes par catégorie pour la ville
        if (data.insee_commune && typeof updateCategoryCharts === "function") {
            updateCategoryCharts(data.insee_commune);
        }
        
        // type de contrat
        document.getElementById("data_typecontrat").textContent = data.typecontrat || "";

        //entreprise
        const entreprisenom = data.entreprise_nom != "" ? data.entreprise_nom : "non indiqué";
        document.getElementById("data_entreprise_nom").textContent = `${entreprisenom}`;
        const entreprisedesc = data.entreprise_description && data.entreprise_description.trim() !== "" ? data.entreprise_description : "non indiqué";
        document.getElementById("data_entreprise").textContent = entreprisedesc;

        document.getElementById("data_alternance").textContent = data.alternance === true ? "oui" : data.alternance === false ? "non" : "";
        
        // salaire
        const salaireParts = [];
        if (data.salaire_libelle) salaireParts.push(data.salaire_libelle);
        if (data.salaire_commentaire) salaireParts.push(data.salaire_commentaire);
        const salaire = salaireParts.length ? salaireParts.join(" — ") : "non indiqué";
        document.getElementById("data_salaire").textContent = salaire;

        // compétences
        const setRow = (cellId, value) => {
            const cell = document.getElementById(cellId);
            if (!cell) return;
            const row = cell.closest("tr");
            const hasValue = value && String(value).trim() !== "";
            if (hasValue) {
                cell.textContent = value;
                if (row) row.style.display = "";
            } else if (row) {
                row.style.display = "none";
            }
        };

        setRow("data_competences_txt", data.competences_txt);


        // langues requises
        setRow("data_langues_txt", data.langues_txt);

        // lien origine
        (function() {
            const cell = document.getElementById("data_url_origine");
            if (!cell) return;
            const row = cell.closest("tr");
            const url = data.url_origine && data.url_origine.trim() !== "" ? data.url_origine.trim() : null;
            if (url) {
                cell.innerHTML = `<a href="${url}" target="_blank" rel="noopener">Voir l'offre</a>`;
                if (row) row.style.display = "";
            } else if (row) {
                row.style.display = "none";
            }
        })();


        // entreprise description
        document.getElementById("data_entreprise").textContent = data.entreprise_description || "";

        // description détaillée de l'offre
        document.getElementById("data_description_job").textContent = data.description || "";

        // =======================
        // Scores VDR (dernier millésime par catégorie)
        // =======================
        const envTableBody = document.querySelector("#description-environnement table tbody");
        if (envTableBody) {
            envTableBody.innerHTML = "";

            const vdrScores = Array.isArray(data.vdr_city_scores) ? data.vdr_city_scores : [];
            const cityLabel = data.vdr_city_name || data.ville_std || "";
            const cityCode = data.vdr_code_insee || data.insee_commune || "";

            if (cityLabel || cityCode) {
                const cityRow = document.createElement("tr");
                cityRow.innerHTML = `<th>Ville</th><td>${cityLabel} ${cityCode ? `(${cityCode})` : ""}</td>`;
                envTableBody.appendChild(cityRow);
            }

            if (vdrScores.length === 0) {
                const emptyRow = document.createElement("tr");
                emptyRow.innerHTML = `<td colspan="2">Scores VDR non disponibles pour cette ville.</td>`;
                envTableBody.appendChild(emptyRow);
            } else {
                vdrScores.forEach(score => {
                    const note =
                        score.note_globale === null || score.note_globale === undefined
                            ? "N/A"
                            : Number(score.note_globale).toFixed(1);
                    const annee = score.annee ? ` (${score.annee})` : "";

                    const row = document.createElement("tr");
                    row.innerHTML = `<th>${score.categorie || ""}</th><td>${note}${annee}</td>`;
                    envTableBody.appendChild(row);
                });
            }
        }


        // =======================
        // Bouton PDF — afficher quand clique sur l'offre et mettre à jour le lien
        // =======================
        const pdfButton = document.querySelector(".button_fiche");
        pdfButton.style.display = "inline-block";
        pdfButton.href = `http://jobforgeek.local/api/exportpdf/${jobId}`;




        // =======================
        // GESTION POINT GPS
        // =======================
        function addJobMarker(lat, lng) {
            // Crée un point géométrique
            const jobFeature = new ol.Feature({
                geometry: new ol.geom.Point(ol.proj.fromLonLat([lng, lat]))
            });

            // Style avec icône personnalisée
            const markerStyle = new ol.style.Style({
                image: new ol.style.Icon({
                    src: '/static/img/gps.png', // chemin vers ton icône
                    scale: 1.5,                       // taille de l'icône
                    anchor: [0.5, 1]                  // ancrage pour que le bas de l'icône pointe sur la coordonnée
                })
            });

            jobFeature.setStyle(markerStyle);

            // Ajoute le marker à la source vectorielle
            window.jobVectorSource.addFeature(jobFeature);
        }


        // Ajouter le point sur la carte depuis les données d'un job
        // =======================
        const lat = parseFloat(data.latitude);
        const lng = parseFloat(data.longitude);

        if (!isNaN(lat) && !isNaN(lng) && window.jobMap && window.jobVectorSource) {
            // Nettoie la carte : supprime tous les markers existants
            window.jobVectorSource.clear();

            // Ajoute le nouveau point avec l'icône perso
            addJobMarker(lat, lng);

            // Recentre la carte sur le point
            window.jobMap.getView().setCenter(ol.proj.fromLonLat([lng, lat]));
            window.jobMap.getView().setZoom(10);
        }



    } catch (error) {
        console.error("Erreur lors du chargement du job :", error);
    }
}
