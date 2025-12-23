// Attache un écouteur au DOM pour s'assurer que le script est exécuté après le chargement
document.addEventListener("DOMContentLoaded", function() {
    // Récupère le formulaire et la div résultats
    const form = document.getElementById("searchForm");
    const resultsDiv = document.getElementById("search-results");

    // Récupère le bouton "Clean filtre"
    const clearButton = document.querySelector(".button-form-clean");

    // Événement au clic sur le bouton
    clearButton.addEventListener("click", function() {
        // Récupère tous les champs select et input type text du formulaire
        const selects = form.querySelectorAll("select");
        const textInputs = form.querySelectorAll("input[type='text']");

        // Réinitialise chaque select à sa valeur par défaut (option avec value="default")
        selects.forEach(sel => {
            sel.value = "default";
        });

        // Réinitialise tous les champs texte
        textInputs.forEach(input => {
            input.value = "";
        });
    });
});