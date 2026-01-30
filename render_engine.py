"""
3D rendering engine with GLFW, ModernGL, and animated models.
"""

import os
import numpy as np
import threading
import time
import random
import glfw
import moderngl
import pyrr
import trimesh
from pygltflib import GLTF2
from PIL import Image
import base64
import io
from config_enhanced import *
import re

# Graphics state
window = None
eye_textures = []
mouth_textures = []
current_eye_frame = 0
current_eye_frame_left = 0  # Independent left eye control
current_eye_frame_right = 0  # Independent right eye control
current_mouth_frame = 0

# Blinking and winking state
last_blink_time = 0
next_blink_delay = 0
blink_state = "open"
wink_state = "none"  # "none", "wink_left", "wink_right"
wink_end_time = 0
last_blink_frame_time = 0

def _load_gltf_image_as_array(gltf: GLTF2, image_idx: int):
    """Load image from GLTF as NumPy array."""
    image = gltf.images[image_idx]
    
    if image.uri:
        if image.uri.startswith("data:"):
            header, b64 = image.uri.split(",", 1)
            data = base64.b64decode(b64)
        else:
            img_path = os.path.join(os.path.dirname(gltf.source_file), image.uri)
            with open(img_path, "rb") as f:
                data = f.read()
    else:
        buf_view = gltf.bufferViews[image.bufferView]
        buffer_idx = buf_view.buffer
        gltf_buffer = gltf.buffers[buffer_idx]
        
        if gltf_buffer.uri:
            buffer_path = os.path.join(os.path.dirname(gltf.source_file), gltf_buffer.uri)
            with open(buffer_path, 'rb') as f:
                buffer_data = f.read()
        else:
            with open(gltf.source_file, 'rb') as f:
                magic = f.read(4)
                version = f.read(4)
                length = f.read(4)
                json_chunk_length = int.from_bytes(f.read(4), 'little')
                json_chunk_type = f.read(4)
                f.read(json_chunk_length)
                bin_chunk_length = int.from_bytes(f.read(4), 'little')
                bin_chunk_type = f.read(4)
                buffer_data = f.read(bin_chunk_length)
        
        offset = buf_view.byteOffset or 0
        length = buf_view.byteLength
        data = buffer_data[offset : offset + length]
    
    im = Image.open(io.BytesIO(data)).convert("RGB")
    return np.array(im, dtype=np.uint8)

def _load_one_model(ctx, prog, file_path: str):
    """Load a single GLTF/GLB model."""
    print(f"[RENDER] Loading '{file_path}'...")
    
    gltf = GLTF2().load(file_path)
    gltf.source_file = file_path
    
    scene = trimesh.load(file_path, force="scene", process=False)
    geom = list(scene.geometry.values())[0]
    
    verts = geom.vertices.astype('f4')
    faces = geom.faces.astype('i4')
    normals = geom.vertex_normals.astype('f4') if np.any(geom.vertex_normals) else geom.vertex_normals
    
    if hasattr(geom.visual, 'uv') and geom.visual.uv is not None:
        uvs = geom.visual.uv.astype('f4')
    else:
        uvs = np.zeros_like(verts[:, :2], dtype='f4')
    
    vertex_array = np.hstack((verts, normals, uvs)).astype('f4')
    vbo = ctx.buffer(vertex_array.tobytes())
    ibo = ctx.buffer(faces.tobytes())
    
    vao = ctx.vertex_array(
        prog,
        [(vbo, '3f 3f 2f', 'in_position', 'in_normal', 'in_uv')],
        ibo
    )
    
    # Load texture
    tex = None
    try:
        if not gltf.textures:
            raise RuntimeError("No textures")
        
        best_texture_idx = 0
        if gltf.materials and len(gltf.materials) > 0:
            mat = gltf.materials[0]
            if hasattr(mat, 'pbrMetallicRoughness') and mat.pbrMetallicRoughness:
                pbr = mat.pbrMetallicRoughness
                if hasattr(pbr, 'baseColorTexture') and pbr.baseColorTexture:
                    best_texture_idx = pbr.baseColorTexture.index
        
        tex_obj = gltf.textures[best_texture_idx]
        image_idx = tex_obj.source
        tex_data = _load_gltf_image_as_array(gltf, image_idx)
        
        if tex_data.ndim == 3 and tex_data.shape[2] == 4:
            tex_data = tex_data[:, :, :3]
        
        tex_data = np.flipud(tex_data)
        height, width = tex_data.shape[:2]
        tex = ctx.texture((width, height), 3, tex_data.tobytes())
        tex.build_mipmaps()
        tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        tex.anisotropy = 16.0
        
        print(f"  ✓ Texture: {width}×{height}")
    except Exception as exc:
        print(f"  ⚠️ Texture failed: {exc}")
        tex = ctx.texture((1, 1), 3, data=b'\xff\xff\xff')
        tex.build_mipmaps()
        tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
    
    tex.use(location=0)
    prog['baseColorTex'].value = 0
    
    model_matrix = np.eye(4, dtype='f4')
    
    return {"vao": vao, "tex": tex, "model": model_matrix, "name": file_path}

def _load_all_models(ctx, prog):
    """Load all model files."""
    models = []
    
    for fn in MODEL_FILES:
        if not os.path.exists(fn):
            print(f"⚠️ File not found: {fn}")
            continue
        model = _load_one_model(ctx, prog, fn)
        models.append(model)
    
    return models

def create_text_texture(ctx, text, width=800, height=100):
    """Create texture with rendered text."""
    from PIL import ImageDraw, ImageFont
    
    img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    try:
        font = ImageFont.truetype("arial.ttf", 24)
    except:
        font = ImageFont.load_default()
    
    words = text.split()
    lines = []
    current_line = []
    
    for word in words:
        test_line = ' '.join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        if bbox[2] - bbox[0] < width - 40:
            current_line.append(word)
        else:
            if current_line:
                lines.append(' '.join(current_line))
            current_line = [word]
    
    if current_line:
        lines.append(' '.join(current_line))
    
    lines = lines[-2:]
    
    y_offset = 10
    for line in lines:
        for dx, dy in [(-1,-1), (-1,1), (1,-1), (1,1)]:
            draw.text((20+dx, y_offset+dy), line, font=font, fill=(0, 0, 0, 255))
        draw.text((20, y_offset), line, font=font, fill=(255, 255, 255, 255))
        y_offset += 35
    
    img = img.transpose(Image.FLIP_TOP_BOTTOM)
    texture = ctx.texture(img.size, 4, img.tobytes())
    texture.filter = (moderngl.LINEAR, moderngl.LINEAR)
    
    return texture

def load_eye_textures(ctx):
    """Load eye animation textures."""
    global eye_textures
    eye_textures = []
    
    for i in range(6):
        img_path = f"textures/eye_{i}.png"
        if not os.path.exists(img_path):
            continue
        img = Image.open(img_path).convert("RGBA")
        img = img.transpose(Image.FLIP_TOP_BOTTOM)
        tex = ctx.texture(img.size, 4, img.tobytes())
        tex.build_mipmaps()
        tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        tex.anisotropy = 16.0
        eye_textures.append(tex)
    
    print(f"  ✓ Loaded {len(eye_textures)} eye textures")

def load_mouth_textures(ctx):
    """Load mouth animation textures."""
    global mouth_textures
    mouth_textures = []
    
    for i in range(1, 7):
        img_path = f"textures/m{i}.png"
        if not os.path.exists(img_path):
            continue
        img = Image.open(img_path).convert("RGBA")
        img = img.transpose(Image.FLIP_TOP_BOTTOM)
        tex = ctx.texture(img.size, 4, img.tobytes())
        tex.build_mipmaps()
        tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        tex.anisotropy = 16.0
        mouth_textures.append(tex)
    
    print(f"  ✓ Loaded {len(mouth_textures)} mouth textures")

def find_special_models(models):
    """Identify eye and mouth models."""
    eye_left = None
    eye_right = None
    mouth = None
    
    for m in models:
        name_lower = m["name"].lower()
        if "eye_l" in name_lower or "eye.l" in name_lower or "left_eye" in name_lower:
            eye_left = m
        elif "eye_r" in name_lower or "eye.r" in name_lower or "right_eye" in name_lower:
            eye_right = m
        elif "mouth" in name_lower:
            mouth = m
    
    return eye_left, eye_right, mouth

def get_next_blink_delay():
    """Generate random blink interval."""
    if BLINK_VARIATION:
        rand = random.random()
        if rand < 0.7:
            return random.uniform(2.0, 5.0)
        elif rand < 0.9:
            return random.uniform(1.5, 2.5)
        else:
            return random.uniform(5.0, 8.0)
    else:
        return random.uniform(BLINK_MIN_INTERVAL, BLINK_MAX_INTERVAL)

def update_eye_blink():
    """Update eye blinking and winking animation."""
    global current_eye_frame, current_eye_frame_left, current_eye_frame_right
    global last_blink_time, next_blink_delay
    global blink_state, wink_state, wink_end_time, last_blink_frame_time
    
    if len(eye_textures) == 0:
        return
    
    current_time = time.time()
    num_frames = len(eye_textures)
    
    # Handle winking (takes priority over blinking)
    if wink_state != "none":
        if current_time >= wink_end_time:
            # Wink finished - return to normal
            wink_state = "none"
            current_eye_frame_left = 0
            current_eye_frame_right = 0
        elif wink_state == "wink_left":
            # Left eye closed, right eye open
            current_eye_frame_left = num_frames - 1  # Closed
            current_eye_frame_right = 0  # Open
        elif wink_state == "wink_right":
            # Right eye closed, left eye open
            current_eye_frame_left = 0  # Open
            current_eye_frame_right = num_frames - 1  # Closed
        
        # Update combined frame for compatibility
        current_eye_frame = current_eye_frame_left
        return
    
    # Normal blinking (both eyes together)
    if blink_state == "open":
        if current_time - last_blink_time >= next_blink_delay:
            blink_state = "closing"
            last_blink_frame_time = current_time
            current_eye_frame = 0
    
    elif blink_state == "closing":
        if current_time - last_blink_frame_time >= BLINK_FRAME_DURATION:
            current_eye_frame += 2
            last_blink_frame_time = current_time
            
            if current_eye_frame >= num_frames - 1:
                current_eye_frame = num_frames - 1
                blink_state = "closed"
                last_blink_frame_time = current_time
    
    elif blink_state == "closed":
        if current_time - last_blink_frame_time >= BLINK_CLOSED_DURATION:
            blink_state = "opening"
            last_blink_frame_time = current_time
    
    elif blink_state == "opening":
        if current_time - last_blink_frame_time >= BLINK_FRAME_DURATION:
            current_eye_frame -= 1
            last_blink_frame_time = current_time
            
            if current_eye_frame <= 0:
                current_eye_frame = 0
                blink_state = "open"
                last_blink_time = current_time
                next_blink_delay = get_next_blink_delay()
    
    # Update individual eyes to match combined frame during normal blink
    current_eye_frame_left = current_eye_frame
    current_eye_frame_right = current_eye_frame

def update_mouth_animation():
    """Update mouth animation based on audio."""
    global current_mouth_frame
    
    # Import here to avoid circular dependency
    from audio_pipeline import get_mouth_amplitude, is_playing_event
    
    if len(mouth_textures) == 0:
        return
    
    num_frames = len(mouth_textures)
    
    if is_playing_event.is_set():
        max_amplitude = 10000
        mouth_amp = get_mouth_amplitude()
        normalized = min(mouth_amp / max_amplitude, 1.0)
        frame = int(normalized * (num_frames - 1))
        
        # Mouth animation (debug disabled for clean output)
        current_mouth_frame = frame
    else:
        current_mouth_frame = 0

def trigger_wink(eye="left", duration=0.3):
    """
    Trigger a wink animation.
    
    Args:
        eye: "left" or "right" - which eye to wink
        duration: How long to hold the wink in seconds
    """
    global wink_state, wink_end_time
    
    if eye == "left":
        wink_state = "wink_left"
        print(f"[WINK] 😉 Left eye winking for {duration}s")
    elif eye == "right":
        wink_state = "wink_right"
        print(f"[WINK] 😉 Right eye winking for {duration}s")
    else:
        print(f"[WINK] ⚠️ Unknown eye '{eye}'")
        return
    
    wink_end_time = time.time() + duration

def render_head():
    """Main render loop."""
    global window
    
    # Import here to avoid circular dependency
    from head_controller import update_idle_animation, create_rotation_matrix, get_idle_rotation
    import audio_pipeline  # Import module, not variable, so we get updates
    
    if not glfw.init():
        print("❌ GLFW init failed")
        return
    
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.SAMPLES, 4)
    glfw.window_hint(glfw.RESIZABLE, glfw.TRUE)
    
    window = glfw.create_window(WINDOW_WIDTH, WINDOW_HEIGHT, "AI Chatbot", None, None)
    if not window:
        glfw.terminate()
        print("❌ Window creation failed")
        return
    
    glfw.make_context_current(window)
    ctx = moderngl.create_context()
    ctx.enable(moderngl.DEPTH_TEST)
    ctx.enable(moderngl.BLEND)
    ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
    
    # 3D shader
    prog_3d = ctx.program(
        vertex_shader="""
            #version 330 core
            in vec3 in_position;
            in vec3 in_normal;
            in vec2 in_uv;
            
            uniform mat4 model;
            uniform mat4 view;
            uniform mat4 projection;
            
            out vec3 v_normal;
            out vec2 v_uv;
            
            void main() {
                gl_Position = projection * view * model * vec4(in_position, 1.0);
                v_normal = mat3(transpose(inverse(model))) * in_normal;
                v_uv = in_uv;
            }
        """,
        fragment_shader="""
            #version 330 core
            in vec3 v_normal;
            in vec2 v_uv;
            
            uniform sampler2D baseColorTex;
            uniform vec3 lightDir;
            uniform vec3 lightColor;
            
            out vec4 fragColor;
            
            void main() {
                vec4 texColor = texture(baseColorTex, v_uv);
                
                if (!gl_FrontFacing) {
                    fragColor = vec4(1.0, 1.0, 1.0, 1.0);
                    return;
                }
                
                if (texColor.a <= 0.0) {
                    discard;
                }
                
                vec3 base = texColor.rgb;
                vec3 L = normalize(lightDir);
                vec3 N = normalize(v_normal);
                float NdotL = max(dot(N, L), 0.0);
                
                float ambient = 0.3;
                float diffuse = NdotL * 0.7;
                vec3 col = base * lightColor * (ambient + diffuse);
                
                fragColor = vec4(col, texColor.a);
            }
        """
    )
    
    # 2D text shader
    prog_2d = ctx.program(
        vertex_shader="""
            #version 330 core
            in vec2 in_position;
            in vec2 in_uv;
            out vec2 v_uv;
            
            void main() {
                gl_Position = vec4(in_position, 0.0, 1.0);
                v_uv = in_uv;
            }
        """,
        fragment_shader="""
            #version 330 core
            in vec2 v_uv;
            uniform sampler2D text_texture;
            out vec4 fragColor;
            
            void main() {
                fragColor = texture(text_texture, v_uv);
            }
        """
    )
    
    # Text overlay quad
    quad_vertices = np.array([
        -1.0, -1.0,  0.0, 0.0,
         1.0, -1.0,  1.0, 0.0,
         1.0, -0.7,  1.0, 1.0,
        -1.0, -0.7,  0.0, 1.0,
    ], dtype='f4')
    
    quad_indices = np.array([0, 1, 2, 0, 2, 3], dtype='i4')
    quad_vbo = ctx.buffer(quad_vertices.tobytes())
    quad_ibo = ctx.buffer(quad_indices.tobytes())
    quad_vao = ctx.vertex_array(prog_2d, [(quad_vbo, '2f 2f', 'in_position', 'in_uv')], quad_ibo)
    
    # Load models
    models = _load_all_models(ctx, prog_3d)
    load_eye_textures(ctx)
    load_mouth_textures(ctx)
    
    eye_left, eye_right, mouth = find_special_models(models)
    
    # Setup camera
    aspect = WINDOW_WIDTH / WINDOW_HEIGHT
    projection = pyrr.matrix44.create_perspective_projection(
        fovy=FOV, aspect=aspect, near=0.1, far=10.0, dtype='f4'
    )
    
    view = pyrr.matrix44.create_look_at(
        eye=CAMERA_POSITION,
        target=CAMERA_TARGET,
        up=[0, 1, 0],
        dtype='f4'
    )
    
    prog_3d['view'].write(view)
    prog_3d['projection'].write(projection)
    prog_3d['lightDir'].value = (0.0, 0.0, 1.0)
    prog_3d['lightColor'].value = (1.0, 1.0, 1.0)
    
    last_frame_time = time.time()
    text_texture = None
    last_text = ""
    
    # Initialize idle animation
    from head_controller import initialize_idle_animation
    initialize_idle_animation()
    
    print("[RENDER] Render loop starting")
    
    while not glfw.window_should_close(window):
        current_frame_time = time.time()
        delta_time = current_frame_time - last_frame_time
        last_frame_time = current_frame_time
        
        glfw.poll_events()
        ctx.clear(0.1, 0.1, 0.1, 1.0)
        
        # Update animations
        update_mouth_animation()
        update_eye_blink()
        update_idle_animation(delta_time)
        
        # Get current rotation and create matrix
        current_rotation = get_idle_rotation()
        rotation_matrix = create_rotation_matrix(current_rotation)
        
        # Debug output every 10 seconds (not every 2)
        if int(current_frame_time) % 10 == 0 and int(current_frame_time) != int(last_frame_time):
            rot_deg = np.degrees(current_rotation)
            if abs(rot_deg[0]) > 1 or abs(rot_deg[1]) > 1 or abs(rot_deg[2]) > 1:
                print(f"[HEAD] Rotation: x={rot_deg[0]:.1f}° y={rot_deg[1]:.1f}° z={rot_deg[2]:.1f}°")
        
        # Draw 3D models
        for m in models:
            if any(name in m["name"].lower() for name in ["head", "eye", "mouth", "headband"]):
                animated_model = rotation_matrix @ m['model']
                prog_3d['model'].write(animated_model.tobytes())
            else:
                prog_3d['model'].write(m['model'].tobytes())
            
            if m is mouth and mouth_textures:
                mouth_textures[current_mouth_frame].use(0)
            elif m is eye_left and eye_textures:
                eye_textures[current_eye_frame_left].use(0)  # Left eye uses left frame
            elif m is eye_right and eye_textures:
                eye_textures[current_eye_frame_right].use(0)  # Right eye uses right frame
            else:
                m['tex'].use(0)
            
            m['vao'].render()
        
        # Draw text overlay
        if audio_pipeline.current_text_display and audio_pipeline.current_text_display != last_text:
            text_texture = create_text_texture(ctx, audio_pipeline.current_text_display)
            last_text = audio_pipeline.current_text_display
        
        if text_texture and audio_pipeline.current_text_display:
            ctx.disable(moderngl.DEPTH_TEST)
            text_texture.use(0)
            prog_2d['text_texture'].value = 0
            quad_vao.render()
            ctx.enable(moderngl.DEPTH_TEST)
        
        glfw.swap_buffers(window)
        time.sleep(1 / 60.0)
    
    glfw.terminate()
    print("[RENDER] Render loop ended")

def start_render_thread():
    """Start rendering in separate thread."""
    thread = threading.Thread(target=render_head, daemon=True)
    thread.start()
    return thread
