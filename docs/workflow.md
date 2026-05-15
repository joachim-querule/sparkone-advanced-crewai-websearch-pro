# Workflow

1. Chargement de `client_brief_full.json`, `.yaml` ou `.md`.
2. Normalisation vers la structure avancée à 11 sections.
3. Brief Intelligence Crew : score, questions, synthèse, SparkMemory.
4. Décision :
   - score < 50 : `NEEDS_MORE_INFORMATION` ;
   - score 50 à 75 : `AUTHORIZED_WITH_ASSUMPTIONS` ;
   - score > 75 : `NORMAL_LAUNCH`.
5. Marketing Strategy Crew si le brief est exploitable.
6. Business Viability Crew optionnel.
7. Consolidation déterministe par le Chef de Projet IA.
8. Validation & Quality Crew.
9. Génération des fichiers de sortie.
10. Validation humaine simulée.
