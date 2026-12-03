import { Routes } from '@angular/router';
import { projectActiveGuard } from './core/guards/project-active.guard';

export const routes: Routes = [
  {
    path: 'projets/nouveau',
    loadComponent: () =>
      import('./features/projets/project-editor-page.component').then(
        (m) => m.ProjectEditorPageComponent,
      ),
  },
  {
    path: 'projets/:id/edition',
    loadComponent: () =>
      import('./features/projets/project-editor-page.component').then(
        (m) => m.ProjectEditorPageComponent,
      ),
  },
  {
    path: '',
    loadComponent: () =>
      import('./features/shell/shell.component').then((m) => m.ShellComponent),
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'projets' },
      {
        path: 'projets',
        loadComponent: () =>
          import('./features/projets/projets-page.component').then(
            (m) => m.ProjetsPageComponent,
          ),
      },
      {
        path: 'plans',
        canActivate: [projectActiveGuard],
        loadComponent: () =>
          import('./features/plans/plans-page.component').then(
            (m) => m.PlansPageComponent,
          ),
      },
      {
        path: 'catalogue',
        loadComponent: () =>
          import('./features/catalogue/catalogue-page.component').then(
            (m) => m.CataloguePageComponent,
          ),
      },
      {
        path: 'catalogue/nouveau',
        loadComponent: () =>
          import('./features/catalogue/element-editor-page.component').then(
            (m) => m.ElementEditorPageComponent,
          ),
      },
      {
        path: 'catalogue/:id',
        loadComponent: () =>
          import('./features/catalogue/element-editor-page.component').then(
            (m) => m.ElementEditorPageComponent,
          ),
      },
      {
        path: 'settings',
        loadComponent: () =>
          import('./features/settings/settings-page.component').then(
            (m) => m.SettingsPageComponent,
          ),
      },
      {
        path: 'admin',
        loadComponent: () =>
          import('./features/admin/admin-page.component').then(
            (m) => m.AdminPageComponent,
          ),
      },
      {
        path: 'implantation/:planId',
        loadComponent: () =>
          import('./features/implantation/implantation-page.component').then(
            (m) => m.ImplantationPageComponent,
          ),
      },
    ],
  },
  { path: '**', redirectTo: 'projets' },
];
