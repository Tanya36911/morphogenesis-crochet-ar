# app.py
import streamlit as st
import os, time, random
import numpy as np
from PIL import Image
from generate_pattern import simulate_pattern_live, finalize_pattern
from utils import compute_entropy, export_color_csv
import json
import matplotlib.pyplot as plt
import base64
from io import BytesIO
import streamlit.components.v1 as components

BASE_DIR = os.path.dirname(__file__)
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Load palettes
with open(os.path.join(BASE_DIR, "palettes.json"), "r") as f:
    PALETTES = json.load(f)

st.set_page_config(page_title="Morphogenesis Crochet Pattern Generator", layout="wide")
with open(os.path.join(BASE_DIR, "style.css")) as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

st.title("Morphogenesis Crochet Pattern Generator")
st.markdown("Generate your **personalized Turing patterns** based on your personality traits.")

def img_to_base64(img):
    """Convert PIL Image to base64 string"""
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode()

def create_ar_viewer(pattern_base64):
    """Create interactive AR viewer component with camera support"""
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            body {{
                margin: 0;
                overflow: hidden;
                background: #000;
                font-family: 'Inter', -apple-system, sans-serif;
            }}
            #canvas-container {{
                width: 100%;
                height: 100%;
                position: relative;
            }}
            #video-background {{
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                object-fit: cover;
                z-index: 0;
                transform: scaleX(-1);
            }}
            canvas {{
                position: fixed !important;
                top: 0 !important;
                left: 0 !important;
                z-index: 1 !important;
            }}
            #overlay {{
                position: absolute;
                top: 15px;
                left: 15px;
                right: 15px;
                color: #fff;
                z-index: 10;
                background: rgba(0, 0, 0, 0.7);
                backdrop-filter: blur(10px);
                padding: 15px 20px;
                border-radius: 12px;
                border: 1px solid rgba(255, 255, 255, 0.2);
                pointer-events: none;
            }}
            #camera-status {{
                position: absolute;
                top: 15px;
                right: 15px;
                z-index: 10;
                background: rgba(0, 255, 0, 0.2);
                border: 2px solid #00ff00;
                color: #00ff00;
                padding: 8px 15px;
                border-radius: 20px;
                font-size: 0.85rem;
                font-weight: 600;
                display: none;
                pointer-events: none;
            }}
            #title {{
                font-size: 1.1rem;
                font-weight: 700;
                margin-bottom: 5px;
                background: linear-gradient(90deg, #ff6b6b, #f9c74f);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                background-clip: text;
            }}
            #instructions {{
                font-size: 0.85rem;
                color: #a5b4fc;
                line-height: 1.4;
            }}
            .mode-toggle {{
                position: absolute;
                bottom: 20px;
                left: 50%;
                transform: translateX(-50%);
                z-index: 10;
                background: linear-gradient(135deg, #667eea, #764ba2);
                border: none;
                padding: 14px 24px;
                border-radius: 25px;
                color: white;
                font-weight: 600;
                cursor: pointer;
                pointer-events: auto;
                box-shadow: 0 4px 15px rgba(0,0,0,0.3);
                transition: transform 0.2s;
                font-size: 1rem;
            }}
            .mode-toggle:hover {{
                transform: scale(1.05);
            }}
            .mode-toggle:active {{
                transform: scale(0.95);
            }}
            .loading {{
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                text-align: center;
                color: #fff;
                z-index: 15;
                background: rgba(0, 0, 0, 0.8);
                padding: 30px;
                border-radius: 15px;
            }}
            .spinner {{
                border: 3px solid rgba(255, 255, 255, 0.1);
                border-top: 3px solid #ff6b6b;
                border-radius: 50%;
                width: 40px;
                height: 40px;
                animation: spin 1s linear infinite;
                margin: 0 auto 15px;
            }}
            @keyframes spin {{
                0% {{ transform: rotate(0deg); }}
                100% {{ transform: rotate(360deg); }}
            }}
        </style>
    </head>
    <body>
        <div id="canvas-container">
            <video id="video-background" autoplay playsinline style="display: none;"></video>
            
            <div id="camera-status">📹 Camera Active</div>
            
            <div class="loading" id="loading">
                <div class="spinner"></div>
                <div id="loading-text">Initializing AR...</div>
            </div>
            
            <div id="overlay" style="display: none;">
                <div id="title">✨ Your Crochet Pattern in AR</div>
                <div id="instructions">
                    📱 Move device to explore • 🖐️ Tap/click to ripple
                </div>
            </div>
            
            <button class="mode-toggle" id="mode-toggle" style="display: none;">
                📷 Enable Camera
            </button>
        </div>

        <script src="https://cdn.jsdelivr.net/npm/three@0.155.0/build/three.min.js"></script>
        <script>
            let scene, camera, renderer, plane, clock, mouse = {{x: 0, y: 0}};
            let raycaster, isDragging = false, previousMousePosition = {{x: 0, y: 0}};
            let video, arMode = false, deviceOrientation = null;
            
            async function enableCamera() {{
                try {{
                    document.getElementById('loading-text').textContent = 'Requesting camera access...';
                    document.getElementById('loading').style.display = 'block';
                    
                    video = document.getElementById('video-background');
                    
                    // Request camera with specific constraints
                    const stream = await navigator.mediaDevices.getUserMedia({{
                        video: {{
                            facingMode: {{ exact: 'environment' }},
                            width: {{ ideal: 1920 }},
                            height: {{ ideal: 1080 }}
                        }},
                        audio: false
                    }}).catch(async (err) => {{
                        // Fallback: try without 'exact' if rear camera not available
                        console.log('Trying fallback camera mode');
                        return await navigator.mediaDevices.getUserMedia({{
                            video: {{
                                width: {{ ideal: 1920 }},
                                height: {{ ideal: 1080 }}
                            }},
                            audio: false
                        }});
                    }});
                    
                    video.srcObject = stream;
                    
                    // Wait for video to be ready
                    await new Promise((resolve) => {{
                        video.onloadedmetadata = () => {{
                            video.play();
                            resolve();
                        }};
                    }});
                    
                    video.style.display = 'block';
                    arMode = true;
                    
                    console.log('Camera started:', stream.getVideoTracks()[0].label);
                    
                    // Show camera status indicator
                    document.getElementById('camera-status').style.display = 'block';
                    document.getElementById('loading').style.display = 'none';
                    
                    // Update button
                    document.getElementById('mode-toggle').textContent = '📷 Disable Camera';
                    document.getElementById('instructions').innerHTML = 
                        '📱 Move device to explore • 🖐️ Tap to ripple';
                    
                    // CRITICAL: Make renderer background transparent
                    renderer.setClearColor(0x000000, 0);
                    renderer.domElement.style.background = 'transparent';
                    
                    // Enable device orientation
                    if(typeof DeviceOrientationEvent !== 'undefined' && 
                       typeof DeviceOrientationEvent.requestPermission === 'function') {{
                        try {{
                            const permission = await DeviceOrientationEvent.requestPermission();
                            if(permission === 'granted') {{
                                window.addEventListener('deviceorientation', handleOrientation);
                            }}
                        }} catch(e) {{
                            console.log('Device orientation not available:', e);
                        }}
                    }} else if(window.DeviceOrientationEvent) {{
                        window.addEventListener('deviceorientation', handleOrientation);
                    }}
                    
                }} catch(err) {{
                    console.error('Camera error:', err);
                    document.getElementById('loading-text').textContent = 
                        'Camera error: ' + err.message + ' - Using 3D mode instead';
                    document.getElementById('loading').style.display = 'none';
                    arMode = false;
                }}
            }}
            
            function disableCamera() {{
                if(video && video.srcObject) {{
                    video.srcObject.getTracks().forEach(track => track.stop());
                    video.style.display = 'none';
                    arMode = false;
                    
                    // Hide camera status
                    document.getElementById('camera-status').style.display = 'none';
                    
                    document.getElementById('mode-toggle').textContent = '📷 Enable Camera';
                    document.getElementById('instructions').innerHTML = 
                        '🖱️ Drag to rotate • 🖐️ Tap/click to ripple';
                    
                    renderer.setClearColor(0x0a0e27, 1);
                    window.removeEventListener('deviceorientation', handleOrientation);
                }}
            }}
            
            function handleOrientation(event) {{
                if(!arMode) return;
                
                const alpha = event.alpha || 0;
                const beta = event.beta || 0;
                const gamma = event.gamma || 0;
                
                // Apply orientation to camera
                camera.rotation.x = (beta - 90) * (Math.PI / 180) * 0.3;
                camera.rotation.y = gamma * (Math.PI / 180) * 0.3;
                camera.rotation.z = alpha * (Math.PI / 180) * 0.1;
            }}
            
            function init() {{
                scene = new THREE.Scene();
                camera = new THREE.PerspectiveCamera(60, window.innerWidth / window.innerHeight, 0.1, 1000);
                
                renderer = new THREE.WebGLRenderer({{
                    antialias: true,
                    alpha: true
                }});
                renderer.setSize(window.innerWidth, window.innerHeight);
                renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
                renderer.setClearColor(0x0a0e27, 1);
                renderer.domElement.style.position = 'fixed';
                renderer.domElement.style.top = '0';
                renderer.domElement.style.left = '0';
                renderer.domElement.style.zIndex = '1';
                document.getElementById('canvas-container').appendChild(renderer.domElement);
                
                // Lighting setup - brighter for AR visibility
                const ambientLight = new THREE.AmbientLight(0xffffff, 0.9);
                scene.add(ambientLight);
                
                const directionalLight = new THREE.DirectionalLight(0xffffff, 1.0);
                directionalLight.position.set(3, 5, 4);
                scene.add(directionalLight);
                
                const pointLight = new THREE.PointLight(0xffffff, 0.7, 10);
                pointLight.position.set(0, 0, 5);
                scene.add(pointLight);
                
                // Camera position - closer for AR visibility
                camera.position.set(0, 0, 2.5);
                camera.lookAt(0, 0, 0);
                
                // Load texture from base64
                const loader = new THREE.TextureLoader();
                const texture = loader.load(
                    'data:image/png;base64,{pattern_base64}',
                    function() {{
                        document.getElementById('loading').style.display = 'none';
                        document.getElementById('overlay').style.display = 'block';
                        document.getElementById('mode-toggle').style.display = 'block';
                    }}
                );
                texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
                
                // Create main plane - larger and more visible
                const geometry = new THREE.PlaneGeometry(2, 2, 80, 80);
                const material = new THREE.MeshStandardMaterial({{
                    map: texture,
                    metalness: 0.15,
                    roughness: 0.65,
                    side: THREE.DoubleSide,
                    emissive: 0xffffff,
                    emissiveIntensity: 0.3,
                    transparent: false,
                    opacity: 1.0
                }});
                
                plane = new THREE.Mesh(geometry, material);
                scene.add(plane);
                
                // Add glow background
                const glowGeometry = new THREE.PlaneGeometry(2.2, 2.2);
                const glowMaterial = new THREE.MeshBasicMaterial({{
                    color: 0xff6b6b,
                    transparent: true,
                    opacity: 0.15,
                    side: THREE.DoubleSide
                }});
                const glow = new THREE.Mesh(glowGeometry, glowMaterial);
                glow.position.z = -0.05;
                scene.add(glow);
                
                // Particle system for extra flair
                const particleGeometry = new THREE.BufferGeometry();
                const particleCount = 100;
                const positions = new Float32Array(particleCount * 3);
                
                for(let i = 0; i < particleCount * 3; i++) {{
                    positions[i] = (Math.random() - 0.5) * 10;
                }}
                
                particleGeometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
                const particleMaterial = new THREE.PointsMaterial({{
                    color: 0xffffff,
                    size: 0.05,
                    transparent: true,
                    opacity: 0.6
                }});
                
                const particles = new THREE.Points(particleGeometry, particleMaterial);
                scene.add(particles);
                
                // Interaction setup
                raycaster = new THREE.Raycaster();
                
                // Mouse/touch events
                renderer.domElement.addEventListener('mousedown', onPointerDown);
                renderer.domElement.addEventListener('mousemove', onPointerMove);
                renderer.domElement.addEventListener('mouseup', onPointerUp);
                renderer.domElement.addEventListener('touchstart', onPointerDown);
                renderer.domElement.addEventListener('touchmove', onPointerMove);
                renderer.domElement.addEventListener('touchend', onPointerUp);
                
                // Mode toggle button
                document.getElementById('mode-toggle').addEventListener('click', function() {{
                    if(arMode) {{
                        disableCamera();
                    }} else {{
                        enableCamera();
                    }}
                }});
                
                window.addEventListener('resize', onResize);
                
                clock = new THREE.Clock();
                animate();
            }}
            
            function getPointerPosition(e) {{
                const rect = renderer.domElement.getBoundingClientRect();
                let clientX, clientY;
                
                if(e.touches) {{
                    clientX = e.touches[0].clientX;
                    clientY = e.touches[0].clientY;
                }} else {{
                    clientX = e.clientX;
                    clientY = e.clientY;
                }}
                
                return {{
                    x: ((clientX - rect.left) / rect.width) * 2 - 1,
                    y: -((clientY - rect.top) / rect.height) * 2 + 1,
                    clientX: clientX,
                    clientY: clientY
                }};
            }}
            
            function onPointerDown(e) {{
                isDragging = true;
                const pos = getPointerPosition(e);
                previousMousePosition = {{x: pos.clientX, y: pos.clientY}};
                
                // Create ripple effect
                mouse.x = pos.x;
                mouse.y = pos.y;
                raycaster.setFromCamera(mouse, camera);
                const intersects = raycaster.intersectObject(plane);
                
                if(intersects.length > 0) {{
                    ripple(intersects[0].point);
                }}
            }}
            
            function onPointerMove(e) {{
                const pos = getPointerPosition(e);
                
                if(isDragging) {{
                    const deltaX = pos.clientX - previousMousePosition.x;
                    const deltaY = pos.clientY - previousMousePosition.y;
                    
                    plane.rotation.y += deltaX * 0.005;
                    plane.rotation.x += deltaY * 0.005;
                    
                    previousMousePosition = {{x: pos.clientX, y: pos.clientY}};
                }}
                
                mouse.x = pos.x;
                mouse.y = pos.y;
            }}
            
            function onPointerUp(e) {{
                isDragging = false;
            }}
            
            function ripple(point) {{
                const pos = plane.geometry.attributes.position;
                const originalPositions = pos.array.slice();
                
                for(let i = 0; i < pos.count; i++) {{
                    const x = pos.getX(i);
                    const y = pos.getY(i);
                    const z = pos.getZ(i);
                    const dist = Math.hypot(x - point.x, y - point.y);
                    
                    if(dist < 0.6) {{
                        const rippleStrength = Math.cos(dist * 15.0) * 0.2 * (1 - dist / 0.6);
                        pos.setZ(i, z + rippleStrength);
                    }}
                }}
                pos.needsUpdate = true;
            }}
            
            function animate() {{
                requestAnimationFrame(animate);
                
                const t = clock.getElapsedTime();
                const pos = plane.geometry.attributes.position;
                
                // Gentle wave animation
                for(let i = 0; i < pos.count; i++) {{
                    const x = pos.getX(i);
                    const y = pos.getY(i);
                    const z = pos.getZ(i);
                    
                    const wave1 = Math.sin(t * 1.2 + x * 3.5 + y * 2.5) * 0.03;
                    const wave2 = Math.sin(t * 0.7 + x * 2.0 + y * 1.5) * 0.02;
                    const targetZ = wave1 + wave2;
                    
                    // Smooth interpolation back to wave
                    pos.setZ(i, z * 0.88 + targetZ * 0.12);
                }}
                pos.needsUpdate = true;
                
                // Gentle idle rotation (disabled in AR mode)
                if(!isDragging && !arMode) {{
                    plane.rotation.y += 0.001;
                }}
                
                renderer.render(scene, camera);
            }}
            
            function onResize() {{
                camera.aspect = window.innerWidth / window.innerHeight;
                camera.updateProjectionMatrix();
                renderer.setSize(window.innerWidth, window.innerHeight);
            }}
            
            init();
        </script>
    </body>
    </html>
    """
    return html

# Initialize session state
if 'show_ar' not in st.session_state:
    st.session_state.show_ar = False
if 'pattern_generated' not in st.session_state:
    st.session_state.pattern_generated = False

# Sidebar
with st.sidebar:
    st.header("Personality Traits")
    openness = st.slider("Openness", 0.0, 1.0, 0.5, help="Creativity and novelty-seeking")
    stability = st.slider("Stability", 0.0, 1.0, 0.5, help="Emotional regulation")
    empathy = st.slider("Empathy", 0.0, 1.0, 0.5, help="Connection and compassion")
    conscientiousness = st.slider("Conscientiousness", 0.0, 1.0, 0.5, help="Organization and discipline")
    spontaneity = st.slider("Spontaneity", 0.0, 1.0, 0.5, help="Impulsiveness and chaos")

    st.markdown("---")
    palette_choice = st.selectbox("Palette", list(PALETTES.keys()))
    num_colors = st.slider("Yarn Colors", 3, 12, 6)
    seed = st.number_input("Seed", 1, 999999, random.randint(1,99999))
    generate = st.button("🎨 Generate Pattern", type="primary", width="stretch")

# Main layout
if not st.session_state.pattern_generated:
    col1, col2 = st.columns([2.3, 1.2])
    
    with col1:
        st.subheader("Live Pattern Evolution")
        live = st.empty()
    
    with col2:
        st.subheader("Crochet Grid")
        crochet = st.empty()
        st.subheader("Yarn Palette")
        pal = st.empty()
        st.subheader("Reflection")
        reflect = st.empty()
else:
    # After generation, show AR toggle
    col1, col2 = st.columns([2.3, 1.2])
    
    with col1:
        if not st.session_state.show_ar:
            st.subheader("Your Generated Pattern")
            st.image(st.session_state.smooth_img, width="stretch")
        else:
            st.subheader("AR View")
    
    with col2:
        st.subheader("Crochet Grid")
        st.image(st.session_state.crochet_img, caption="60×60 Crochet Grid", width=420)
        st.subheader("Yarn Palette")
        st.markdown(st.session_state.palette_html, unsafe_allow_html=True)
        st.subheader("Reflection")
        st.markdown(st.session_state.reflection, unsafe_allow_html=True)

if generate:
    chosen = PALETTES[palette_choice]
    palette = (chosen * (num_colors // len(chosen) + 1))[:num_colors]

    final_field = None
    
    # Create fresh placeholders for generation
    gen_col1, gen_col2 = st.columns([2.3, 1.2])
    
    with gen_col1:
        st.subheader("Live Pattern Evolution")
        live_placeholder = st.empty()
    
    with gen_col2:
        st.subheader("Crochet Grid")
        crochet_placeholder = st.empty()
        st.subheader("Yarn Palette")
        pal_placeholder = st.empty()
        st.subheader("Reflection")
        reflect_placeholder = st.empty()
    
    for field in simulate_pattern_live(openness, stability, empathy, conscientiousness, spontaneity,
                                       grid_size=256, steps=4000, seed=seed):
        arr = (plt.cm.turbo(field)[:, :, :3] * 255).astype(np.uint8)
        live_placeholder.image(Image.fromarray(arr), width=720)
        final_field = field
        time.sleep(0.01)

    smooth, crochet_img = finalize_pattern(
        final_field,
        num_colors=num_colors,
        contrast=1.2,
        brightness=1.0,
        palette=palette,
        output_dir=OUTPUT_DIR
    )
    
    # Save files
    pattern_path = os.path.join(OUTPUT_DIR, "pattern.png")
    crochet_path = os.path.join(OUTPUT_DIR, "crochet_grid.png")
    csv_path = os.path.join(OUTPUT_DIR, "stitches.csv")
    smooth.save(pattern_path)
    crochet_img.save(crochet_path)
    export_color_csv(crochet_img, csv_path)

    # Show results
    crochet_placeholder.image(crochet_img, caption="60×60 Crochet Grid", width=420)
    
    # Palette display
    html = "<div class='color-palette'>"
    for i, c in enumerate(palette):
        html += f"<div class='color-item'><div class='color-swatch' style='background:{c};'></div><div class='color-label'>Color {i+1}</div><div class='color-hex'>{c.upper()}</div></div>"
    html += "</div>"
    pal_placeholder.markdown(html, unsafe_allow_html=True)

    # Reflection
    entropy = compute_entropy(final_field)
    reflection_text = f"""
    ### Your Pattern DNA
    - **Complexity:** {int((openness + spontaneity)*50)}%
    - **Entropy:** {entropy:.3f} (visual richness)
    - **Openness** shaped branching
    - **Spontaneity** added chaos
    - **Stability** held structure
    """
    reflect_placeholder.markdown(reflection_text, unsafe_allow_html=True)

    # Store in session state
    st.session_state.smooth_img = smooth
    st.session_state.crochet_img = crochet_img
    st.session_state.palette_html = html
    st.session_state.reflection = reflection_text
    st.session_state.pattern_generated = True
    st.session_state.csv_path = csv_path

    st.success("✅ Pattern generated! Download the AR viewer below to use camera.")
    st.rerun()

    # AR and download section (only show after generation)
if st.session_state.pattern_generated:
    st.markdown("---")
    
    # Create AR HTML for download
    pattern_b64 = img_to_base64(st.session_state.crochet_img)
    ar_html = create_ar_viewer(pattern_b64)
    
    col_ar1, col_ar2 = st.columns([1, 1])
    
    with col_ar1:
        st.download_button(
            "📱 Download AR Viewer (Open in New Tab)",
            ar_html.encode('utf-8'),
            "my_crochet_ar.html",
            "text/html",
            width="stretch",
            type="primary"
        )
        st.caption("⬆️ **For camera AR:** Download and open in Safari")
    
    with col_ar2:
        if st.button("🔄 Generate New Pattern", width="stretch"):
            st.session_state.pattern_generated = False
            st.session_state.show_ar = False
            st.rerun()
    
    # Toggle for embedded preview (no camera)
    col_preview1, col_preview2 = st.columns([1, 1])
    with col_preview1:
        if st.button("👁️ Preview 3D (No Camera)", width="stretch"):
            st.session_state.show_ar = not st.session_state.show_ar
            st.rerun()
    
    # Show AR viewer if toggled (3D preview only)
    if st.session_state.show_ar:
        st.info("📷 **Note:** Camera doesn't work in embedded view. Download the AR HTML above and open in Safari for full camera AR!")
        components.html(ar_html, height=600, scrolling=False)
    
    # Downloads
    st.markdown("---")
    st.subheader("📥 Download Your Pattern")
    
    col_d1, col_d2, col_d3 = st.columns(3)
    with col_d1:
        with open(os.path.join(OUTPUT_DIR, "pattern.png"), "rb") as f:
            st.download_button("🎨 Pattern PNG", f, "pattern.png", width="stretch")
    with col_d2:
        with open(os.path.join(OUTPUT_DIR, "crochet_grid.png"), "rb") as f:
            st.download_button("🧶 Crochet Grid", f, "crochet.png", width="stretch")
    with col_d3:
        with open(st.session_state.csv_path, "rb") as f:
            st.download_button("📊 Stitch CSV", f, "stitches.csv", width="stretch")

# Info section
st.sidebar.markdown("---")
st.sidebar.header("About")
st.sidebar.markdown("""
Generate unique crochet patterns using reaction-diffusion equations. 
Your personality traits control the mathematical parameters.

**Made with:** Python, Streamlit, Three.js
""")