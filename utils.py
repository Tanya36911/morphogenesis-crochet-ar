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

def export_color_csv(grid_img, save_path):
    # grid_img is now 420x420 → downscale to 60x60 first
    small = grid_img.resize((60, 60), Image.NEAREST)
    arr = np.array(small)
    h, w, _ = arr.shape
    with open(save_path, 'w', newline='') as f:
        writer = csv.writer(f)
        for y in range(h):
            row = [f"#{arr[y,x,0]:02x}{arr[y,x,1]:02x}{arr[y,x,2]:02x}" for x in range(w)]
            writer.writerow(row)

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