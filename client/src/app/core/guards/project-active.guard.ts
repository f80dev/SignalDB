import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { ProjectContextService } from '../services/project-context.service';

export const projectActiveGuard: CanActivateFn = () => {
  const context = inject(ProjectContextService);
  const router = inject(Router);
  if (context.activeProject()) {
    return true;
  }
  return router.createUrlTree(['/projets']);
};
