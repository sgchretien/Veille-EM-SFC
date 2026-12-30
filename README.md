# Veille EM/SFC

Application Mistral Studio de veille hebdomadaire sur la recherche ME/CFS et les évolutions sociales et juridiques françaises.

## Fonctionnement

- Le workflow `veille_em_sfc` collecte les articles PubMed récents.
- L’agent de synthèse utilise la recherche web et privilégie les sources officielles françaises : Legifrance, service-public.fr, ameli, CAF et HAS.
- Le briefing est enregistré dans Postgres et affiché dans le tableau de bord privé.
- Le schedule hebdomadaire est proposé le lundi à 9 h, fuseau `Europe/Paris`.

Aucune donnée personnelle de santé n’est collectée. Les briefings ne remplacent pas l’avis d’un médecin ou d’un juriste.

## Développement

```bash
bun run install-all
mistral dev --no-open
bun run check
```

Le déploiement managé nécessite le PAYG ou Enterprise, la Mistral GitHub App autorisée sur ce dépôt avec les droits de lecture et d’écriture, et un commit poussé.
