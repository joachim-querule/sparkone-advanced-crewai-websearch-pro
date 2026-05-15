# Validation humaine

Règle obligatoire : aucun contenu n'est publiable sans validation humaine.

Le programme génère `outputs/human_validation.json` avec un statut initial :

```json
{"validation_status": "WAITING_APPROVAL"}
```

En mode interactif, l'utilisateur peut :

1. Valider ;
2. Demander une révision ;
3. Rejeter.

En cas de révision, le système relance un mini-crew :

- Copywriter & Positioning Expert ;
- Chef de Projet IA ;
- Brand Guardian QA.
