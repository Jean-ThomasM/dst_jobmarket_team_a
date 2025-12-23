// Attache un écouteur d'événement au document pour exécuter le code lorsque le DOM est complètement chargé
document.addEventListener("DOMContentLoaded", function() {

    // Récupère le formulaire de recherche et la div qui contiendra les résultats
    const form = document.getElementById("searchForm");
    const resultsDiv = document.getElementById("search-results");

    // Initialise la page actuelle, le nombre d'éléments par page et un tableau pour stocker les résultats
    let currentPage = 1;
    const itemsPerPage = 10;
    let results = [];

    // Fonction pour afficher les résultats dans la div
    function renderResults() {
        // Calcule l'index de début et de fin pour afficher uniquement les éléments de la page courante
        const start = (currentPage - 1) * itemsPerPage;
        const end = start + itemsPerPage;

        // Récupère les résultats visibles pour la page courante
        const visibleResults = results.slice(start, end);

        // Récupère la balise <ul> dans la div résultats et vide son contenu
        const ul = resultsDiv.querySelector("ul");
        ul.innerHTML = "";

        // Met à jour le h3 avec le nombre total d'offres trouvées
        const h3 = resultsDiv.querySelector("h3");
        if (h3) {
            h3.textContent = `${results.length} offre${results.length > 1 ? "s" : ""} trouvée${results.length > 1 ? "s" : ""}`;
        }

        // Crée un élément <li> pour chaque résultat visible et ajoute un lien pour afficher les détails du job
        visibleResults.forEach(offre => {
            const li = document.createElement("li");
            li.className = "list-offre-resultats"; // Ajoute une class la liste des offres trouvées
            li.innerHTML = `<a href="#" onclick="loadJobDetails('${offre.id}')">[${offre.id}] ${offre.appellationlibelle} (entreprise: ${offre.entreprise_nom})</a>`; // on met offres.id et pas offres.offre_id car l'api search job renvoit un json avec la clef id (c'est lapi qui normalise)
            ul.appendChild(li);
        });

        // Appelle la fonction pour afficher les boutons de pagination
        renderPagination();
    }

    //
    // fonction de pagination
    //
    let paginationStart = 1; // première page affichée dans la pagination
    const maxButtons = 10;   // max boutons à afficher à la fois

    function renderPagination() {
        // Supprime l'ancien div de pagination s'il existe
        let paginationDiv = document.getElementById("pagination-controls");
        if (paginationDiv) paginationDiv.remove();

        // Si le nombre de résultats est inférieur ou égal au nombre d'éléments par page, pas de pagination
        if (results.length <= itemsPerPage) return;

        // Crée un nouveau div pour les boutons de pagination
        paginationDiv = document.createElement("div");
        paginationDiv.id = "pagination-controls";

        // Crée une liste pour les boutons
        const ul = document.createElement("ul");
        ul.id = "pagination-list";

        const totalPages = Math.ceil(results.length / itemsPerPage);

        // Calcule la fin de la fenêtre de boutons
        let paginationEnd = Math.min(paginationStart + maxButtons - 1, totalPages);

        // Ajoute la flèche "<<" si on peut revenir en arrière
        if (paginationStart > 1) {
            const liPrev = document.createElement("li");
            const btnPrev = document.createElement("button");
            btnPrev.textContent = "<<";
            btnPrev.onclick = () => {
                paginationStart = Math.max(1, paginationStart - maxButtons);
                renderPagination();
            };
            liPrev.appendChild(btnPrev);
            ul.appendChild(liPrev);
        }

        // Crée un bouton pour chaque page dans la fenêtre
        for (let i = paginationStart; i <= paginationEnd; i++) {
            const li = document.createElement("li");
            const btn = document.createElement("button");
            btn.textContent = i;

            if (i === currentPage) {
                btn.disabled = true;
                btn.style.fontWeight = "bold";
            }

            btn.onclick = () => {
                currentPage = i;
                renderResults();
            };

            li.appendChild(btn);
            ul.appendChild(li);
        }

        // Ajoute la flèche ">>" si on peut aller plus loin
        if (paginationEnd < totalPages) {
            const liNext = document.createElement("li");
            const btnNext = document.createElement("button");
            btnNext.textContent = ">>";
            btnNext.onclick = () => {
                paginationStart = paginationEnd + 1;
                renderPagination();
            };
            liNext.appendChild(btnNext);
            ul.appendChild(liNext);
        }

        // Ajoute la liste au div et le div à la page
        paginationDiv.appendChild(ul);
        resultsDiv.appendChild(paginationDiv);
    }

    // Écouteur d'événement pour la soumission du formulaire de recherche
    form.addEventListener("submit", async function(e) {
        e.preventDefault(); // Empêche le rechargement de la page

        // Récupère les données du formulaire et les convertit en paramètres URL
        const formData = new FormData(form);
        const params = new URLSearchParams(formData);

        try {
            // Effectue une requête GET vers l'API avec les paramètres de recherche
            const response = await fetch(`http://jobforgeek.local/api/searchjobs?${params.toString()}`);
            const json = await response.json();

            // Stocke les résultats renvoyés par l'API et réinitialise la page courante
            results = json.data || [];
            currentPage = 1;

            // Met à jour le h3 avec le nombre d'offres trouvées
            const h3 = resultsDiv.querySelector("h3");
            if (h3) {
                h3.textContent = `${json.count} offre(s)${json.count > 1 ? "s" : ""} trouvée(s)${json.count > 1 ? "s" : ""}`;
            }

            // Si aucun résultat n'est trouvé, affiche un message et supprime la pagination
            if (results.length === 0) {
                resultsDiv.querySelector("ul").innerHTML = "<p>Aucune offre trouvée pour ces critères.</p>";
                const paginationDiv = document.getElementById("pagination-controls");
                if (paginationDiv) paginationDiv.remove();
                return;
            }

            // Affiche les résultats et la pagination
            renderResults();

        } catch (error) {
            // En cas d'erreur lors de la requête, affiche un message dans la console et dans l'interface
            console.error("Erreur lors de la recherche :", error);
            resultsDiv.querySelector("ul").innerHTML = "<p>Erreur lors du chargement des offres.</p>";
        }
    });
});