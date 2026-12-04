# Client Angular — SignalDB

Frontend **Angular 22 + Angular Material 22** de l'application SignalDB.

> La documentation complète du projet (installation, API, modèle de données,
> dépannage) se trouve dans le [`README.md` racine](../README.md).

## Prérequis

- Node.js 20+ (24 testé)
- npm 10+
- L'API FastAPI démarrée sur <http://localhost:8000> (voir le README racine)

## Démarrage

```bash
npm install
npm start
```

- Application : <http://localhost:4200>
- Le proxy `proxy.conf.json` relaie `/api` et `/static` vers
  `http://localhost:8000`.

## Scripts

| Commande | Description |
| :--- | :--- |
| `npm start` | Serveur de développement avec rechargement à chaud |
| `npm run build` | Build de production dans `dist/client` |
| `npm test` | Tests unitaires (Vitest via `ng test`) |
| `npm run watch` | Build en mode développement continu |

## Organisation du code

```text
src/app/
├── core/          # Services API, modèles TS, guards, intercepteurs, utils
├── features/      # Écrans : projets, plans, catalogue, implantation, settings, admin, shell
└── shared/        # Composants réutilisables (loading, empty-state, dialogs…)
```

## Conventions

- Standalone components, `ChangeDetectionStrategy.OnPush`.
- État réactif avec les **Signals** (`signal`, `computed`, `effect`).
- Injection via `inject()`, control flow natif (`@if`, `@for`).
- Chargement paresseux des routes via `loadComponent`.
- Thème Material 3.

## Documentation de l'API côté client

Les chemins d'API sont relatifs (`/api/...`) : ne jamais coder d'URL absolue.
La liste complète des endpoints figure dans le [README racine](../README.md#9-référence-de-lapi-rest).
