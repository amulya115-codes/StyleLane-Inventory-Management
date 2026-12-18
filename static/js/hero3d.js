/**
 * StyleLane Interactive 3D Couture Hero Backdrop (Three.js)
 * Renders luxury floating champagne-gold rings, blush silk crystal facets,
 * and subtle runway ambient shimmer that responds smoothly to mouse movement.
 */
(function () {
  const canvas = document.getElementById("hero-3d-canvas");
  if (!canvas || typeof THREE === "undefined") {
    return;
  }

  const section = canvas.parentElement;
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100);
  camera.position.set(0, 0, 12);

  function resize() {
    const w = section.clientWidth || window.innerWidth;
    const h = section.clientHeight || 680;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  resize();
  window.addEventListener("resize", resize);

  // Lighting: Warm champagne key light + soft blush pink fill
  const ambient = new THREE.AmbientLight(0xfff5ec, 0.9);
  scene.add(ambient);

  const keyLight = new THREE.DirectionalLight(0xffe6d0, 1.3);
  keyLight.position.set(5, 7, 8);
  scene.add(keyLight);

  const pinkLight = new THREE.PointLight(0xe8b4b8, 1.6, 30);
  pinkLight.position.set(-5, -2, 6);
  scene.add(pinkLight);

  const group = new THREE.Group();
  scene.add(group);

  // Sculptural couture torus rings
  const ringMatGold = new THREE.MeshStandardMaterial({
    color: 0xc9a374,
    metalness: 0.72,
    roughness: 0.25,
    transparent: true,
    opacity: 0.45,
  });
  const ringMatBlush = new THREE.MeshStandardMaterial({
    color: 0xe8b4b8,
    metalness: 0.45,
    roughness: 0.28,
    transparent: true,
    opacity: 0.38,
  });

  const outerRing = new THREE.Mesh(new THREE.TorusGeometry(3.9, 0.045, 24, 120), ringMatGold);
  outerRing.position.set(3.2, 0.2, -2);
  outerRing.rotation.set(0.45, 0.25, 0);
  group.add(outerRing);

  const innerRing = new THREE.Mesh(new THREE.TorusGeometry(2.7, 0.035, 24, 100), ringMatBlush);
  innerRing.position.set(3.2, 0.2, -1.6);
  innerRing.rotation.set(-0.5, 0.4, 0.2);
  group.add(innerRing);

  // Floating faceted crystal silhouettes (fashion prism accents)
  const crystalGeo = new THREE.OctahedronGeometry(0.42, 0);
  const crystalMat = new THREE.MeshStandardMaterial({
    color: 0xf7d6d9,
    metalness: 0.35,
    roughness: 0.15,
    transparent: true,
    opacity: 0.6,
  });

  const crystals = [];
  const positions = [
    [-4.8, 2.4, -2.5],
    [-3.6, -2.3, -3.0],
    [0.5, 3.1, -3.2],
    [5.8, -2.6, -2.2],
    [1.1, -3.0, -2.4],
  ];
  positions.forEach(([x, y, z], idx) => {
    const mesh = new THREE.Mesh(crystalGeo, crystalMat);
    mesh.position.set(x, y, z);
    mesh.scale.setScalar(0.75 + (idx % 3) * 0.25);
    scene.add(mesh);
    crystals.push({ mesh, baseY: y, phase: idx * 1.1 });
  });

  // Soft gold dust particles
  const particleCount = 90;
  const pGeo = new THREE.BufferGeometry();
  const pArr = new Float32Array(particleCount * 3);
  for (let i = 0; i < particleCount; i++) {
    pArr[i * 3] = (Math.random() - 0.5) * 18;
    pArr[i * 3 + 1] = (Math.random() - 0.5) * 10;
    pArr[i * 3 + 2] = (Math.random() - 0.5) * 6 - 2;
  }
  pGeo.setAttribute("position", new THREE.BufferAttribute(pArr, 3));
  const pMat = new THREE.PointsMaterial({
    color: 0xc9838a,
    size: 0.065,
    transparent: true,
    opacity: 0.55,
  });
  const particles = new THREE.Points(pGeo, pMat);
  scene.add(particles);

  let targetX = 0;
  let targetY = 0;
  window.addEventListener("mousemove", (e) => {
    targetX = (e.clientX / window.innerWidth - 0.5) * 0.65;
    targetY = (e.clientY / window.innerHeight - 0.5) * 0.45;
  });

  const clock = new THREE.Clock();
  function animate() {
    requestAnimationFrame(animate);
    const t = clock.getElapsedTime();

    outerRing.rotation.z = t * 0.14;
    outerRing.rotation.x = 0.45 + Math.sin(t * 0.4) * 0.1;
    innerRing.rotation.z = -t * 0.2;
    innerRing.rotation.y = 0.4 + Math.cos(t * 0.35) * 0.12;

    crystals.forEach((c) => {
      c.mesh.rotation.y = t * 0.5 + c.phase;
      c.mesh.rotation.x = t * 0.3 + c.phase;
      c.mesh.position.y = c.baseY + Math.sin(t * 0.9 + c.phase) * 0.28;
    });

    particles.rotation.y = t * 0.03;
    camera.position.x += (targetX - camera.position.x) * 0.04;
    camera.position.y += (-targetY - camera.position.y) * 0.04;
    camera.lookAt(0, 0, 0);

    renderer.render(scene, camera);
  }
  animate();
})();
