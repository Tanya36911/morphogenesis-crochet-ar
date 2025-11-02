# generate_pattern.py
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image, ImageEnhance
import os

# Built-in Perlin-like noise to reflect personality fluctuations (stochastic rules from notes)
def generate_perlin_noise(size, scale=15, seed=0):
    np.random.seed(seed)
    h, w = size
    # Create integer grid points
    num_y = int(h / scale) + 2
    num_x = int(w / scale) + 2
    angles = 2 * np.pi * np.random.rand(num_y, num_x)
    gradients = np.dstack((np.cos(angles), np.sin(angles)))

    def fade(t):
        return t**3 * (t * (t * 6 - 15) + 10)

    def lerp(a, b, x):
        return a + x * (b - a)

    # Fractional coordinates
    y = np.linspace(0, h / scale, h)[:, np.newaxis]
    x = np.linspace(0, w / scale, w)[np.newaxis, :]

    y0 = np.floor(y).astype(int)
    x0 = np.floor(x).astype(int)
    y1 = y0 + 1
    x1 = x0 + 1

    dy0 = y - y0
    dx0 = x - x0
    dy1 = dy0 - 1
    dx1 = dx0 - 1

    # Gradients at corners
    g00 = gradients[y0 % num_y, x0 % num_x]
    g10 = gradients[y0 % num_y, x1 % num_x]
    g01 = gradients[y1 % num_y, x0 % num_x]
    g11 = gradients[y1 % num_y, x1 % num_x]

    # Dot products
    n00 = g00[..., 0] * dx0 + g00[..., 1] * dy0
    n10 = g10[..., 0] * dx1 + g10[..., 1] * dy0
    n01 = g01[..., 0] * dx0 + g01[..., 1] * dy1
    n11 = g11[..., 0] * dx1 + g11[..., 1] * dy1

    # Interpolate
    ix0 = lerp(n00, n10, fade(dx0))
    ix1 = lerp(n01, n11, fade(dx0))
    noise = lerp(ix0, ix1, fade(dy0))

    # Normalize
    noise = (noise - noise.min()) / (noise.max() - noise.min() + 1e-9)
    return noise

# Simulate pattern with personality mapping, stochastic noise, and context-sensitive rules (from notes)
def simulate_pattern_live(openness, stability, empathy, conscientiousness, spontaneity,
                          grid_size=256, steps=4000, seed=42):
    np.random.seed(seed)
    
    # Parameter mapping aligned with old code for distinct spotty patterns
    F = 0.01 + openness * 0.03  # Feed rate -> openness/creativity, around 0.035
    k = 0.045 + stability * 0.02  # Kill rate -> emotional stability, around 0.065
    Du = 0.16 + empathy * 0.05  # Diffusion activator -> empathy
    Dv = 0.08 + conscientiousness * 0.04  # Diffusion inhibitor -> conscientiousness
    noise_amp = spontaneity * 0.1  # Noise intensity -> spontaneity, controlled

    U = np.ones((grid_size, grid_size))
    V = np.zeros((grid_size, grid_size))

    # Central seeding like old code for symmetric spotty patterns
    r = 20 + int(spontaneity * 10)  # Modulated by spontaneity
    center_x, center_y = grid_size // 2, grid_size // 2
    U[center_x - r:center_x + r, center_y - r:center_y + r] = 0.50
    V[center_x - r:center_x + r, center_y - r:center_y + r] = 0.25

    perlin = generate_perlin_noise((grid_size, grid_size), scale=15, seed=seed)

    for t in range(steps):
        lapU = (np.roll(U,1,0) + np.roll(U,-1,0) + np.roll(U,1,1) + np.roll(U,-1,1) - 4*U)
        lapV = (np.roll(V,1,0) + np.roll(V,-1,0) + np.roll(V,1,1) + np.roll(V,-1,1) - 4*V)

        # Context-sensitive rules from notes, toned down for distinctness
        contrast = np.abs(lapU - lapV)
        homogeneity = 1 - contrast
        local_Du = Du * (1 - 0.1 * contrast)  # Mild slow down
        local_Dv = Dv * (1 + 0.1 * contrast)  # Mild increase
        F_local = F * (1 + 0.1 * homogeneity)  # Mild amplify

        UVV = U * V * V
        dU = local_Du * lapU - UVV + F_local * (1 - U)
        dV = local_Dv * lapV + UVV - (F + k) * V

        U += dU
        V += dV

        # Controlled stochastic noise (lower amp for distinct patterns)
        U += (perlin - 0.5) * (noise_amp * 0.5)  # Reduced
        V += (np.random.rand(grid_size, grid_size) - 0.5) * (noise_amp * 0.25)

        U = np.clip(U, 0, 1)
        V = np.clip(V, 0, 1)

        if t % 50 == 0:  # Yield less frequently for smoother live view
            field = V - U
            field = (field - field.min()) / (field.max() - field.min() + 1e-9)
            yield field

def finalize_pattern(field, num_colors=8, contrast=1.2, brightness=1.0, palette=None, output_dir=None):
    if output_dir is None:
        output_dir = os.path.expanduser("~/Documents/MorphoProject/python_generator/outputs")
    os.makedirs(output_dir, exist_ok=True)

    field = np.clip(field, 0, 1)
    if field.max() > field.min():
        field = (field - field.min()) / (field.max() - field.min())

    # Smooth pattern
    img_arr = (plt.cm.turbo(field)[:, :, :3] * 255).astype(np.uint8)
    img = Image.fromarray(img_arr)
    img = ImageEnhance.Contrast(img).enhance(contrast * 1.2)  # Boost contrast for distinctness
    img = ImageEnhance.Brightness(img).enhance(brightness)
    smooth_path = os.path.join(output_dir, "pattern.png")
    img.save(smooth_path)

    # Crochet grid (pixel -> stitch from notes)
    grid_size = 60
    quantized = (field * (num_colors - 1)).astype(int)
    crochet = Image.new("RGB", (grid_size, grid_size))

    if palette and len(palette) >= num_colors:
        colors = [tuple(int(h[i:i+2], 16) for i in (1,3,5)) for h in palette[:num_colors]]
    else:
        colors = [(int(c[0]*255), int(c[1]*255), int(c[2]*255)) 
                  for c in plt.cm.turbo(np.linspace(0,1,num_colors))[:, :3]]

    orig_h, orig_w = field.shape
    for y in range(grid_size):
        for x in range(grid_size):
            orig_y = int(y * orig_h / grid_size)
            orig_x = int(x * orig_w / grid_size)
            idx = quantized[orig_y, orig_x]
            crochet.putpixel((x, y), colors[idx])

    large = crochet.resize((420, 420), Image.NEAREST)
    large.save(os.path.join(output_dir, "crochet_grid.png"))

    return img, large