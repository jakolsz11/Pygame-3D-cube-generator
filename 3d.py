import math
import pygame

# ============================================================
# USTAWIENIA OKNA
# ============================================================

WIDTH, HEIGHT = 1000, 700
FPS = 60

BG_COLOR = (18, 18, 24)
AXIS_X_COLOR = (220, 70, 70) #red
AXIS_Y_COLOR = (70, 220, 70) #green
AXIS_Z_COLOR = (70, 120, 255) #blue
CUBE_COLOR = (240, 240, 240)
TEXT_COLOR = (220, 220, 220)

# Pole widzenia kamery w stopniach.
# Im większe FOV, tym "szerszy obiektyw".
FOV = 70

# Minimalna odległość od kamery, przy której jeszcze rysujemy punkt.
# To chroni przed dzieleniem przez bardzo małe liczby.
NEAR_PLANE = 0.1


# ============================================================
# PROSTE NARZĘDZIA DO WEKTORÓW 3D
# ============================================================

def vec_add(a, b):
    """Dodawanie dwóch wektorów 3D."""
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vec_sub(a, b):
    """Odejmowanie dwóch wektorów 3D."""
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vec_dot(a, b):
    """Iloczyn skalarny."""
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vec_cross(a, b):
    """Iloczyn wektorowy."""
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def vec_length(v):
    """Długość wektora."""
    return math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)


def vec_normalize(v):
    """Normalizacja wektora do długości 1."""
    length = vec_length(v)
    if length == 0:
        return (0, 0, 0)
    return (v[0] / length, v[1] / length, v[2] / length)


# ============================================================
# OBROTY PUNKTU WOKÓŁ OSI X I Y
# ============================================================

def rotate_x(point, angle):
    """
    Obrót punktu wokół osi X.
    Oś X pozostaje bez zmian, obracają się Y i Z.
    """
    x, y, z = point
    c = math.cos(angle)
    s = math.sin(angle)
    return (x, y * c - z * s, y * s + z * c)


def rotate_y(point, angle):
    """
    Obrót punktu wokół osi Y.
    Oś Y pozostaje bez zmian, obracają się X i Z.
    """
    x, y, z = point
    c = math.cos(angle)
    s = math.sin(angle)
    return (x * c + z * s, y, -x * s + z * c)

def rotate_z(point, angle):
    """
    Obrót punktu wokół osi Z.
    Oś Z pozostaje bez zmian, obracają się X i Y.
    """
    x, y, z = point
    c = math.cos(angle)
    s = math.sin(angle)
    return (x * c - y * s, x * s + y * c, z)


# ============================================================
# KAMERA ORBITUJĄCA WOKÓŁ ŚRODKA SCENY
# ============================================================

class OrbitCamera:
    """
    Kamera orbitująca:
    - ma punkt target, na który patrzy,
    - ma odległość od targetu,
    - ma yaw i pitch, czyli obrót wokół sceny.
    """

    def __init__(self, target=(0, 0, 0), distance=8.0, yaw=0.8, pitch=0.5):
        self.target = target
        self.distance = distance
        self.yaw = yaw
        self.pitch = pitch

    def get_position(self):
        """
        Zamieniamy współrzędne sferyczne (distance, yaw, pitch)
        na pozycję kamery w przestrzeni 3D.
        """
        x = self.target[0] + self.distance * math.cos(self.pitch) * math.cos(self.yaw)
        y = self.target[1] + self.distance * math.cos(self.pitch) * math.sin(self.yaw)
        z = self.target[2] + self.distance * math.sin(self.pitch)
        return (x, y, z)

    def get_basis(self):
        """
        Zwraca trzy osie kamery:
        - forward: gdzie kamera patrzy
        - right: co jest po prawej
        - up: co jest do góry

        To jest kluczowe, bo dzięki temu potrafimy zamienić
        punkt świata na punkt w układzie kamery.
        """
        camera_pos = self.get_position()
        world_up = (0, 0, 1) #docelowo zmienic na (0, 0, 1) czyli ze w gore idzie os z bo teraz idzie y

        forward = vec_normalize(vec_sub(self.target, camera_pos))
        right = vec_normalize(vec_cross(forward, world_up))
        up = vec_cross(right, forward)

        return camera_pos, forward, right, up


# ============================================================
# RZUTOWANIE 3D -> 2D
# ============================================================

def project_point(point, camera):
    """
    Zamienia punkt 3D na punkt 2D na ekranie.

    Kroki:
    1. Bierzemy punkt świata.
    2. Przechodzimy do układu kamery.
    3. Wykonujemy rzut perspektywiczny.
    4. Zamieniamy wynik na piksele ekranu.
    """
    camera_pos, forward, right, up = camera.get_basis()

    # Wektor od kamery do punktu.
    rel = vec_sub(point, camera_pos)

    # Współrzędne punktu w układzie kamery:
    # - x_cam: jak bardzo punkt jest w prawo/lewo względem kamery
    # - y_cam: jak bardzo w górę/dół
    # - z_cam: jak bardzo przed kamerą
    x_cam = vec_dot(rel, right)
    y_cam = vec_dot(rel, up)
    z_cam = vec_dot(rel, forward)

    # Jeśli punkt jest za kamerą albo zbyt blisko, nie rysujemy go.
    if z_cam <= NEAR_PLANE:
        return None

    # Skala perspektywy.
    # Im większe z_cam, tym punkt dalej i tym mniejszy jego rzut.
    f = 1 / math.tan(math.radians(FOV) / 2)

    # Używamy wysokości ekranu jako podstawy skali.
    scale = (HEIGHT / 2) * f

    screen_x = WIDTH / 2 + (x_cam / z_cam) * scale
    screen_y = HEIGHT / 2 - (y_cam / z_cam) * scale

    return (int(screen_x), int(screen_y), z_cam)


# ============================================================
# GEOMETRIA SZEŚCIANU
# ============================================================

# Wierzchołki sześcianu o środku w (0, 0, 0)
# i rozmiarze 2x2x2.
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

# Krawędzie sześcianu: pary indeksów wierzchołków.
cube_edges = [
    (0, 1), (1, 2), (2, 3), (3, 0),
    (4, 5), (5, 6), (6, 7), (7, 4),
    (0, 4), (1, 5), (2, 6), (3, 7),
]


# ============================================================
# FUNKCJE POMOCNICZE DO RYSOWANIA
# ============================================================

def transform_cube(vertices, rot_x, rot_y, rot_z, position, axis):
    """
    Obracamy sześcian wokół własnego środka, a potem przesuwamy go
    w określone miejsce sceny.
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
    Obliczamy współrzędne sześcianu po obrocie wokół jednej z osi (X/Y/Z) o zadany kąt.
    Najpierw przesuwamy punkt do układu, w którym środek sześcianu jest w (0, 0, 0), potem obracamy, a na końcu przesuwamy z powrotem do docelowej pozycji w świecie.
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
    Rysuje odcinek 3D jako linię 2D.
    Jeśli któryś punkt nie daje się poprawnie zrzutować,
    linia nie jest rysowana.
    """
    pp1 = project_point(p1, camera)
    pp2 = project_point(p2, camera)

    if pp1 is None or pp2 is None:
        return

    pygame.draw.line(screen, color, (pp1[0], pp1[1]), (pp2[0], pp2[1]), width)


def draw_axes(screen, camera, axis_length=4, origin=(0.0, 0.0, 0.0)):
    """
    Rysuje osie układu współrzędnych:
    - X na czerwono
    - Y na zielono
    - Z na niebiesko
    """
    
    x_axis = (origin[0] + axis_length, origin[1], origin[2])
    y_axis = (origin[0], origin[1] + axis_length, origin[2])
    z_axis = (origin[0], origin[1], origin[2] + axis_length)

    draw_line_3d(screen, camera, origin, x_axis, AXIS_X_COLOR, 3)
    draw_line_3d(screen, camera, origin, y_axis, AXIS_Y_COLOR, 3)
    draw_line_3d(screen, camera, origin, z_axis, AXIS_Z_COLOR, 3)


def draw_cube(screen, camera, vertices, edges, color):
    """
    Rysuje sześcian w trybie wireframe, czyli jako zestaw krawędzi.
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
    Wyświetla kilka linii tekstu w lewym górnym rogu.
    Jeśli moduł font nie działa, po prostu nic nie rysujemy.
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
    Rysuje opis osi X/Y/Z obok końców osi.
    Oś X jest opisana "X", oś Y "Y", a oś Z "Z".
    Tekst jest rysowany w kolorze odpowiadającym osi.
    """
    if font is None:
        return

    # Pozycje opisów osi
    x_axis_end = (axis_length + text_spacing, 0, 0)
    y_axis_end = (0, axis_length + text_spacing, 0)
    z_axis_end = (0, 0, axis_length + text_spacing)

    # Rysujemy tekst obok końców osi.
    for axis_end, label, color in [(x_axis_end, "X", AXIS_X_COLOR), (y_axis_end, "Y", AXIS_Y_COLOR), (z_axis_end, "Z", AXIS_Z_COLOR)]:
        projected = project_point(axis_end, camera)
        if projected is not None:
            text_surf = font.render(label, True, color)
            text_rect = text_surf.get_rect(center=(projected[0], projected[1]))
            screen.blit(text_surf, text_rect) 



# ============================================================
# GŁÓWNY PROGRAM
# ============================================================

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Prosty renderer 3D - sześcian + kamera orbitująca")
    clock = pygame.time.Clock()

    # Na niektórych instalacjach pygame moduł font może nie być dostępny.
    # Wtedy program nadal uruchomi się bez tekstu pomocniczego na ekranie.
    font = None
    if pygame.font:
        try:
            font = pygame.font.SysFont("consolas", 20)
        except Exception:
            font = None

    # Kamera patrząca na środek sceny.
    camera = OrbitCamera(target=(0, 0, 0), distance=8.0, yaw=0.8, pitch=0.8)

    # Pozycja sześcianu w świecie.
    cube_position = (0.0, 0.0, 0.0)

    # Flaga do obracania kamery myszą.
    dragging = False
    last_mouse_pos = (0, 0)

    # Długość osi 
    axis_length = 4.0

    # Aktualne pozycje wierzchołków sześcianu, które będziemy modyfikować
    # podczas obracania go klawiszami.
    current_points_positions = cube_vertices

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0  # czas jednej klatki w sekundach

        # ----------------------------------------------------
        # OBSŁUGA ZDARZEŃ
        # ----------------------------------------------------
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.MOUSEBUTTONDOWN:
                # Lewy przycisk myszy uruchamia obracanie kamery.
                if event.button == 1:
                    dragging = True
                    last_mouse_pos = pygame.mouse.get_pos()

                # Kółko myszy do przybliżania / oddalania.
                elif event.button == 4:  # scroll up
                    camera.distance = max(2.0, camera.distance - 0.5)
                elif event.button == 5:  # scroll down
                    camera.distance = min(30.0, camera.distance + 0.5)

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    dragging = False

            elif event.type == pygame.MOUSEMOTION and dragging:
                mx, my = pygame.mouse.get_pos()
                dx = mx - last_mouse_pos[0]
                dy = my - last_mouse_pos[1]
                last_mouse_pos = (mx, my)

                # Zmiana yaw i pitch kamery.
                camera.yaw -= dx * 0.01
                camera.pitch += dy * 0.01

                # Ograniczamy pitch, żeby kamera nie "wywróciła się"
                # przy patrzeniu idealnie z góry / z dołu.
                limit = math.radians(89)
                camera.pitch = max(-limit, min(limit, camera.pitch))

        # ----------------------------------------------------
        # OBSŁUGA KLAWIATURY
        # ----------------------------------------------------
        keys = pygame.key.get_pressed()


        # Strzałki przesuwają sześcian w świecie.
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

        # Przesuwamy sześcian o wektor przesunięcia wynikający z klawiszy strzałek i K/M.
        current_points_positions = [vec_add(v, cp) for v in current_points_positions]
        
        # Obracanie sześcianu klawiszami W/S/A/D/Z/X.
        # Kąty obrotu dla każdej osi są zerowane na początku każdej klatki, więc obrót jest
        # płynny i zależy od czasu trzymania klawisza.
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
        # RYSOWANIE
        # ----------------------------------------------------
        screen.fill(BG_COLOR)

        draw_axes(screen, camera, axis_length=0.5, origin=cube_position)
        draw_axes(screen, camera, axis_length=axis_length)
        draw_axes_description(screen, camera, font, axis_length=axis_length, text_spacing=0.15)
        draw_cube(screen, camera, current_points_positions, cube_edges, CUBE_COLOR)

        draw_text(screen, font, [
            "Mysz LPM + ruch: obracanie kamery",
            "Kółko myszy: zoom",
            "W/S: obrót szescianu wokół osi X",
            "A/D: obrót szescianu wokół osi Y",
            "Z/X: obrót sześcianu wokół osi Z",
            "Strzalki: przesuwanie sześcianu w płaszczyźnie XY",
            "K/M: przesuwanie sześcianu w osi Z",
            f"camera distance = {camera.distance:.2f}",
            f"cube position = ({cube_position[0]:.2f}, {cube_position[1]:.2f}, {cube_position[2]:.2f})",
        ])

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()