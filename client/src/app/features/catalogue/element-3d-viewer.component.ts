import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterNextRender,
  effect,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js';
import { resolveMeshColor } from './element-3d';

/**
 * Visualiseur 3D minimal : affiche un maillage OBJ sous three.js avec un
 * décor épuré (sol quadrillé, éclairage ambiant et directionnel) et des
 * contrôles orbitaux (rotation, zoom, panoramique).
 */
@Component({
  selector: 'app-element-3d-viewer',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [MatProgressBarModule],
  template: `
    <div class="viewer">
      <canvas #canvas class="viewer__canvas"></canvas>
      @if (loading()) {
        <div class="viewer__overlay">
          <mat-progress-bar mode="indeterminate" />
          <p>Chargement de la représentation 3D…</p>
        </div>
      } @else if (error(); as message) {
        <div class="viewer__overlay viewer__overlay--error">
          <p>{{ message }}</p>
        </div>
      }
      <div class="viewer__hint">
        Glisser pour tourner · molette pour zoomer · clic droit pour déplacer
      </div>
    </div>
  `,
  styles: [
    `
      .viewer {
        position: relative;
        width: 100%;
        height: 100%;
        min-height: 240px;
        background: #f4f5f7;
        border-radius: 8px;
        overflow: hidden;
      }
      .viewer__canvas {
        display: block;
        width: 100%;
        height: 100%;
      }
      .viewer__overlay {
        position: absolute;
        inset: 0;
        display: flex;
        flex-direction: column;
        justify-content: center;
        gap: 8px;
        padding: 16px;
        background: rgba(244, 245, 247, 0.85);
        color: #444;
        text-align: center;
      }
      .viewer__overlay--error {
        color: #b3261e;
      }
      .viewer__hint {
        position: absolute;
        left: 0;
        right: 0;
        bottom: 0;
        padding: 6px 10px;
        font-size: 12px;
        color: #5f6368;
        background: rgba(255, 255, 255, 0.7);
        text-align: center;
        pointer-events: none;
      }
    `,
  ],
})
export class Element3dViewerComponent {
  private readonly canvasRef =
    viewChild.required<ElementRef<HTMLCanvasElement>>('canvas');

  /** Contenu du maillage au format OBJ. */
  readonly obj = input<string | null>(null);
  /** Palette de couleurs par pièce (`{ nom_piece: "#rrggbb" }`). */
  readonly palette = input<Record<string, string> | null>(null);

  readonly loading = signal(false);
  readonly error = signal<string | null>(null);

  private renderer: THREE.WebGLRenderer | null = null;
  private scene: THREE.Scene | null = null;
  private camera: THREE.PerspectiveCamera | null = null;
  private controls: OrbitControls | null = null;
  private grid: THREE.GridHelper | null = null;
  private frame = 0;
  private resizeObserver: ResizeObserver | null = null;
  private currentModel: THREE.Object3D | null = null;
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    afterNextRender(() => this.initScene());
    effect(() => {
      const obj = this.obj();
      const palette = this.palette();
      if (obj) {
        this.loadModel(obj, palette ?? {});
      }
    });
    this.destroyRef.onDestroy(() => this.dispose());
  }

  private initScene(): void {
    const canvas = this.canvasRef().nativeElement;
    const width = canvas.clientWidth || 640;
    const height = canvas.clientHeight || 480;

    const renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      alpha: false,
    });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height, false);
    this.renderer = renderer;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xf4f5f7);
    this.scene = scene;

    const camera = new THREE.PerspectiveCamera(45, width / height, 0.05, 200);
    camera.position.set(1.6, 1.4, 2.2);
    this.camera = camera;

    // Décor minimal : sol quadrillé, lumière hémisphérique et directionnelle.
    const grid = new THREE.GridHelper(12, 24, 0x9aa0a6, 0xd5d8dc);
    grid.position.y = 0;
    scene.add(grid);
    this.grid = grid;

    scene.add(new THREE.HemisphereLight(0xffffff, 0xc8ccd1, 1.1));
    const key = new THREE.DirectionalLight(0xffffff, 1.4);
    key.position.set(2.5, 4, 2);
    scene.add(key);
    const fill = new THREE.DirectionalLight(0xffffff, 0.35);
    fill.position.set(-3, 2, -2);
    scene.add(fill);

    const controls = new OrbitControls(camera, canvas);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.target.set(0, 0.9, 0);
    this.controls = controls;

    this.resizeObserver = new ResizeObserver(() => this.resize());
    this.resizeObserver.observe(canvas);

    const animate = (): void => {
      this.frame = requestAnimationFrame(animate);
      controls.update();
      renderer.render(scene, camera);
    };
    animate();

    // Le modèle peut avoir été fourni avant l'initialisation de la scène.
    const pending = this.obj();
    if (pending) {
      this.loadModel(pending, this.palette() ?? {});
    }
  }

  private resize(): void {
    const canvas = this.canvasRef().nativeElement;
    const width = canvas.clientWidth || 640;
    const height = canvas.clientHeight || 480;
    this.renderer?.setSize(width, height, false);
    if (this.camera) {
      this.camera.aspect = width / height;
      this.camera.updateProjectionMatrix();
    }
  }

  private loadModel(obj: string, palette: Record<string, string>): void {
    const scene = this.scene;
    if (!scene) {
      return;
    }
    this.error.set(null);
    this.loading.set(true);
    try {
      const group = new OBJLoader().parse(obj);
      this.applyPalette(group, palette);
      this.removeCurrentModel();
      scene.add(group);
      this.currentModel = group;
      this.frameCamera(group);
    } catch {
      this.error.set(
        "La représentation 3D n'a pas pu être lue (fichier OBJ invalide).",
      );
    } finally {
      this.loading.set(false);
    }
  }

  /** Retire le maillage précédent (cas d'une régénération). */
  private removeCurrentModel(): void {
    const previous = this.currentModel;
    if (!previous) {
      return;
    }
    previous.traverse((child) => {
      if (child instanceof THREE.Mesh) {
        child.geometry.dispose();
        const materials = Array.isArray(child.material)
          ? child.material
          : [child.material];
        for (const item of materials) {
          item.dispose();
        }
      }
    });
    previous.removeFromParent();
    this.currentModel = null;
  }

  /** Applique la palette de couleurs à chaque pièce du maillage. */
  private applyPalette(group: THREE.Group, palette: Record<string, string>): void {
    group.traverse((child) => {
      if (!(child instanceof THREE.Mesh)) {
        return;
      }
      const material = new THREE.MeshStandardMaterial({
        color: resolveMeshColor(child.name, palette),
        roughness: 0.65,
        metalness: 0.05,
        side: THREE.DoubleSide,
      });
      child.material = material;
      child.castShadow = false;
    });
  }

  /** Cadre la caméra sur la boîte englobante du modèle. */
  private frameCamera(group: THREE.Group): void {
    const box = new THREE.Box3().setFromObject(group);
    if (box.isEmpty() || !this.camera || !this.controls) {
      return;
    }
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    const radius = Math.max(size.length() / 2, 0.25);
    const distance = radius / Math.sin((this.camera.fov * Math.PI) / 360) + radius;

    this.controls.target.copy(center);
    this.controls.minDistance = radius * 0.4;
    this.controls.maxDistance = distance * 4;
    this.camera.position.set(
      center.x + distance * 0.6,
      center.y + distance * 0.45,
      center.z + distance * 0.8,
    );
    this.camera.near = Math.max(radius / 100, 0.01);
    this.camera.far = distance * 20;
    this.camera.updateProjectionMatrix();
    this.controls.update();
    this.fitGround(center, size);
  }

  /** Adapte le sol quadrillé à l'extension de l'élément. */
  private fitGround(center: THREE.Vector3, size: THREE.Vector3): void {
    const previous = this.grid;
    if (!previous) {
      return;
    }
    const extent = Math.max(size.x, size.z, 1);
    const grid = new THREE.GridHelper(
      Math.max(extent * 4, 2),
      20,
      0x9aa0a6,
      0xd5d8dc,
    );
    grid.position.set(center.x, 0, center.z);
    this.scene?.add(grid);
    this.grid = grid;
    previous.removeFromParent();
    previous.geometry.dispose();
    (previous.material as THREE.Material).dispose();
  }

  private dispose(): void {
    cancelAnimationFrame(this.frame);
    this.resizeObserver?.disconnect();
    this.controls?.dispose();
    this.removeCurrentModel();
    this.grid?.geometry.dispose();
    (this.grid?.material as THREE.Material | undefined)?.dispose();
    this.grid = null;
    this.scene?.clear();
    this.renderer?.dispose();
    this.renderer = null;
    this.scene = null;
    this.camera = null;
    this.controls = null;
  }
}
