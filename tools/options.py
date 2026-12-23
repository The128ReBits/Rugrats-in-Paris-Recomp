"""Every setting of the games as the configurator shows it: page, section, name, explanation and recommended value.

The keys, values and defaults are the engine's own table (SETTINGS in launcher.py): a row that is new there and has no
place here is listed by missing(). English texts come from that table too; here are the Spanish ones.
"""
BOTH, REPTAR, PARIS = ("reptar", "paris"), ("reptar",), ("paris",)


class Option:
    def __init__(self, key, name, about, best=None, games=BOTH, restart=False):
        self.key = tuple(key.split("."))        # section and key in rugrats.ini
        self.name, self.about = name, about     # Spanish
        self.best = best                        # recommended value; None: the default
        self.games, self.restart = games, restart


O = Option
# page: (key, icon, name, what it is for, sections); section: (name, options); names are (Spanish, English)
PAGES = [
    ("play", "\ue768", ("Jugar", "Play"), ("Elige el juego y el idioma, y a jugar.", "Pick the game and its language, and play."), []),
    ("screen", "\ue7f4", ("Pantalla", "Screen"), ("La forma y el tamaño de la imagen, y la fluidez.", "Shape and size of the picture, and how smooth it is."), [
        (("Ventana", "Window"), [
            O("video.fullscreen", "Pantalla completa", "Ocupa toda la pantalla, sin bordes. Dentro del juego: F11 o Alt+Intro."),
            O("video.scale", "Tamaño de la ventana", "Cuando no está a pantalla completa. 3x son 720 líneas de alto; 6x, 1440.", 4),
            O("video.stretch2d", "Estirar menús y marcadores", "Sí: ocupan todo el ancho, estirados. No: conservan su forma original, centrados.", 0),
        ]),
        (("Fluidez", "Smoothness"), [
            O("video.fps", "Imágenes por segundo", "60, 75, 100 y 150 dan un movimiento perfectamente regular. La velocidad del juego no cambia.", 60, REPTAR),
            O("video.smooth_motion", "Movimiento fluido", "El juego dibuja 20 o 30 imágenes por segundo; esto añade las de en medio. Ni más rápido ni con retraso.", None, PARIS),
            O("video.vsync", "Sincronización vertical", "Sí: la imagen no se parte. No: menos retraso, para monitores G-Sync o FreeSync."),
            O("video.fps_counter", "Contador de imágenes", "Arriba a la derecha, las imágenes por segundo. Dentro del juego: F3."),
            O("video.overlap", "Trabajo adelantado", "Cada imagen sale una más tarde para que el procesador no espere. Solo si te va a tirones."),
        ]),
    ]),
    ("graphics", "\ue790", ("Gráficos", "Graphics"), ("Nitidez, bordes y texturas.", "Sharpness, edges and textures."), [
        (("Nitidez", "Sharpness"), [
            O("video.internal", "Resolución interna", "Con cuántos píxeles se dibuja el juego. 4x es casi 1080p, 6x es 1440p y 9x es 4K.", 6),
            O("video.aa", "Suavizado de bordes", "Reducir: lo dibujado de más se promedia y los bordes quedan lisos. FXAA los suaviza además, un pelín más borroso."),
            O("video.msaa", "Suavizado MSAA", "Suaviza el contorno de los polígonos sin emborronar. Con 9x de resolución pide mucha memoria gráfica.", 2),
            O("video.aniso", "Filtro anisótropo", "Suelos y paredes lejanos dejan de parpadear y se ven limpios."),
            O("video.smooth", "Filtro de la imagen final", "Nítido conserva los píxeles; Suave los difumina al ampliar."),
        ]),
        (("Arreglos de la PlayStation", "Fixing the PlayStation"), [
            O("video.subpixel", "3D sin temblores", "La PlayStation redondeaba los vértices y todo temblaba. Solo cerca: lo lejano se queda como estaba."),
            O("video.perspective", "Texturas rectas", "Las texturas de suelos y paredes dejan de doblarse al moverte. Necesita \"Orden de dibujo corregido\"."),
            O("video.render_fixes", "Orden de dibujo corregido", "Nada se ve a través de las paredes y las caras dobles no parpadean. La luz nueva lo necesita."),
            O("video.dither", "Tramado de puntos", "El punteado de la consola. Sin él y a todo color, los degradados quedan limpios.", 2),
        ]),
        (("Escenario", "Scenery"), [
            O("video.view_ext", "Distancia de dibujo", "Hasta dónde se dibuja en el laberinto del jardín y en Reptar 2010.", 3, REPTAR),
            O("video.cut_smooth", "Escenas fluidas", "Las escenas del juego van a tus imágenes por segundo, no a las 19 del disco.", None, REPTAR),
            O("video.renderer", "Quién dibuja", "La tarjeta gráfica es lo rápido y lo que hace falta para la luz y el color. El procesador es el modo antiguo."),
        ]),
    ]),
    ("light", "\ue706", ("Luz", "Light"), ("Lo que la PlayStation no podía hacer. En el juego, mantén F2 para comparar con el original.",
                                          "What the PlayStation couldn't do. In the game, hold F2 to compare with the original."), [
        (("Sombras", "Shadows"), [
            O("video.ao", "Oclusión ambiental (HBAO)", "Sombra suave en los rincones y donde las cosas tocan el suelo o la pared. Es lo que más cuerpo da.", 2),
            O("video.ao_range", "Alcance de la oclusión", "Hasta dónde llega esa sombra desde cada rincón."),
            O("video.shadows", "Sombras de contacto", "Los personajes y los muebles dan una sombra corta, como de una lámpara encima.", 1),
        ]),
        (("Luz", "Light"), [
            O("video.gi", "Luz rebotada (GI)", "Los colores se contagian: una pared roja le da un toque rojo al suelo.", 2),
            O("video.reflect", "Reflejos en el suelo (SSR)", "El suelo refleja lo que tiene encima, más cuanto más de lado se mira.", 1),
            O("video.bloom", "Resplandor", "Lámparas, ventanas y cielo brillan sobre lo que tienen alrededor.", 1),
        ]),
        (("Estilo", "Style"), [
            O("video.outline", "Contornos de dibujo animado", "Línea oscura alrededor de personajes y objetos, como en la serie."),
            O("video.dof", "Desenfoque del fondo", "Lo que queda muy por detrás del personaje se ve desenfocado, como en una cámara."),
            O("video.light_quality", "Calidad de la luz", "Más muestras, menos grano. Baja si la gráfica es floja.", 2),
        ]),
    ]),
    ("colour", "\ue771", ("Color", "Colour"), ("Original deja los colores del disco tal cual.", "Original leaves the disc's colours alone."), [
        (("Imagen", "Picture"), [
            O("video.brightness", "Brillo", "El de toda la imagen."),
            O("video.contrast", "Contraste", "La diferencia entre lo oscuro y lo claro."),
            O("video.saturation", "Saturación", "La fuerza de los colores. Al 0 % queda en blanco y negro."),
            O("video.gamma", "Gamma", "La claridad de los tonos medios: súbela si un nivel te parece oscuro."),
            O("video.temperature", "Temperatura", "Más fría (azul) o más cálida (naranja)."),
            O("video.sharpen", "Enfoque", "Bordes y texturas más marcados.", 1),
        ]),
        (("Ambiente", "Mood"), [
            O("video.screen", "Tipo de pantalla", "Líneas o un televisor de tubo. Luce más a pantalla completa y con mucha resolución interna."),
            O("video.vignette", "Esquinas oscuras", "Oscurece los bordes de la imagen."),
            O("video.grain", "Grano de película", "Grano fino en movimiento, como en el cine."),
        ]),
    ]),
    ("sound", "\ue767", ("Sonido", "Sound"), ("Volúmenes y voces.", "Volumes and voices."), [
        (("Volumen", "Volume"), [
            O("audio.volume", "General", "Todo el juego, vídeos incluidos."),
            O("audio.music", "Música", "La de fondo."),
            O("audio.sfx", "Efectos", "Golpes, pasos y ambiente."),
            O("audio.dialogue", "Voces", "Las del juego y sus escenas. Los vídeos solo siguen el general."),
        ]),
        (("Calidad", "Quality"), [
            O("audio.clean", "Sonido limpio", "Música y efectos más nítidos y sin distorsión cuando suena todo a la vez. Apagado: como en la PS1."),
        ]),
        (("Voces y efectos", "Voices and effects"), [
            O("audio.chatter", "Frases sueltas de los bebés", "Cada cuánto dicen algo mientras juegas. Las escenas no cambian.", None, REPTAR),
            O("audio.voice_restore", "Frases recuperadas", "Vuelven frases que están grabadas en el disco y el juego nunca usa.", None, REPTAR),
            O("audio.voice_hub", "Frases en la casa", "Tommy dice de vez en cuando una de sus frases sin usar. Necesita \"Frases recuperadas\".", None, REPTAR),
            O("audio.voice_golf", "Reacciones en el minigolf", "Los bebés comentan los hoyos buenos y los malos.", None, REPTAR),
            O("audio.bar_roar", "Sonido de la barrita Reptar", "Lo que suena al coger una.", None, REPTAR),
            O("audio.cine_music", "Música en las escenas", "Corregida: la del nivel se calla cuando la escena trae la suya.", None, REPTAR),
            O("audio.note_fade", "Notas sin chasquidos", "Las notas que el juego corta de golpe se apagan en unos milisegundos."),
        ]),
    ]),
    ("controls", "\ue7fc", ("Controles", "Controls"), ("Teclado, mando y cámara.", "Keyboard, pad and camera."), [
        (("Mando y cámara", "Pad and camera"), [
            O("input.analog_move", "Movimiento analógico", "La palanca izquierda mueve en cualquier dirección y, si la empujas poco, andas despacio.", None, REPTAR),
            O("input.rstick_camera", "Cámara con la palanca derecha", "También con J L I K. Con autocentrado vuelve sola detrás del personaje.", None, REPTAR),
            O("input.rstick_invert", "Cámara arriba y abajo", "Invertida: palanca arriba mira hacia abajo.", None, REPTAR),
            O("input.rcam_override", "Cámara libre en todos los niveles", "También donde el juego la deja fija, como en Touchdown Tommy.", None, REPTAR),
            O("input.first_person", "Primera persona", "Ves por los ojos del bebé y lanzas hacia donde miras.", None, REPTAR),
            O("input.fp_limbs", "Brazos y piernas en primera persona", "Al mirar hacia abajo.", None, REPTAR),
            O("input.player2", "Segundo jugador", "Con qué juega el segundo en los minijuegos para dos.", None, PARIS),
        ]),
    ]),
    ("game", "\ue7c1", ("Juego", "Game"), ("Comodidades, arreglos y contenido recuperado.", "Comforts, fixes and restored content."), [
        (("Comodidades", "Comforts"), [
            O("game.skip_intro", "Saltar los logos del principio", "Va directo al título.", 1, BOTH, True),
            O("game.skip_scenes", "Saltar escenas con", "El original solo acepta el triángulo.", None, REPTAR),
            O("game.slot", "Ranura de guardado rápido", "Donde guarda el guardado rápido. Dentro del juego: F6 pasa a la siguiente."),
            O("discord.enabled", "Estado en Discord", "Enseña el juego y el nivel en tu perfil, si Discord está abierto."),
            O("game.no_timers", "Sin límite de tiempo", "La cuenta atrás se para en los cinco niveles que la tienen.", None, REPTAR),
            O("game.golf_aim", "Velocidad al apuntar en el golf", "Lo rápido que gira la puntería. 100 % es como en la PlayStation.", None, REPTAR),
        ]),
        (("Contenido recuperado", "Restored content"), [
            O("game.hub_world", "Casa ampliada", "Se pueden visitar la sala de estar y el garaje, y la familia hace vida en la casa y el jardín.", None, REPTAR),
            O("game.seasonal", "Adornos de temporada", "Un árbol de Navidad con regalos en el salón.", None, REPTAR),
            O("game.egg_angelica", "Angelica en la caza de huevos", "Ella también busca, y gana quien coja más.", None, REPTAR),
            O("game.final_level", "Nivel final", "Mejorado: tras la última pieza sigues en el nivel, y la tele de la casa abre Reptar 2010.", None, REPTAR),
        ]),
        (("Arreglos", "Fixes"), [
            O("game.minor_fixes", "Arreglos menores", "Personajes que giran bien, sillón que no parpadea, barandilla sin huecos y más.", None, REPTAR),
            O("game.light_fixes", "Noche en \"Let There Be Light\"", "Con la luz cortada, cada cosa tiene su color de noche y el ventilador está quieto.", None, REPTAR),
            O("game.cookie_fixes", "Carrera de galletas", "El baño recupera sus texturas y muebles, y las galletas ya no flotan.", None, REPTAR),
            O("game.egg_fixes", "Caza de huevos", "Las bombillas del baño dejan de ser cuadrados verdes y se pueden coger los juguetes.", None, REPTAR),
            O("game.golf_fixes", "Minigolf", "Todos mueven la boca al hablar y se puede saltar por el campo.", None, REPTAR),
            O("game.wall_bonk", "Chocarse con las paredes", "Al andar contra una pared, el bebé se da un golpe.", None, REPTAR),
            O("game.shot_walk", "Andar después de disparar", "Corregido: la animación vuelve a su velocidad.", None, REPTAR),
            O("game.circus_jump", "Salto del circo", "Corregido: el salto larguísimo de Circus Angelicus se queda en ese nivel.", None, REPTAR),
        ]),
        (("Motor", "Engine"), [
            O("video.realtime_step", "Tiempo real", "El juego va a su velocidad aunque pases de 60 imágenes por segundo.", None, REPTAR),
            O("video.overclock", "Procesador de la consola", "Más rápido, menos tirones de los que ya tenía el original.", None, BOTH, True),
        ]),
    ]),
    ("textures", "\ueb9f", ("Texturas HD", "HD textures"), ("El pack de texturas de cada juego.", "Each game's texture pack."), [
        (("Para quien hace packs", "For pack makers"), [
            O("textures.dump", "Extraer texturas", "Guarda cada textura que dibuja el juego como PNG en textures_dump, junto al juego. Va más lento."),
        ]),
    ]),
]
# rows the engine's table has not, because only the other game shows them: (label, default, values, names, hint)
OWN = {("input", "player2"): ("Second player", 0, [0, 1, 2], ["2nd Xbox pad", "Keyboard", "Xbox pad"],
                              "What the second player uses in the minigames for two."),
       ("video", "smooth_motion"): ("Smooth motion", 1, [0, 1], ["Off", "On"],
                                    "The game draws 20 or 30 pictures a second; this adds the ones in between. Same speed, no delay.")}
ELSEWHERE = {("video", "widescreen"), ("video", "look")}    # shown as cards, at the top of their page

VALUES = {      # the engine's words -> Spanish
    "Off": "No", "On": "Sí", "Low": "Baja", "Medium": "Media", "High": "Alta", "Soft": "Suave", "Strong": "Fuerte",
    "Very strong": "Muy fuerte", "Near": "Cerca", "Far": "Lejos", "Waxed": "Encerado", "Mirror": "Espejo", "Thin": "Finos",
    "Thick": "Gruesos", "Sharp": "Nítido", "Smooth": "Suave", "Downsample": "Reducir", "Downsample + FXAA": "Reducir + FXAA",
    "Original": "Original", "Off + full colour": "No, a todo color", "Near only": "Solo cerca", "CPU": "Procesador",
    "GPU (D3D11)": "Gráfica", "Plain": "Normal", "Scanlines": "Líneas", "CRT": "Tubo", "Curved CRT": "Tubo curvo",
    "Neutral": "Neutra", "Less often": "Menos", "Rarely": "Pocas", "Chime + roar": "Campana y rugido",
    "Chime only": "Campana", "Fixed": "Corregido", "Triangle": "Triángulo", "Triangle, X, Start": "Triángulo, X, Start",
    "On, auto-center": "Autocentrada", "Normal": "Normal", "Inverted": "Invertida", "Short": "Corta", "Full": "Completa",
    "Hidden": "Ocultos", "Shown": "Visibles", "Default": "Original", "Enhanced": "Mejorado", "Uncorrected": "Sin corregir",
    "2nd Xbox pad": "2.º mando Xbox", "Keyboard": "Teclado", "Xbox pad": "Mando Xbox",
}
SPECIAL = {("video", "dof"): {"Low": "Poco", "Medium": "Medio", "High": "Mucho"},
           ("video", "bloom"): {"Low": "Poco", "Medium": "Medio", "High": "Mucho"},
           ("video", "sharpen"): {"Low": "Poco", "Medium": "Medio", "High": "Mucho"},
           ("video", "ao_range"): {"Medium": "Medio"}, ("audio", "chatter"): {"Off": "Ninguna"}}
KEYS = {"Up arrow": "Flecha arriba", "Down arrow": "Flecha abajo", "Left arrow": "Flecha izquierda",
        "Right arrow": "Flecha derecha", "Enter": "Intro", "Backspace": "Retroceso", "Space": "Espacio", "Shift": "Mayús",
        "Insert": "Insertar", "Delete": "Suprimir", "Home": "Inicio", "End": "Fin", "Page Up": "Re Pág",
        "Page Down": "Av Pág", "Caps Lock": "Bloq Mayús", "Pause": "Pausa", "D-pad Up": "Cruceta arriba",
        "D-pad Down": "Cruceta abajo", "D-pad Left": "Cruceta izquierda", "D-pad Right": "Cruceta derecha",
        "Up": "Arriba", "Down": "Abajo", "Left": "Izquierda", "Right": "Derecha", "Cross": "Equis", "Circle": "Círculo",
        "Square": "Cuadrado", "Triangle": "Triángulo"}

# ---- shown as cards --------------------------------------------------------------------------------------------------
SHAPES = [      # widescreen: value, name, width : height (0: the screen's), what it gives
    (0, ("4:3", "4:3"), 4 / 3, ("Como en la tele de entonces.", "As on the TV back then.")),
    (1, ("16:9", "16:9"), 16 / 9, ("Se ve más escenario a los lados, sin estirar nada.", "More of the scene at the sides, nothing stretched.")),
    (3, ("21:9", "21:9"), 21 / 9, ("Aún más escenario, para monitores ultra panorámicos.", "Even more of the scene, for ultrawide monitors.")),
    (2, ("Mi pantalla", "My screen"), 0, ("Toma la forma de tu pantalla, hasta 21:9.", "Takes your screen's shape, up to 21:9.")),
]
LOOKS = [("Original", "Original"), ("Vivo", "Vivid"), ("Cine", "Cinema"), ("Suave", "Soft"), ("Noche", "Night"),
         ("Blanco y negro", "Black and white"), ("Cinta vieja", "Old tape")]

# ---- several settings at once: (key, name, what it gives, values), all in [video] ----------------------------------------
NO_LIGHT = dict(ao=0, gi=0, shadows=0, reflect=0, bloom=0, outline=0, dof=0)
LIGHTS = [
    ("none", ("Apagada", "Off"), ("Como en el disco", "As on the disc"), NO_LIGHT),
    ("natural", ("Natural", "Natural"), ("Sombras suaves", "Soft shadows"),
     dict(NO_LIGHT, ao=1, gi=1, shadows=1, ao_range=1, light_quality=1)),
    ("rich", ("Bonita", "Rich"), ("Con reflejos y brillo", "Reflections and glow"),
     dict(NO_LIGHT, ao=2, gi=2, shadows=1, reflect=1, bloom=1, ao_range=1, light_quality=1)),
    ("ultra", ("Ultimate", "Ultimate"), ("Todo al máximo", "All of it"),
     dict(NO_LIGHT, ao=3, gi=3, shadows=2, reflect=2, bloom=2, dof=1, ao_range=2, light_quality=2)),
    ("cartoon", ("Dibujo", "Cartoon"), ("Como en la serie", "Like the series"),
     dict(NO_LIGHT, ao=1, gi=1, shadows=1, outline=2, ao_range=1, light_quality=1)),
]
LIGHT = {k: v for k, _, _, v in LIGHTS}
QUALITY = [
    ("console", ("Consola", "Console"), ("Los píxeles de siempre", "The pixels of old"),
     dict(LIGHT["none"], internal=1, aa=0, msaa=1, aniso=1, dither=1, sharpen=0)),
    ("good", ("Ligera", "Light"), ("1080p, sombras suaves", "1080p, soft shadows"),
     dict(LIGHT["natural"], internal=4, aa=1, msaa=1, aniso=16, dither=2, sharpen=0)),
    ("best", ("Recomendada", "Recommended"), ("1440p, luz bonita", "1440p, rich light"),
     dict(LIGHT["rich"], internal=6, aa=1, msaa=2, aniso=16, dither=2, sharpen=1)),
    ("ultimate", ("Ultimate", "Ultimate"), ("4K, todo al máximo", "4K, all of it"),
     dict(LIGHT["ultra"], internal=9, aa=1, msaa=4, aniso=16, dither=2, sharpen=1)),
]


def every():
    return [o for page in PAGES for _, options in page[4] for o in options]


def missing(settings):
    """rows of the engine's table that no page shows"""
    here = {o.key for o in every()} | ELSEWHERE
    return [".".join(r[2:4]) for r in settings if (r[2], r[3]) not in here]
