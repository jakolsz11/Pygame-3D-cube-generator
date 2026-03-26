import math
import pygame

# ============================================================
# WINDOW SETTINGS
# ============================================================

WIDTH, HEIGHT = 1000, 700
FPS = 60

BG_COLOR = (18, 18, 24)
AXIS_X_COLOR = (220, 70, 70)  # red
AXIS_Y_COLOR = (70, 220, 70)  # green
AXIS_Z_COLOR = (70, 120, 255)  # blue
CUBE_COLOR = (240, 240, 240)
TEXT_COLOR = (220, 220, 220)

# Camera field of view in degrees.
# The larger the FOV, the "wider" the lens.
FOV = 70

# Minimum distance from the camera at which a point is still rendered.
# This prevents division by very small numbers.
NEAR_PLANE = 0.1


# ============================================================
# SIMPLE 3D VECTOR UTILITIES
# ============================================================

def vec_add(a, b):
    """Add two 3D vectors."""
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vec_sub(a, b):
    """Subtract two 3D vectors."""
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vec_dot(a, b):
    """Dot product."""
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vec_cross(a, b):
    """Cross product."""
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def vec_length(v):
    """Vector length."""
    return math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)


def vec_normalize(v):
    """Normalize a vector to length 1."""
    length = vec_length(v)
    if length == 0:
        return (0, 0, 0)
    return (v[0] / length, v[1] / length, v[2] / length)


# ============================================================
# POINT ROTATIONS AROUND THE X, Y, AND Z AXES
# ============================================================

def rotate_x(point, angle):
    """
    Rotate a point around the X axis.
    The X axis remains unchanged; Y and Z are rotated.
    """
    x, y, z = point
    c = math.cos(angle)
    s = math.sin(angle)
    return (x, y * c - z * s, y * s + z * c)


def rotate_y(point, angle):
    """
    Rotate a point around the Y axis.
    The Y axis remains unchanged; X and Z are rotated.
    """
    x, y, z = point
    c = math.cos(angle)
    s = math.sin(angle)
    return (x * c + z * s, y, -x * s + z * c)

def rotate_z(point, angle):
    """
    Rotate a point around the Z axis.
    The Z axis remains unchanged; X and Y are rotated.
    """
    x, y, z = point
    c = math.cos(angle)
    s = math.sin(angle)
    return (x * c - y * s, x * s + y * c, z)


# ============================================================
# CAMERA ORBITING AROUND THE CENTER OF THE SCENE
# ============================================================

class OrbitCamera:
    """
    Orbit camera:
    - has a target point it looks at,
    - has a distance from the target,
    - has yaw and pitch, which define rotation around the scene.
    """

    def __init__(self, target=(0, 0, 0), distance=8.0, yaw=0.8, pitch=0.5):
        self.target = target
        self.distance = distance
        self.yaw = yaw
        self.pitch = pitch

    def get_position(self):
        """
        Convert spherical coordinates (distance, yaw, pitch)
        into a camera position in 3D space.
        """
        x = self.target[0] + self.distance * math.cos(self.pitch) * math.cos(self.yaw)
        y = self.target[1] + self.distance * math.cos(self.pitch) * math.sin(self.yaw)
        z = self.target[2] + self.distance * math.sin(self.pitch)
        return (x, y, z)

    def get_basis(self):
        """
        Returns the three camera axes:
        - forward: where the camera is looking
        - right: what is to the right
        - up: what is upward

        This is crucial because it lets us convert
        a world-space point into camera-space coordinates.
        """
        camera_pos = self.get_position()
        world_up = (0, 0, 1)  # target setup: Z axis points upward

        forward = vec_normalize(vec_sub(self.target, camera_pos))
        right = vec_normalize(vec_cross(forward, world_up))
        up = vec_cross(right, forward)

        return camera_pos, forward, right, up


# ============================================================
# 3D -> 2D PROJECTION
# ============================================================

def project_point(point, camera):
    """
    Convert a 3D point into a 2D point on the screen.

    Steps:
    1. Take the world-space point.
    2. Transform it into camera space.
    3. Apply perspective projection.
    4. Convert the result into screen pixels.
    """
    camera_pos, forward, right, up = camera.get_basis()

    # Vector from the camera to the point.
    rel = vec_sub(point, camera_pos)

    # Point coordinates in camera space:
    # - x_cam: how far the point is to the right/left relative to the camera
    # - y_cam: how far up/down it is
    # - z_cam: how far in front of the camera it is
    x_cam = vec_dot(rel, right)
    y_cam = vec_dot(rel, up)
    z_cam = vec_dot(rel, forward)

    # If the point is behind the camera or too close, do not render it.
    if z_cam <= NEAR_PLANE:
        return None

    # Perspective scale.
    # The larger z_cam is, the farther the point is and the smaller its projection becomes.
    f = 1 / math.tan(math.radians(FOV) / 2)

    # Use the screen height as the base scale.
    scale = (HEIGHT / 2) * f

    screen_x = WIDTH / 2 + (x_cam / z_cam) * scale
    screen_y = HEIGHT / 2 - (y_cam / z_cam) * scale

    return (int(screen_x), int(screen_y), z_cam)


# ============================================================
# CUBE GEOMETRY
# ============================================================

# Vertices of a cube centered at (0, 0, 0)
# with a size of 2x2x2.
cube_vertices = [
    (-1, -1, -1),
    ( 1, -1, -1),
    ( 1,  1, -1),
    (-1,  1, -1),
    (-1, -1,  1),
    ( 1, -1,  1),
    ( 1,  1,  1),
    (-1,  1,  1),
]

# Cube edges: pairs of vertex indices.
cube_edges = [
    (0, 1), (1, 2), (2, 3), (3, 0),
    (4, 5), (5, 6), (6, 7), (7, 4),
    (0, 4), (1, 5), (2, 6), (3, 7),
]


# ============================================================
# HELPER DRAWING FUNCTIONS
# ============================================================

def transform_cube(vertices, rot_x, rot_y, rot_z, position, axis):
    """
    Rotate the cube around its own center and then move it
    to a chosen position in the scene.
    """
    transformed = []

    if axis == 'x':
        for v in vertices:
            p = rotate_y(v, rot_y)
            p = rotate_z(p, rot_z)
            p = rotate_x(p, rot_x)
            p = vec_add(p, position)
            transformed.append(p)
    elif axis == 'y':
        for v in vertices:
            p = rotate_x(v, rot_x)
            p = rotate_z(p, rot_z)
            p = rotate_y(p, rot_y)
            p = vec_add(p, position)
            transformed.append(p)
    elif axis == 'z':
        for v in vertices:
            p = rotate_x(v, rot_x)
            p = rotate_y(p, rot_y)
            p = rotate_z(p, rot_z)
            p = vec_add(p, position)
            transformed.append(p)
    else:
        for v in vertices:
            p = vec_add(v, position)
            transformed.append(p)

    # p = vec_add(p, position)
    # transformed.append(p)

    return transformed

def transform_cube(current_points_positions, cube_position, axis_of_rotation, angle):
    """
    Compute the cube coordinates after rotating around one of the axes (X/Y/Z) by a given angle.
    First move the point into a coordinate system where the cube center is at (0, 0, 0), then rotate it, and finally move it back to its target position in world space.
    """
    transformed = []

    if axis_of_rotation == 'x':
        for v in current_points_positions:
            p = rotate_x(vec_sub(v, cube_position), angle)
            p = vec_add(p, cube_position)
            transformed.append(p)
    elif axis_of_rotation == 'y':
        for v in current_points_positions:
            p = rotate_y(vec_sub(v, cube_position), angle)
            p = vec_add(p, cube_position)
            transformed.append(p)
    elif axis_of_rotation == 'z':
        for v in current_points_positions:
            p = rotate_z(vec_sub(v, cube_position), angle)
            p = vec_add(p, cube_position)
            transformed.append(p)
    else:
        transformed = current_points_positions
    
    return transformed

def draw_line_3d(screen, camera, p1, p2, color, width=2):
    """
    Draw a 3D segment as a 2D line.
    If either point cannot be projected correctly,
    the line is not drawn.
    """
    pp1 = project_point(p1, camera)
    pp2 = project_point(p2, camera)

    if pp1 is None or pp2 is None:
        return

    pygame.draw.line(screen, color, (pp1[0], pp1[1]), (pp2[0], pp2[1]), width)


def draw_axes(screen, camera, axis_length=4, origin=(0.0, 0.0, 0.0)):
    """
    Draw the coordinate axes:
    - X in red
    - Y in green
    - Z in blue
    """
    
    x_axis = (origin[0] + axis_length, origin[1], origin[2])
    y_axis = (origin[0], origin[1] + axis_length, origin[2])
    z_axis = (origin[0], origin[1], origin[2] + axis_length)

    draw_line_3d(screen, camera, origin, x_axis, AXIS_X_COLOR, 3)
    draw_line_3d(screen, camera, origin, y_axis, AXIS_Y_COLOR, 3)
    draw_line_3d(screen, camera, origin, z_axis, AXIS_Z_COLOR, 3)


def draw_cube(screen, camera, vertices, edges, color):
    """
    Draw the cube in wireframe mode, as a set of edges.
    """
    projected = [project_point(v, camera) for v in vertices]

    for a, b in edges:
        if projected[a] is not None and projected[b] is not None:
            pygame.draw.line(
                screen,
                color,
                (projected[a][0], projected[a][1]),
                (projected[b][0], projected[b][1]),
                2
            )


def draw_text(screen, font, lines):
    """
    Display several lines of text in the top-left corner.
    If the font module is unavailable, nothing is drawn.
    """
    if font is None:
        return

    y = 10
    for line in lines:
        surf = font.render(line, True, TEXT_COLOR)
        screen.blit(surf, (10, y))
        y += 24

def draw_axes_description(screen, camera, font, axis_length=4.0, text_spacing = 0.1):
    """
    Draw X/Y/Z axis labels near the ends of the axes.
    The X axis is labeled "X", the Y axis "Y", and the Z axis "Z".
    The text is drawn in the color corresponding to each axis.
    """
    if font is None:
        return

    # Axis label positions
    x_axis_end = (axis_length + text_spacing, 0, 0)
    y_axis_end = (0, axis_length + text_spacing, 0)
    z_axis_end = (0, 0, axis_length + text_spacing)

    # Draw text next to the axis endpoints.
    for axis_end, label, color in [(x_axis_end, "X", AXIS_X_COLOR), (y_axis_end, "Y", AXIS_Y_COLOR), (z_axis_end, "Z", AXIS_Z_COLOR)]:
        projected = project_point(axis_end, camera)
        if projected is not None:
            text_surf = font.render(label, True, color)
            text_rect = text_surf.get_rect(center=(projected[0], projected[1]))
            screen.blit(text_surf, text_rect) 



# ============================================================
# MAIN PROGRAM
# ============================================================

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Simple 3D Renderer - Cube + Orbit Camera")
    clock = pygame.time.Clock()

    # On some pygame installations, the font module may be unavailable.
    # In that case, the program will still run without helper text on screen.
    font = None
    if pygame.font:
        try:
            font = pygame.font.SysFont("consolas", 20)
        except Exception:
            font = None

    # Camera looking at the center of the scene.
    camera = OrbitCamera(target=(0, 0, 0), distance=8.0, yaw=0.8, pitch=0.8)

    # Cube position in world space.
    cube_position = (0.0, 0.0, 0.0)

    # Flag for rotating the camera with the mouse.
    dragging = False
    last_mouse_pos = (0, 0)

    # Axis length
    axis_length = 4.0

    # Current cube vertex positions, which will be modified
    # while rotating the cube with the keyboard.
    current_points_positions = cube_vertices

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0  # frame time in seconds

        # ----------------------------------------------------
        # EVENT HANDLING
        # ----------------------------------------------------
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.MOUSEBUTTONDOWN:
                # Left mouse button starts camera rotation.
                if event.button == 1:
                    dragging = True
                    last_mouse_pos = pygame.mouse.get_pos()

                # Mouse wheel for zooming in / out.
                elif event.button == 4:  # zoom in
                    camera.distance = max(2.0, camera.distance - 0.5)
                elif event.button == 5:  # zoom out
                    camera.distance = min(30.0, camera.distance + 0.5)

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    dragging = False

            elif event.type == pygame.MOUSEMOTION and dragging:
                mx, my = pygame.mouse.get_pos()
                dx = mx - last_mouse_pos[0]
                dy = my - last_mouse_pos[1]
                last_mouse_pos = (mx, my)

                # Update camera yaw and pitch.
                # yaw changes when moving the mouse left/right, pitch changes when moving it up/down.
                camera.yaw -= dx * 0.01
                camera.pitch += dy * 0.01

                # Clamp pitch so the camera does not "flip"
                # when looking straight from above / below.
                limit = math.radians(89)
                camera.pitch = max(-limit, min(limit, camera.pitch))

        # ----------------------------------------------------
        # KEYBOARD HANDLING
        # ----------------------------------------------------
        keys = pygame.key.get_pressed()

        # Arrow keys move the cube in world space.
        move_speed = 2.5 * dt
        cp = [0.0, 0.0, 0.0]

        x, y, z = cube_position
        if keys[pygame.K_LEFT]:
            x += move_speed
            cp[0] += move_speed
        if keys[pygame.K_RIGHT]:
            x -= move_speed
            cp[0] -= move_speed
        if keys[pygame.K_UP]:
            y -= move_speed
            cp[1] -= move_speed
        if keys[pygame.K_DOWN]:
            y += move_speed
            cp[1] += move_speed
        if keys[pygame.K_k]:
            z += move_speed
            cp[2] += move_speed
        if keys[pygame.K_m]:
            z -= move_speed
            cp[2] -= move_speed

        cube_position = (x, y, z)

        # Move the cube by the translation vector produced by the arrow keys and K/M.
        current_points_positions = [vec_add(v, cp) for v in current_points_positions]
        
        # Rotate the cube with W/S/A/D/Z/X.
        # Rotation angles for each axis are reset at the start of every frame,
        # so the rotation stays smooth and depends on how long the key is held.
        angle_rot_y = 0.0
        angle_rot_x = 0.0
        angle_rot_z = 0.0

        if keys[pygame.K_a]:
            angle_rot_y += 1.5 * dt
            current_points_positions = transform_cube(current_points_positions, cube_position, 'y', angle_rot_y)
        if keys[pygame.K_d]:
            angle_rot_y -= 1.5 * dt
            current_points_positions = transform_cube(current_points_positions, cube_position, 'y', angle_rot_y)
        if keys[pygame.K_w]:
            angle_rot_x += 1.5 * dt
            current_points_positions = transform_cube(current_points_positions, cube_position, 'x', angle_rot_x)
        if keys[pygame.K_s]:
            angle_rot_x -= 1.5 * dt
            current_points_positions = transform_cube(current_points_positions, cube_position, 'x', angle_rot_x)
        if keys[pygame.K_z]:
            angle_rot_z += 1.5 * dt
            current_points_positions = transform_cube(current_points_positions, cube_position, 'z', angle_rot_z)
        if keys[pygame.K_x]:
            angle_rot_z -= 1.5 * dt
            current_points_positions = transform_cube(current_points_positions, cube_position, 'z', angle_rot_z)

        # ----------------------------------------------------
        # DRAWING
        # ----------------------------------------------------
        screen.fill(BG_COLOR)

        draw_axes(screen, camera, axis_length=0.5, origin=cube_position)
        draw_axes(screen, camera, axis_length=axis_length)
        draw_axes_description(screen, camera, font, axis_length=axis_length, text_spacing=0.15)
        draw_cube(screen, camera, current_points_positions, cube_edges, CUBE_COLOR)

        draw_text(screen, font, [
            "LMB + mouse move: rotate camera",
            "Mouse wheel: zoom",
            "W/S: rotate cube around the X axis",
            "A/D: rotate cube around the Y axis",
            "Z/X: rotate cube around the Z axis",
            "Arrow keys: move cube in the XY plane",
            "K/M: move cube along the Z axis",
            f"camera distance = {camera.distance:.2f}",
            f"cube position = ({cube_position[0]:.2f}, {cube_position[1]:.2f}, {cube_position[2]:.2f})",
        ])

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()