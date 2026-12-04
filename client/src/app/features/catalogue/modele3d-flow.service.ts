import { inject, Injectable } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { MatSnackBar } from '@angular/material/snack-bar';
import { Observable } from 'rxjs';
import { ElementModele3D } from '../../core/models';
import { ElementsService } from '../../core/services/elements.service';
import { errorDetail } from '../../core/utils/http-error';
import {
  openPromptClipboardDialog,
  PromptClipboardDialogData,
} from '../../shared/prompt-clipboard-dialog.component';

/**
 * Rétroaction de l'écran pilotant le flux 3D.
 *
 * Permet de partager le même enchaînement (génération, copie / collage,
 * import) entre la page d'édition et la fenêtre de visualisation.
 */
export interface Modele3dFlow {
  /** Bascule l'indicateur d'activité (et réinitialise l'erreur). */
  busy: (value: boolean) => void;
  /** Affiche le message d'erreur. */
  fail: (message: string) => void;
  /** Applique le modèle 3D renvoyé par le serveur. */
  apply: (model: ElementModele3D) => void;
}

const MESSAGES = {
  generate: 'La génération de la représentation 3D a échoué.',
  apply: 'Réponse IA illisible : impossible de construire le modèle 3D.',
  prompt: 'Génération du prompt 3D impossible.',
  upload: "L'import du fichier OBJ a échoué.",
};

const MANUAL_DIALOG: Omit<PromptClipboardDialogData, 'prompt'> = {
  title: 'Génération 3D (copier / coller)',
  instructions:
    'Copiez ce prompt, collez-le dans DeepSeek ou Claude, puis collez ' +
    'la réponse JSON ci-dessous. La maquette sera convertie et ' +
    'enregistrée sur l’élément.',
  responseLabel: "Réponse de l'IA (JSON)",
};

/** Flux 3D partagé : génération par l'IA, copie / collage et import OBJ. */
@Injectable({ providedIn: 'root' })
export class Modele3dFlowService {
  private readonly elements = inject(ElementsService);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);

  /** Éléments dont une opération est déjà en cours. */
  private readonly running = new Set<number>();

  /** Génère la représentation 3D de l'élément avec l'IA. */
  generate(elementId: number, flow: Modele3dFlow): void {
    this.run(
      elementId,
      this.elements.generateModele3d(elementId),
      flow,
      'Représentation 3D générée',
      MESSAGES.generate,
    );
  }

  /**
   * Mode copier / coller : récupère le prompt `gen_3d.md`, l'affiche dans la
   * boîte de dialogue dédiée, puis enregistre la réponse collée.
   */
  requestManual(elementId: number, flow: Modele3dFlow): void {
    if (this.running.has(elementId)) {
      return;
    }
    this.running.add(elementId);
    flow.busy(true);
    this.elements.modele3dPrompt(elementId).subscribe({
      next: ({ prompt }) => {
        this.running.delete(elementId);
        flow.busy(false);
        openPromptClipboardDialog(this.dialog, { ...MANUAL_DIALOG, prompt }).subscribe(
          (content) => {
            if (content) {
              this.applyManual(elementId, content, flow);
            }
          },
        );
      },
      error: () => {
        this.running.delete(elementId);
        flow.busy(false);
        flow.fail(MESSAGES.prompt);
      },
    });
  }

  /** Convertit et enregistre la réponse IA collée manuellement. */
  applyManual(elementId: number, content: string, flow: Modele3dFlow): void {
    this.run(
      elementId,
      this.elements.applyModele3d(elementId, content),
      flow,
      'Représentation 3D enregistrée',
      MESSAGES.apply,
    );
  }

  /** Remplace la représentation 3D par un fichier OBJ fourni manuellement. */
  upload(elementId: number, file: File, flow: Modele3dFlow): void {
    this.run(
      elementId,
      this.elements.uploadModele3d(elementId, file),
      flow,
      'Représentation 3D importée',
      MESSAGES.upload,
    );
  }

  private run(
    elementId: number,
    request: Observable<ElementModele3D>,
    flow: Modele3dFlow,
    success: string,
    failure: string,
  ): void {
    if (this.running.has(elementId)) {
      return;
    }
    this.running.add(elementId);
    flow.busy(true);
    request.subscribe({
      next: (model) => {
        this.running.delete(elementId);
        flow.busy(false);
        flow.apply(model);
        this.snackBar.open(success, 'OK', { duration: 3000 });
      },
      error: (error: unknown) => {
        this.running.delete(elementId);
        flow.busy(false);
        flow.fail(errorDetail(error, failure));
      },
    });
  }
}
