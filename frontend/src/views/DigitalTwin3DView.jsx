import { useEffect, useRef, useState, useCallback } from 'react';
import * as THREE from 'three';
import { Sparkles, X, Users, Building2 } from 'lucide-react';

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const USER_ID = 'urn:ngsi-ld:TouristProfile:SICUE00001';

/* ── colour helpers ── */
const lerpColor = (pct) => {
  const t = Math.max(0, Math.min(1, pct / 100));
  const r = Math.round(34 + t * (239 - 34));
  const g = Math.round(197 - t * (197 - 68));
  const b = Math.round(94 - t * (94 - 68));
  return new THREE.Color(`rgb(${r},${g},${b})`);
};

/* ── procedural builders ── */
function buildStadium(color) {
  const g = new THREE.Group();
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(1.6, 0.45, 8, 24),
    new THREE.MeshStandardMaterial({ color, roughness: 0.5, metalness: 0.15 })
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.5;
  g.add(ring);
  const floor = new THREE.Mesh(
    new THREE.CylinderGeometry(1.2, 1.2, 0.1, 24),
    new THREE.MeshStandardMaterial({ color: '#1e293b', roughness: 0.9 })
  );
  floor.position.y = 0.05;
  g.add(floor);
  return g;
}

function buildMuseum(color) {
  const g = new THREE.Group();
  const base = new THREE.Mesh(
    new THREE.BoxGeometry(3, 0.3, 2),
    new THREE.MeshStandardMaterial({ color, roughness: 0.5, metalness: 0.1 })
  );
  base.position.y = 0.15;
  g.add(base);
  for (let i = 0; i < 4; i++) {
    const pillar = new THREE.Mesh(
      new THREE.CylinderGeometry(0.1, 0.1, 1.8, 8),
      new THREE.MeshStandardMaterial({ color: '#e2e8f0', roughness: 0.3, metalness: 0.2 })
    );
    pillar.position.set(-1 + i * 0.66, 1.2, 0.85);
    g.add(pillar);
  }
  const roof = new THREE.Mesh(
    new THREE.ConeGeometry(1.8, 0.7, 4),
    new THREE.MeshStandardMaterial({ color, roughness: 0.4, metalness: 0.15 })
  );
  roof.rotation.y = Math.PI / 4;
  roof.position.y = 2.45;
  g.add(roof);
  return g;
}

function buildBar(color) {
  const g = new THREE.Group();
  const box = new THREE.Mesh(
    new THREE.BoxGeometry(1.8, 1.6, 1.8),
    new THREE.MeshStandardMaterial({ color, roughness: 0.4, metalness: 0.1 })
  );
  box.position.y = 0.8;
  g.add(box);
  const neon = new THREE.Mesh(
    new THREE.BoxGeometry(1.2, 0.12, 0.05),
    new THREE.MeshStandardMaterial({ color: '#c084fc', emissive: '#a855f7', emissiveIntensity: 2, roughness: 0.2 })
  );
  neon.position.set(0, 1.5, 0.93);
  g.add(neon);
  return g;
}

function buildPlaza(color) {
  const g = new THREE.Group();
  const disc = new THREE.Mesh(
    new THREE.CylinderGeometry(2, 2, 0.15, 32),
    new THREE.MeshStandardMaterial({ color, roughness: 0.6 })
  );
  disc.position.y = 0.08;
  g.add(disc);
  const fountain = new THREE.Mesh(
    new THREE.SphereGeometry(0.35, 16, 16),
    new THREE.MeshStandardMaterial({ color: '#38bdf8', roughness: 0.2, metalness: 0.4 })
  );
  fountain.position.y = 0.5;
  g.add(fountain);
  return g;
}

function buildLandmark(color) {
  const g = new THREE.Group();
  const base2 = new THREE.Mesh(
    new THREE.BoxGeometry(1, 0.5, 1),
    new THREE.MeshStandardMaterial({ color, roughness: 0.5 })
  );
  base2.position.y = 0.25;
  g.add(base2);
  const obelisk = new THREE.Mesh(
    new THREE.ConeGeometry(0.35, 2.2, 4),
    new THREE.MeshStandardMaterial({ color: '#f8fafc', roughness: 0.3, metalness: 0.3 })
  );
  obelisk.position.y = 1.6;
  g.add(obelisk);
  return g;
}

function buildBeach(color) {
  const g = new THREE.Group();
  const sand = new THREE.Mesh(
    new THREE.CylinderGeometry(2, 2.3, 0.2, 6),
    new THREE.MeshStandardMaterial({ color: '#fbbf24', roughness: 0.95 })
  );
  sand.position.y = 0.1;
  g.add(sand);
  const wave = new THREE.Mesh(
    new THREE.TorusGeometry(1.4, 0.12, 6, 20, Math.PI),
    new THREE.MeshStandardMaterial({ color, roughness: 0.3, transparent: true, opacity: 0.7 })
  );
  wave.rotation.x = -Math.PI / 2;
  wave.position.set(0, 0.25, 0.5);
  g.add(wave);
  return g;
}

const BUILDERS = { stadium: buildStadium, museum: buildMuseum, bar: buildBar, plaza: buildPlaza, landmark: buildLandmark, beach: buildBeach, library: buildLandmark, university: buildLandmark };

/* ── meeple ── */
function createMeeple(color) {
  const g = new THREE.Group();
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.22, 12, 12), new THREE.MeshStandardMaterial({ color, roughness: 0.4 }));
  head.position.y = 1.05;
  g.add(head);
  const body = new THREE.Mesh(new THREE.ConeGeometry(0.28, 0.7, 8), new THREE.MeshStandardMaterial({ color, roughness: 0.45 }));
  body.position.y = 0.5;
  g.add(body);
  return g;
}

/* ── positions for 4 buildings ── */
const POSITIONS = [
  { x: -5, z: -4 }, { x: 5, z: -4 }, { x: -5, z: 4 }, { x: 5, z: 4 },
];

export default function DigitalTwin3DView() {
  const mountRef = useRef(null);
  const stateRef = useRef({ renderer: null, scene: null, camera: null, raf: 0, groups: [], raycaster: new THREE.Raycaster(), mouse: new THREE.Vector2(), tweenTarget: null });
  const [hubData, setHubData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState('');

  /* fetch */
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const r = await fetch(`${API}/3d-social-hub/${USER_ID}`);
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        const d = await r.json();
        if (alive) { setHubData(d); setLoading(false); }
      } catch (e) { if (alive) { setError(e.message); setLoading(false); } }
    })();
    return () => { alive = false; };
  }, []);

  /* scene init */
  useEffect(() => {
    const el = mountRef.current;
    if (!el) return;
    const S = stateRef.current;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#07111f');
    scene.fog = new THREE.Fog('#07111f', 30, 80);
    S.scene = scene;

    const camera = new THREE.PerspectiveCamera(50, el.clientWidth / el.clientHeight, 0.1, 200);
    camera.position.set(0, 14, 20);
    camera.lookAt(0, 0, 0);
    S.camera = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(el.clientWidth, el.clientHeight);
    renderer.shadowMap.enabled = true;
    S.renderer = renderer;
    el.appendChild(renderer.domElement);

    scene.add(new THREE.AmbientLight('#9fb7d9', 1.3));
    const key = new THREE.DirectionalLight('#ffffff', 2);
    key.position.set(12, 20, 10);
    key.castShadow = true;
    scene.add(key);
    scene.add(new THREE.DirectionalLight('#60a5fa', 0.6).translateX(-10).translateY(6));

    const grid = new THREE.GridHelper(40, 20, '#1d4ed8', '#1f2937');
    grid.position.y = 0.01;
    scene.add(grid);

    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(50, 50),
      new THREE.MeshStandardMaterial({ color: '#0f172a', roughness: 0.98 })
    );
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    scene.add(ground);

    /* auto-orbit when not tweening */
    const animate = () => {
      const t = performance.now() * 0.00025;
      if (S.tweenTarget) {
        camera.position.lerp(S.tweenTarget.pos, 0.04);
        const lookTarget = S.tweenTarget.look;
        const cl = new THREE.Vector3();
        camera.getWorldDirection(cl);
        cl.multiplyScalar(10).add(camera.position);
        cl.lerp(lookTarget, 0.04);
        camera.lookAt(cl);
        if (camera.position.distanceTo(S.tweenTarget.pos) < 0.3) S.tweenTarget = null;
      } else {
        camera.position.x = Math.sin(t) * 18;
        camera.position.z = Math.cos(t) * 18;
        camera.position.y = 13 + Math.sin(t * 1.5) * 1.2;
        camera.lookAt(0, 0, 0);
      }
      renderer.render(scene, camera);
      S.raf = requestAnimationFrame(animate);
    };
    animate();

    const onResize = () => {
      if (!el) return;
      camera.aspect = el.clientWidth / el.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(el.clientWidth, el.clientHeight);
    };
    window.addEventListener('resize', onResize);

    return () => {
      window.removeEventListener('resize', onResize);
      cancelAnimationFrame(S.raf);
      renderer.dispose();
      if (el.contains(renderer.domElement)) el.removeChild(renderer.domElement);
    };
  }, []);

  /* build 3D objects when data arrives */
  useEffect(() => {
    const S = stateRef.current;
    if (!S.scene || !hubData?.hub_events?.length) return;

    // clear old groups
    S.groups.forEach(g => { S.scene.remove(g); g.traverse(c => { if (c.geometry) c.geometry.dispose(); if (c.material) c.material.dispose(); }); });
    S.groups = [];

    hubData.hub_events.forEach((ev, i) => {
      const pos = POSITIONS[i] || { x: 0, z: 0 };
      const color = lerpColor(ev.occupancy_pct);
      const builderFn = BUILDERS[ev.building_type] || buildLandmark;
      const building = builderFn(color);
      building.position.set(pos.x, 0, pos.z);
      building.traverse(c => { c.castShadow = true; c.receiveShadow = true; });
      building.userData = { eventIndex: i, type: 'building' };
      S.scene.add(building);
      S.groups.push(building);

      // meeple
      if (ev.best_companion) {
        const meeple = createMeeple('#38bdf8');
        meeple.position.set(pos.x + 2.5, 0, pos.z + 0.5);
        meeple.userData = { eventIndex: i, type: 'meeple' };
        S.scene.add(meeple);
        S.groups.push(meeple);
      }

      // floating label (sprite)
      const canvas = document.createElement('canvas');
      canvas.width = 512; canvas.height = 128;
      const ctx = canvas.getContext('2d');
      ctx.fillStyle = 'rgba(15,23,42,0.85)';
      ctx.roundRect(0, 0, 512, 128, 20);
      ctx.fill();
      ctx.fillStyle = '#fff';
      ctx.font = 'bold 30px sans-serif';
      const label = ev.event_name.length > 28 ? ev.event_name.slice(0, 26) + '…' : ev.event_name;
      ctx.fillText(label, 20, 45);
      ctx.font = '24px sans-serif';
      ctx.fillStyle = '#94a3b8';
      ctx.fillText(`Aforo: ${ev.occupancy_pct}%`, 20, 80);
      if (ev.best_companion) {
        ctx.fillStyle = '#38bdf8';
        ctx.fillText(`♟ ${ev.best_companion.name} (${ev.best_companion.match_pct}%)`, 20, 112);
      }
      const tex = new THREE.CanvasTexture(canvas);
      const spriteMat = new THREE.SpriteMaterial({ map: tex, transparent: true });
      const sprite = new THREE.Sprite(spriteMat);
      sprite.scale.set(5, 1.25, 1);
      sprite.position.set(pos.x, 3.8, pos.z);
      sprite.userData = { eventIndex: i, type: 'label' };
      S.scene.add(sprite);
      S.groups.push(sprite);
    });
  }, [hubData]);

  /* click handler */
  const handleCanvasClick = useCallback((e) => {
    const S = stateRef.current;
    if (!S.renderer || !S.camera || !hubData?.hub_events) return;
    const rect = S.renderer.domElement.getBoundingClientRect();
    S.mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    S.mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    S.raycaster.setFromCamera(S.mouse, S.camera);

    const allMeshes = [];
    S.groups.forEach(g => g.traverse(c => { if (c.isMesh || c.isSprite) allMeshes.push(c); }));
    const hits = S.raycaster.intersectObjects(allMeshes, false);
    if (!hits.length) return;

    let idx = null;
    for (const hit of hits) {
      let obj = hit.object;
      while (obj && obj.userData.eventIndex === undefined) obj = obj.parent;
      if (obj?.userData.eventIndex !== undefined) { idx = obj.userData.eventIndex; break; }
    }
    if (idx === null) return;

    const pos = POSITIONS[idx];
    S.tweenTarget = {
      pos: new THREE.Vector3(pos.x + 4, 6, pos.z + 6),
      look: new THREE.Vector3(pos.x, 1, pos.z),
    };
    setSelected(hubData.hub_events[idx]);
  }, [hubData]);

  useEffect(() => {
    const el = mountRef.current;
    if (!el) return;
    el.addEventListener('click', handleCanvasClick);
    return () => el.removeEventListener('click', handleCanvasClick);
  }, [handleCanvasClick]);

  return (
    <div className="relative flex min-h-[calc(100vh-4rem)] flex-1 overflow-hidden bg-slate-950 text-white">
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_top,rgba(59,130,246,0.24),transparent_40%),radial-gradient(circle_at_bottom_right,rgba(16,185,129,0.16),transparent_30%)]" />

      <div className="relative z-10 flex w-full flex-col gap-4 p-4 sm:p-6 lg:p-8">
        {/* Header */}
        <div className="max-w-3xl rounded-3xl border border-white/10 bg-white/8 p-5 shadow-2xl shadow-slate-950/40 backdrop-blur-xl sm:p-6">
          <div className="flex items-center gap-3 text-sm text-sky-200">
            <span className="inline-flex items-center gap-2 rounded-full border border-sky-400/25 bg-sky-400/10 px-3 py-1 font-medium text-sky-100">
              <Sparkles className="h-4 w-4" /> Hub Social 3D
            </span>
            <span className="text-slate-300">{hubData ? `${hubData.hub_events?.length || 0} eventos top en ${hubData.hostCity}` : 'Cargando...'}</span>
          </div>
          <h1 className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">
            Tus mejores planes, en 3D inmersivo.
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-300">
            Cada edificio representa un <span className="font-semibold text-white">evento recomendado</span> para ti. El color refleja el aforo del lugar y junto a cada edificio verás a tu <span className="font-semibold text-sky-300">mejor acompañante</span> para ese plan. Haz clic para explorar.
          </p>
        </div>

        {/* 3D Canvas */}
        <div className="relative flex-1 min-h-[520px] overflow-hidden rounded-[2rem] border border-white/10 bg-slate-900/90 shadow-2xl shadow-slate-950/50">
          <div ref={mountRef} className="absolute inset-0 cursor-pointer" />

          {loading && (
            <div className="absolute inset-0 z-20 flex items-center justify-center bg-slate-950/60 backdrop-blur-sm">
              <div className="rounded-3xl border border-white/10 bg-slate-900/80 px-5 py-4 text-sm text-slate-200 shadow-xl">
                {error ? `Error: ${error}` : 'Cargando Hub Social 3D...'}
              </div>
            </div>
          )}

          {/* Legend */}
          <div className="absolute bottom-4 left-4 z-20 rounded-2xl border border-white/10 bg-slate-950/70 px-4 py-3 text-xs text-slate-200 backdrop-blur-md">
            <p className="font-medium text-white flex items-center gap-2"><Building2 className="h-4 w-4 text-sky-400" /> Leyenda de edificios</p>
            <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-slate-400">
              <span>🏛 Museo</span><span>🏟 Estadio</span>
              <span>🍸 Bar / Ocio</span><span>⛲ Plaza</span>
              <span>🏖 Playa</span><span>🗼 Monumento</span>
            </div>
            <div className="mt-2 flex items-center gap-2">
              <span className="h-3 w-3 rounded bg-emerald-500" /> <span>0%</span>
              <span className="h-3 w-3 rounded bg-amber-400" />
              <span className="h-3 w-3 rounded bg-red-500" /> <span>100%</span>
              <span className="text-slate-500 ml-1">Aforo</span>
            </div>
          </div>

          {/* Detail Panel */}
          {selected && (
            <div className="absolute top-4 right-4 z-30 w-80 rounded-3xl border border-white/15 bg-slate-900/95 p-5 shadow-2xl backdrop-blur-xl animate-in fade-in slide-in-from-right-4">
              <div className="flex items-start justify-between">
                <h3 className="text-lg font-bold text-white leading-tight pr-6">{selected.event_name}</h3>
                <button type="button" onClick={() => { setSelected(null); stateRef.current.tweenTarget = null; }} className="rounded-full p-1 text-slate-400 hover:bg-white/10 hover:text-white">
                  <X className="h-5 w-5" />
                </button>
              </div>
              <p className="mt-2 text-sm text-slate-400">{selected.event_description || 'Evento recomendado según tus intereses.'}</p>

              <div className="mt-4 space-y-3">
                <div className="rounded-2xl bg-white/5 p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-widest text-slate-500">Ubicación</p>
                  <p className="mt-1 text-sm font-medium text-white">{selected.poi_name}</p>
                </div>
                <div className="rounded-2xl bg-white/5 p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-widest text-slate-500">Aforo actual</p>
                  <div className="mt-1 flex items-center gap-3">
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-700">
                      <div className="h-full rounded-full transition-all" style={{ width: `${selected.occupancy_pct}%`, background: `linear-gradient(90deg, #22c55e, #ef4444)` }} />
                    </div>
                    <span className="text-sm font-semibold text-white">{selected.occupancy_pct}%</span>
                  </div>
                </div>

                {selected.best_companion && (
                  <div className="rounded-2xl border border-sky-400/20 bg-sky-400/5 p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-widest text-sky-300 flex items-center gap-1.5"><Users className="h-3.5 w-3.5" /> Mejor acompañante</p>
                    <p className="mt-2 text-sm text-white">
                      Ideal para ir con <span className="font-bold text-sky-300">{selected.best_companion.name}</span>.
                    </p>
                    <p className="mt-1 text-sm text-emerald-300 font-semibold">¡{selected.best_companion.match_pct}% de compatibilidad para este plan!</p>
                    {selected.best_companion.shared_interests?.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {selected.best_companion.shared_interests.slice(0, 4).map(i => (
                          <span key={i} className="rounded-full bg-sky-400/10 px-2 py-0.5 text-xs text-sky-200">{i}</span>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
