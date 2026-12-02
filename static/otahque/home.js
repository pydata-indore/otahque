import * as THREE from './vendor/three.module.js';

const canvas = document.querySelector('[data-home-scene]');

if (canvas) {
  const hero = canvas.closest('.home-hero');
  const reducedMotion = window.matchMedia(
    '(prefers-reduced-motion: reduce)'
  ).matches;

  try {
    const renderer = new THREE.WebGLRenderer({
      canvas,
      alpha: true,
      antialias: true,
    });
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 30);
    const artwork = new THREE.Group();
    const clock = new THREE.Clock();
    let frame = 0;

    camera.position.z = 8;
    artwork.position.x = 2.5;
    scene.add(artwork);

    const shell = new THREE.Mesh(
      new THREE.IcosahedronGeometry(1.55, 2),
      new THREE.MeshBasicMaterial({
        color: '#a8e7df',
        wireframe: true,
        transparent: true,
        opacity: 0.4,
      })
    );
    artwork.add(shell);

    const orbit = new THREE.Mesh(
      new THREE.TorusGeometry(2.1, 0.012, 8, 160),
      new THREE.MeshBasicMaterial({
        color: '#e9b96e',
        transparent: true,
        opacity: 0.82,
      })
    );
    orbit.rotation.set(0.8, 0.45, -0.35);
    artwork.add(orbit);

    const innerOrbit = new THREE.Mesh(
      new THREE.TorusGeometry(1.85, 0.009, 8, 160),
      new THREE.MeshBasicMaterial({
        color: '#9bd4fa',
        transparent: true,
        opacity: 0.55,
      })
    );
    innerOrbit.rotation.set(-0.55, 0.6, 0.5);
    artwork.add(innerOrbit);

    const nodeGeometry = new THREE.IcosahedronGeometry(0.12, 1);
    const nodeMaterial = new THREE.MeshBasicMaterial({
      color: '#f4cc87',
    });
    for (const point of [
      [-1.7, 0.6, 0.2],
      [1.4, 0.9, -0.3],
      [0.5, -1.4, 0.1],
    ]) {
      const node = new THREE.Mesh(nodeGeometry, nodeMaterial);
      node.position.set(...point);
      artwork.add(node);
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    renderer.outputColorSpace = THREE.SRGBColorSpace;

    function resize() {
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      if (!width || !height) return;
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.position.x = width < 700 ? 0.4 : 0;
      artwork.position.x = width < 700 ? 1.05 : 2.5;
      camera.updateProjectionMatrix();
      renderer.render(scene, camera);
    }

    function animate() {
      frame = 0;
      if (document.hidden) return;
      const elapsed = clock.getElapsedTime();
      artwork.rotation.y = elapsed * 0.1;
      artwork.rotation.x = Math.sin(elapsed * 0.12) * 0.06;
      renderer.render(scene, camera);
      frame = requestAnimationFrame(animate);
    }

    function play() {
      if (!reducedMotion && !document.hidden && !frame) {
        frame = requestAnimationFrame(animate);
      }
    }

    const observer = new ResizeObserver(resize);
    observer.observe(hero);
    resize();
    canvas.dataset.homeScene = 'ready';
    document.addEventListener('visibilitychange', play);
    play();
  } catch {
    canvas.dataset.homeScene = 'failed';
  }
}
