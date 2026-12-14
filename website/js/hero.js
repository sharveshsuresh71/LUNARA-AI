/*
 * LUNARA hero scene: a domed moonstone, a cratered moon and a lotus-style flower.
 * All geometry and textures are generated in code. No external models or media.
 * Three.js is vendored in ../vendor/three.
 */
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const host = document.getElementById("hero-3d");
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

if (!host || !webglAvailable()) {
  document.documentElement.classList.add("no-3d");
} else {
  start();
}

/* ---------- helpers ---------- */

// Smooth pseudo-random field from summed sines (deterministic, no textures needed).
function field(x, y, z) {
  return (
    Math.sin(x * 2.1 + y * 1.3) * 0.5 +
    Math.sin(y * 2.7 - z * 1.9 + 1.2) * 0.35 +
    Math.sin(z * 3.3 + x * 1.7 - 0.4) * 0.25 +
    Math.sin(x * 5.9 + y * 4.1 + z * 3.7) * 0.12
  );
}

// Seeded random so the moon's craters are the same on every load.
function rng(seed) {
  let s = seed;
  return () => ((s = (s * 16807) % 2147483647) / 2147483647);
}

// Crater texture: grey maria, bright highlands, and craters with lit rims and shadowed floors.
function moonCanvas(size = 1024) {
  const c = document.createElement("canvas");
  c.width = c.height = size;
  const g = c.getContext("2d");
  g.fillStyle = "#b9b6c4";
  g.fillRect(0, 0, size, size);
  const rand = rng(42);
  for (let i = 0; i < 26; i++) {           // darker maria
    const x = rand() * size, y = rand() * size, r = 60 + rand() * 140;
    const grad = g.createRadialGradient(x, y, 0, x, y, r);
    grad.addColorStop(0, "rgba(70,68,84,0.55)");
    grad.addColorStop(1, "rgba(70,68,84,0)");
    g.fillStyle = grad;
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
  }
  for (let i = 0; i < 420; i++) {          // craters
    const x = rand() * size, y = rand() * size, r = 2 + Math.pow(rand(), 3) * 46;
    g.fillStyle = "rgba(60,58,72,0.38)";
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
    g.strokeStyle = "rgba(255,255,255,0.35)";
    g.lineWidth = Math.max(1, r * 0.12);
    g.beginPath(); g.arc(x + r * 0.12, y + r * 0.12, r * 0.92, 0.6, 2.8); g.stroke();
  }
  return c;
}

// Lotus petal: an elongated, slightly flattened ellipsoid that tapers toward its tip.
function petalGeometry() {
  const geo = new THREE.SphereGeometry(1, 96, 96);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const t = (y + 1) / 2;                                   // 0 at base, 1 at tip
    const width = 0.42 * Math.pow(Math.sin(Math.PI * Math.min(Math.max(t, 0), 1)), 0.6) + 0.02;
    const cup = (1 - Math.abs(x) * 0.8) * 0.12;             // cup the sides inward
    p.setXYZ(i, x * width, t * 1.25, z * 0.08 + cup * (1 - Math.abs(x)) * 0.4);
  }
  geo.computeVertexNormals();
  return geo;
}

function start() {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  host.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.03).texture;
  scene.environmentIntensity = 0.9;

  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
  camera.position.set(0, 0, 12);

  // Soft key from upper-right, cool fill from the left, faint rim from behind.
  const key = new THREE.DirectionalLight(0xfff4ea, 2.4);
  key.position.set(4, 5, 6);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.radius = 6;
  key.shadow.bias = -0.0005;
  const fill = new THREE.DirectionalLight(0xb9c9ff, 0.7);
  fill.position.set(-6, 1, 4);
  const rim = new THREE.DirectionalLight(0xc9b6ff, 1.8);
  rim.position.set(-3, 3, -5);
  scene.add(key, fill, rim);

  // ----- Moonstone: a smooth, domed cabochon with a soft glassy body and pearly sheen -----
  const stoneGeo = new THREE.SphereGeometry(1.4, 256, 256);
  const sp = stoneGeo.attributes.position;
  for (let i = 0; i < sp.count; i++) {
    const x = sp.getX(i), y = sp.getY(i), z = sp.getZ(i);
    const n = field(x, y, z) * 0.012;                 // barely perceptible organic irregularity
    // Upright oval cabochon: taller than wide, with a smooth dome and a softer, slightly rounder base.
    sp.setXYZ(i, x * (1 + n) * 0.92, y * (1 + n) * 1.18, z * (1 + n) * 0.9);
  }
  stoneGeo.computeVertexNormals();
  const stone = new THREE.Mesh(
    stoneGeo,
    new THREE.MeshPhysicalMaterial({
      color: 0xdfe6ff,
      roughness: 0.1,
      metalness: 0,
      transmission: 0.35,
      thickness: 1.2,
      attenuationColor: new THREE.Color(0xbfd0ff),
      attenuationDistance: 1.4,
      ior: 1.52,
      clearcoat: 1,
      clearcoatRoughness: 0.04,
      iridescence: 0.6,
      iridescenceIOR: 1.4,
      iridescenceThicknessRange: [250, 500],
      sheen: 0.7,
      sheenColor: new THREE.Color(0x9fb6ff),
      sheenRoughness: 0.5,
      specularIntensity: 1,
      envMapIntensity: 1.4,
    })
  );
  stone.castShadow = true;

  // ----- Moon: a full sphere with generated maria and craters -----
  const moonCanvasEl = moonCanvas();
  const moonTex = new THREE.CanvasTexture(moonCanvasEl);
  moonTex.colorSpace = THREE.SRGBColorSpace;
  const moon = new THREE.Mesh(
    new THREE.SphereGeometry(0.9, 128, 128),
    new THREE.MeshStandardMaterial({
      map: moonTex,
      bumpMap: moonTex,
      bumpScale: 0.035,
      roughness: 0.92,
      metalness: 0,
    })
  );
  moon.castShadow = true;
  moon.receiveShadow = true;

  // ----- Flower: eight cupped lotus petals in two rings, with a pearl-like centre -----
  const flower = new THREE.Group();
  const petalGeo = petalGeometry();
  const petalMat = new THREE.MeshPhysicalMaterial({
    color: 0xcdbcff,
    roughness: 0.38,
    metalness: 0,
    clearcoat: 0.5,
    clearcoatRoughness: 0.25,
    sheen: 0.6,
    sheenColor: new THREE.Color(0xeee6ff),
    sheenRoughness: 0.4,
    transmission: 0.15,
    thickness: 0.4,
    side: THREE.DoubleSide,
  });
  for (let ring = 0; ring < 2; ring++) {
    for (let i = 0; i < 8; i++) {
      const petal = new THREE.Mesh(petalGeo, petalMat);
      const tilt = ring === 0 ? 0.5 : 0.18;
      const scale = ring === 0 ? 1 : 0.78;
      petal.scale.setScalar(scale);
      petal.position.y = 0;
      petal.rotation.set(tilt, 0, (i / 8) * Math.PI * 2 + ring * 0.4);
      petal.castShadow = true;
      flower.add(petal);
    }
  }
  const pearl = new THREE.Mesh(
    new THREE.SphereGeometry(0.2, 96, 96),
    new THREE.MeshPhysicalMaterial({ color: 0xfff9f2, roughness: 0.12, clearcoat: 1, iridescence: 0.6, iridescenceIOR: 1.6 })
  );
  pearl.position.set(0, 0, 0.12);
  flower.add(pearl);
  flower.scale.setScalar(0.95);

  // ----- Layout: moonstone centre, moon upper-left, flower lower-right -----
  const stage = new THREE.Group();
  stage.add(stone);
  moon.position.set(-2.55, 1.6, -1.2);
  flower.position.set(2.1, -1.05, 0.5);
  flower.rotation.x = -0.35;
  stage.add(moon, flower);
  scene.add(stage);

  // ----- Sizing -----
  function resize() {
    const w = host.clientWidth || 1;
    const h = host.clientHeight || 1;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.position.z = w / h < 0.9 ? 14 : 12;
    camera.updateProjectionMatrix();
  }
  resize();
  new ResizeObserver(resize).observe(host);

  // ----- Pointer parallax (ignored under reduced motion) -----
  const pointer = { x: 0, y: 0 };
  window.addEventListener("pointermove", (e) => {
    pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
    pointer.y = (e.clientY / window.innerHeight) * 2 - 1;
  }, { passive: true });

  // ----- Animation: only while the hero is on screen -----
  let frame = 0;
  const clock = new THREE.Clock();

  function render(t) {
    stone.rotation.y = t * 0.18;
    stone.position.y = Math.sin(t * 0.6) * 0.06;
    moon.rotation.y = t * 0.05;
    moon.position.y = 1.6 + Math.sin(t * 0.7) * 0.1;
    flower.rotation.z = -t * 0.12;
    stage.rotation.y += ((reduceMotion ? 0 : pointer.x * 0.22) - stage.rotation.y) * 0.06;
    stage.rotation.x += ((reduceMotion ? 0 : pointer.y * 0.12) - stage.rotation.x) * 0.06;
    renderer.render(scene, camera);
  }

  function loop() {
    frame = requestAnimationFrame(loop);
    render(clock.getElapsedTime());
  }

  if (reduceMotion) {
    render(0);
  } else {
    new IntersectionObserver((entries) => {
      const visible = entries[0].isIntersecting;
      if (visible && !frame) loop();
      if (!visible && frame) { cancelAnimationFrame(frame); frame = 0; }
    }, { threshold: 0.05 }).observe(host);
    loop();
  }

  // ----- Teardown -----
  window.addEventListener("pagehide", () => {
    cancelAnimationFrame(frame);
    scene.traverse((o) => {
      o.geometry?.dispose();
      (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => {
        if (!m) return;
        ["map", "bumpMap"].forEach((k) => m[k]?.dispose?.());
        m.dispose();
      });
    });
    pmrem.dispose();
    renderer.dispose();
  });
}
