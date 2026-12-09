// "The Gathering": three linked rings on a plinth, the home
// page's one 3D piece. Separate rings drift in and link up:
// people arriving and becoming a community. It is
// decoration (aria-hidden); the SVG beside it says the same
// thing without WebGL. Bundled by scripts/build_js.mjs
// against three 0.187.0, and loaded only on the home page.
import {
  BackSide,
  BoxGeometry,
  CanvasTexture,
  CylinderGeometry,
  DirectionalLight,
  Group,
  HemisphereLight,
  MathUtils,
  Mesh,
  MeshBasicMaterial,
  MeshPhysicalMaterial,
  MeshStandardMaterial,
  NeutralToneMapping,
  PCFShadowMap,
  PerspectiveCamera,
  PlaneGeometry,
  PMREMGenerator,
  Scene,
  SRGBColorSpace,
  TorusGeometry,
  WebGLRenderer,
} from 'three';

// The palette, as the ceramic and metal would show it.
const CLAY = '#b24c30';
const IVORY = '#efe6d3';
const OLIVE = '#55663f';
const BRASS = '#c6a36a';
// A cool stone: the warm studio light brings it back to a
// neutral grey on the white page, not cream.
const PLINTH = '#b3bcc0';

// Linked positions: a chain of three. The middle ring lies
// flat; the outer two stand through it. Spacing D links each
// pair (D < 2R) and keeps the outer two apart (D > R + 2
// tubes), with 0.7R of air wherever two rings pass.
const R = 0.74;
const TUBE = 0.13;
const D = 1.3 * R;
const FINAL = [
  { position: [-D, 0, 0], rotation: [0, 0.3, 0] },
  { position: [0, 0, 0], rotation: [Math.PI / 2, 0, 0] },
  { position: [D, 0, 0], rotation: [0, -0.3, 0] },
];
// Where each ring starts, before they come together.
const START = [
  { position: [-2.3, 0.55, -0.6], rotation: [0.6, -0.9, 0.4] },
  { position: [0.1, 1.55, 0.5], rotation: [0.4, 0.8, -0.6] },
  { position: [2.3, -0.35, -0.4], rotation: [-0.5, 0.7, -0.3] },
];

const easeOutExpo = (t) => (t >= 1 ? 1 : 1 - 2 ** (-10 * t));

/**
 * A soft studio, rendered once into an environment map so
 * the glaze and the brass have something to reflect.
 */
function studio(renderer) {
  const room = new Scene();
  const box = new Mesh(
    new BoxGeometry(12, 8, 12),
    new MeshBasicMaterial({ color: '#7d756a', side: BackSide }),
  );
  room.add(box);
  const panels = [];
  for (const [x, y, z, w, h, strength] of [
    [-4.5, 2.5, 2, 4, 3, 3.2],
    [4.8, 1.5, -1, 2.5, 4, 1.8],
    [0, 3.9, 0, 5, 5, 1.4],
  ]) {
    const panel = new Mesh(
      new PlaneGeometry(w, h),
      new MeshBasicMaterial({ color: '#fff4e2' }),
    );
    panel.material.color.multiplyScalar(strength);
    panel.position.set(x, y, z);
    panel.lookAt(0, 0, 0);
    room.add(panel);
    panels.push(panel);
  }
  const pmrem = new PMREMGenerator(renderer);
  const target = pmrem.fromScene(room, 0.04);
  pmrem.dispose();
  box.geometry.dispose();
  box.material.dispose();
  for (const panel of panels) {
    panel.geometry.dispose();
    panel.material.dispose();
  }
  return target;
}

/** A radial shadow under the plinth: cheap, and soft. */
function contactShadow() {
  const size = 128;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const context = canvas.getContext('2d');
  const gradient = context.createRadialGradient(
    size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  gradient.addColorStop(0, 'rgba(35, 37, 32, 0.34)');
  gradient.addColorStop(0.55, 'rgba(35, 37, 32, 0.12)');
  gradient.addColorStop(1, 'rgba(35, 37, 32, 0)');
  context.fillStyle = gradient;
  context.fillRect(0, 0, size, size);
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  return new Mesh(
    new PlaneGeometry(4.6, 1.5),
    new MeshBasicMaterial({
      map: texture, transparent: true, depthWrite: false,
    }),
  );
}

/**
 * Start the artwork on a canvas. Returns null when WebGL
 * cannot start, otherwise { setScroll, dispose }.
 */
export function startGathering(canvas, options = {}) {
  const { still = false, pointer = false } = options;
  let renderer;
  try {
    renderer = new WebGLRenderer({
      canvas, alpha: true, antialias: true,
      powerPreference: 'low-power',
    });
  } catch {
    return null;
  }
  const ratio = Math.min(window.devicePixelRatio, 1.75);
  renderer.setPixelRatio(ratio);
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.toneMapping = NeutralToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;

  const scene = new Scene();
  const environment = studio(renderer);
  scene.environment = environment.texture;

  const camera = new PerspectiveCamera(30, 1, 0.1, 40);
  // From a little above, so the flat ring opens into an
  // ellipse instead of reading as a bar.
  camera.position.set(0, 2.6, 8);
  camera.lookAt(0, -0.35, 0);

  scene.add(new HemisphereLight('#fff6e8', '#8a7a66', 0.9));
  const key = new DirectionalLight('#fff1dc', 2.4);
  key.position.set(-3.5, 6, 4);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.radius = 5;
  key.shadow.bias = -0.0004;
  Object.assign(key.shadow.camera, {
    left: -3, right: 3, top: 3, bottom: -3, near: 1, far: 16,
  });
  scene.add(key);
  const rim = new DirectionalLight('#ffd9c2', 0.8);
  rim.position.set(4, 2, -4);
  scene.add(rim);

  const art = new Group();
  scene.add(art);

  // The rings: glazed terracotta, matt ivory, and olive.
  const ringGeometry = new TorusGeometry(R, TUBE, 28, 96);
  const materials = [
    new MeshPhysicalMaterial({
      color: CLAY, roughness: 0.48, clearcoat: 0.55,
      clearcoatRoughness: 0.35, envMapIntensity: 0.8,
    }),
    new MeshPhysicalMaterial({
      color: IVORY, roughness: 0.62, sheen: 0.4,
      sheenColor: '#ffffff', envMapIntensity: 0.7,
    }),
    new MeshPhysicalMaterial({
      color: OLIVE, roughness: 0.55, clearcoat: 0.3,
      clearcoatRoughness: 0.5, envMapIntensity: 0.75,
    }),
  ];
  const rings = materials.map((material) => {
    const ring = new Mesh(ringGeometry, material);
    ring.castShadow = true;
    ring.receiveShadow = true;
    art.add(ring);
    return ring;
  });

  // A thin brass hoop: the one metal detail.
  const hoopGeometry = new TorusGeometry(1.75, 0.016, 8, 160);
  const brass = new MeshStandardMaterial({
    color: BRASS, metalness: 0.9, roughness: 0.28,
  });
  const hoop = new Mesh(hoopGeometry, brass);
  hoop.rotation.set(Math.PI / 2 - 0.22, 0, 0.12);
  hoop.position.y = -0.95;
  art.add(hoop);

  // The plinth: two stacked drums, like a gallery stand.
  const plinthMaterial = new MeshStandardMaterial({
    color: PLINTH, roughness: 0.85, envMapIntensity: 0.5,
  });
  const drumGeometry = new CylinderGeometry(1.5, 1.55, 0.2, 72);
  const capGeometry = new CylinderGeometry(1.05, 1.1, 0.1, 72);
  const drum = new Mesh(drumGeometry, plinthMaterial);
  drum.position.y = -1.48;
  drum.receiveShadow = true;
  const cap = new Mesh(capGeometry, plinthMaterial);
  cap.position.y = -1.31;
  cap.receiveShadow = true;
  cap.castShadow = true;
  scene.add(drum, cap);

  const shadow = contactShadow();
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = -1.6;
  scene.add(shadow);

  art.position.y = 0.05;
  art.rotation.set(0.22, -0.35, 0.1);

  // Motion state: the entrance, an idle drift, the pointer,
  // and how far the hero has scrolled away.
  const began = performance.now();
  const ENTRANCE = 2400;
  let scroll = 0;
  let tiltX = 0;
  let tiltY = 0;
  let aimX = 0;
  let aimY = 0;
  let frame = 0;
  let visible = true;
  let alive = true;

  function pose(progress) {
    rings.forEach((ring, index) => {
      // Each ring arrives a little after the one before.
      const local = MathUtils.clamp(
        (progress - index * 0.12) / 0.76, 0, 1);
      const t = easeOutExpo(local);
      const from = START[index];
      const to = FINAL[index];
      ring.position.set(
        MathUtils.lerp(from.position[0], to.position[0], t),
        MathUtils.lerp(from.position[1], to.position[1], t),
        MathUtils.lerp(from.position[2], to.position[2], t),
      );
      ring.rotation.set(
        MathUtils.lerp(from.rotation[0], to.rotation[0], t),
        MathUtils.lerp(from.rotation[1], to.rotation[1], t),
        MathUtils.lerp(from.rotation[2], to.rotation[2], t),
      );
    });
    hoop.scale.setScalar(0.85 + 0.15 * easeOutExpo(progress));
  }

  function render(now) {
    const elapsed = now - began;
    const progress = still ? 1 : Math.min(elapsed / ENTRANCE, 1);
    pose(progress);
    if (!still) {
      // A slow, small drift; never a spin.
      const seconds = elapsed / 1000;
      tiltX += (aimX - tiltX) * 0.06;
      tiltY += (aimY - tiltY) * 0.06;
      art.rotation.y = -0.35 + Math.sin(seconds * 0.22) * 0.12
        + tiltX * 0.28 + scroll * 0.55;
      art.rotation.x = 0.22 + tiltY * 0.1 - scroll * 0.12;
      art.position.y = 0.05 + Math.sin(seconds * 0.6) * 0.035;
    }
    renderer.render(scene, camera);
  }

  function loop(now) {
    frame = 0;
    if (!alive || !visible || document.hidden) {
      return;
    }
    render(now);
    frame = requestAnimationFrame(loop);
  }

  function play() {
    if (still) {
      render(performance.now());
    } else if (!frame && alive && visible && !document.hidden) {
      frame = requestAnimationFrame(loop);
    }
  }

  function resize() {
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) {
      return;
    }
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    // Narrow frames step the camera back, so nothing crops.
    camera.position.z = width / height < 0.9 ? 9.6 : 8;
    camera.updateProjectionMatrix();
    if (still || !frame) {
      render(performance.now());
    }
  }

  const sized = new ResizeObserver(resize);
  sized.observe(canvas);
  const seen = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    play();
  });
  seen.observe(canvas);
  document.addEventListener('visibilitychange', play);

  function onPointer(event) {
    aimX = (event.clientX / window.innerWidth) * 2 - 1;
    aimY = (event.clientY / window.innerHeight) * 2 - 1;
  }
  if (pointer && !still) {
    window.addEventListener('pointermove', onPointer,
      { passive: true });
  }

  function onLost(event) {
    event.preventDefault();
    alive = false;
    canvas.dispatchEvent(new CustomEvent('gathering:lost'));
  }
  canvas.addEventListener('webglcontextlost', onLost);

  resize();
  play();

  return {
    setScroll(value) {
      scroll = value;
      if (still) {
        return;
      }
      play();
    },
    dispose() {
      alive = false;
      cancelAnimationFrame(frame);
      sized.disconnect();
      seen.disconnect();
      document.removeEventListener('visibilitychange', play);
      window.removeEventListener('pointermove', onPointer);
      canvas.removeEventListener('webglcontextlost', onLost);
      for (const geometry of [ringGeometry, hoopGeometry,
                              drumGeometry, capGeometry,
                              shadow.geometry]) {
        geometry.dispose();
      }
      for (const material of [...materials, brass,
                              plinthMaterial]) {
        material.dispose();
      }
      shadow.material.map.dispose();
      shadow.material.dispose();
      environment.dispose();
      renderer.dispose();
    },
  };
}
