# utils.py
import numpy as np
import csv
from PIL import Image
import os

def compute_entropy(field):
    flat = (field * 255).astype(int).ravel()
    hist, _ = np.histogram(flat, bins=256, range=(0,255))
    probs = hist / (hist.sum() + 1e-9)
    probs = probs[probs > 0]
    H = -np.sum(probs * np.log2(probs))
    return H / 8.0

def downscale_to_grid(img_path, grid_size=50, save_path=None):
    img = Image.open(img_path)
    img = img.resize((grid_size, grid_size), Image.NEAREST)
    if save_path:
        img.save(save_path)
    return img

def _nearest_colour_name(r, g, b):
    NAMES = [
        ("black",    (0,   0,   0)),
        ("charcoal", (55,  55,  65)),
        ("grey",     (128, 128, 128)),
        ("white",    (255, 255, 255)),
        ("cream",    (240, 225, 190)),
        ("brown",    (120, 70,  40)),
        ("tan",      (180, 140, 100)),
        ("crimson",  (160, 20,  50)),
        ("red",      (200, 30,  30)),
        ("scarlet",  (220, 50,  50)),
        ("orange",   (230, 120, 20)),
        ("amber",    (210, 160, 30)),
        ("gold",     (200, 180, 40)),
        ("yellow",   (240, 220, 30)),
        ("lime",     (120, 200, 50)),
        ("green",    (40,  160, 60)),
        ("teal",     (30,  150, 140)),
        ("cyan",     (30,  200, 220)),
        ("sky",      (80,  160, 220)),
        ("blue",     (40,  80,  200)),
        ("navy",     (20,  30,  120)),
        ("indigo",   (80,  50,  180)),
        ("violet",   (150, 50,  200)),
        ("purple",   (100, 30,  130)),
        ("magenta",  (200, 40,  160)),
        ("rose",     (220, 100, 140)),
        ("pink",     (230, 160, 180)),
    ]
    best, best_d = NAMES[0][0], float('inf')
    for name, (nr, ng, nb) in NAMES:
        d = (r - nr) ** 2 + (g - ng) ** 2 + (b - nb) ** 2
        if d < best_d:
            best_d = d
            best = name
    return best


def export_color_csv(grid_img, save_path):
    small = grid_img.resize((60, 60), Image.NEAREST)
    arr = np.array(small)
    h, w, _ = arr.shape

    # Find unique colours and map each to a nearest human name
    unique_colours = {}
    for y in range(h):
        for x in range(w):
            r, g, b = int(arr[y, x, 0]), int(arr[y, x, 1]), int(arr[y, x, 2])
            hex_val = f"#{r:02x}{g:02x}{b:02x}"
            unique_colours[hex_val] = (r, g, b)

    # Count how many palette entries share the same base name
    base_name_counts = {}
    for hex_val, (r, g, b) in unique_colours.items():
        base = _nearest_colour_name(r, g, b)
        base_name_counts[base] = base_name_counts.get(base, 0) + 1

    # Assign names, adding "-2", "-3" suffix when two colours share a base
    hex_to_name = {}
    seen_bases = {}
    for hex_val, (r, g, b) in unique_colours.items():
        base = _nearest_colour_name(r, g, b)
        if base_name_counts[base] > 1:
            seen_bases[base] = seen_bases.get(base, 0) + 1
            hex_to_name[hex_val] = f"{base}-{seen_bases[base]}"
        else:
            hex_to_name[hex_val] = base

    # Write CSV: header row then one row per crochet row, run-length encoded
    with open(save_path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["Row", "Stitch sequence"])
        for y in range(h):
            runs = []
            current_hex = None
            count = 0
            for x in range(w):
                r, g, b = int(arr[y, x, 0]), int(arr[y, x, 1]), int(arr[y, x, 2])
                hex_val = f"#{r:02x}{g:02x}{b:02x}"
                if hex_val == current_hex:
                    count += 1
                else:
                    if current_hex is not None:
                        runs.append(f"{count} {hex_to_name[current_hex]}")
                    current_hex = hex_val
                    count = 1
            if current_hex is not None:
                runs.append(f"{count} {hex_to_name[current_hex]}")
            writer.writerow([f"Row {y + 1}", ", ".join(runs)])

def write_ar_viewer_html(output_dir, texture_filename="pattern.png", title="Morpho AR Viewer"):
    """
    Writes an ar_viewer.html into output_dir. This viewer:
      - uses three.js + WebXR to create a floating plane with reactive cloth-like shader
      - maps texture_filename as the surface texture
      - pointer movement applied to vertex displacement for reactive motion
    """
    ar_path = os.path.join(output_dir, "ar_viewer.html")
    tex_url = texture_filename  # when opened, browser will resolve relative path
    html = f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>{title}</title>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <style>body{{margin:0;overflow:hidden;background:#000}}#overlay{{position:absolute;top:10px;left:10px;color:#fff;z-index:2;font-family:Inter,Arial}}</style>
</head>
<body>
<div id="overlay">Tap/Drag to ripple the fabric. Use browser UI to enable camera/AR mode.</div>
<script src="https://cdn.jsdelivr.net/npm/three@0.155.0/build/three.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/three@0.155.0/examples/js/controls/OrbitControls.js"></script>
<script>
let scene, camera, renderer, plane, clock, mouse = {{x:0,y:0}}, raycaster;
init();
function init(){{
  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(50, window.innerWidth/window.innerHeight, 0.1, 1000);
  renderer = new THREE.WebGLRenderer({{antialias:true}});
  renderer.xr.enabled = true;
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.setPixelRatio(window.devicePixelRatio);
  document.body.appendChild(renderer.domElement);

  // Light
  const hem = new THREE.HemisphereLight(0xffffff, 0x444444, 1.0);
  scene.add(hem);
  const dir = new THREE.DirectionalLight(0xffffff, 0.6);
  dir.position.set(0, 5, 5);
  scene.add(dir);

  // Camera
  camera.position.set(0, 0, 3);

  // Lighting
  const light = new THREE.HemisphereLight(0xffffff, 0x444444, 1.0);
  scene.add(light);

  // Plane with texture
  const geometry = new THREE.PlaneGeometry(2, 2, 64, 64);
  const texture = new THREE.TextureLoader().load('{tex_url}');
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  const material = new THREE.MeshStandardMaterial({{
    map: texture,
    metalness: 0.05,
    roughness: 0.8,
    side: THREE.DoubleSide
  }});

  plane = new THREE.Mesh(geometry, material);
  plane.rotation.x = -0.3;
  scene.add(plane);

  // pointer interaction
  raycaster = new THREE.Raycaster();
  window.addEventListener('pointermove', e => {{
    mouse.x = (e.clientX / window.innerWidth) * 2 - 1;
    mouse.y = -(e.clientY / window.innerHeight) * 2 + 1;
  }}, false);
  window.addEventListener('pointerdown', e => ripple(e.clientX, e.clientY));

  // simple animate displacement on vertices
  clock = new THREE.Clock();
  animate();
}}

function ripple(cx, cy) {{
  const rect = renderer.domElement.getBoundingClientRect();
  mouse.x = (cx / rect.width) * 2 - 1;
  mouse.y = -(cy / rect.height) * 2 + 1;
  raycaster.setFromCamera(mouse, camera);
  const intersects = raycaster.intersectObject(plane);
  if(intersects.length>0){{
    const p = intersects[0].point;
    const pos = plane.geometry.attributes.position;
    for(let i=0;i<pos.count;i++){{
      const vx = pos.getX(i), vy = pos.getY(i), vz = pos.getZ(i);
      const d = Math.hypot(vx - p.x, vy - p.y);
      if(d<0.3){{
        pos.setZ(i, vz + Math.cos(d*10.0)*0.12);
      }}
    }}
    pos.needsUpdate = true;
  }}
}}

function animate(){{
  requestAnimationFrame(animate);
  const t = clock.getElapsedTime();
  const pos = plane.geometry.attributes.position;
  for(let i=0;i<pos.count;i++){{
    const ix = pos.getX(i), iy = pos.getY(i);
    const z = Math.sin(t*1.2 + ix*4.0 + iy*2.0)*0.02 + Math.sin(t*0.5 + ix*2.0)*0.01;
    const curz = pos.getZ(i);
    pos.setZ(i, curz*0.92 + z*0.08);
  }}
  pos.needsUpdate = true;
  renderer.render(scene, camera);
}}
</script>
</body>
</html>
"""
    with open(ar_path, "w", encoding="utf-8") as f:
        f.write(html)
    return ar_path