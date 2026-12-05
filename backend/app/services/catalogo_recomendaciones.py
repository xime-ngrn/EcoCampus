"""Catálogo base de buenas prácticas (RF19), precargado con `flask precargar-recomendaciones`.

`rubro`: agua | electricidad | papel | residuos
`categoria`: (solo residuos) categoría del PIECC-IPN a la que se liga, si existe en el catálogo
`criterio`: ALTO | MEDIO | BAJO → impacto esperado; desempata dentro del mismo rubro
"""

# fmt: off
RECOMENDACIONES = [
    # ---------------- Agua ----------------
    {"rubro": "agua", "criterio": "ALTO", "titulo": "Detectar y reparar fugas",
     "descripcion": "Revisar mensualmente sanitarios, llaves y tuberías. Cerrar todas las llaves y comparar dos lecturas del medidor con 1 h de diferencia: si avanza, hay una fuga. Una llave que gotea puede desperdiciar más de 30 L al día."},
    {"rubro": "agua", "criterio": "ALTO", "titulo": "Instalar dispositivos ahorradores",
     "descripcion": "Sustituir llaves por modelos con aireador o cierre automático, y usar sanitarios y mingitorios de bajo consumo o secos en los sanitarios de mayor afluencia."},
    {"rubro": "agua", "criterio": "MEDIO", "titulo": "Captar agua de lluvia",
     "descripcion": "Aprovechar las azoteas de los edificios para captar agua pluvial y usarla en riego de áreas verdes y limpieza de patios."},
    {"rubro": "agua", "criterio": "MEDIO", "titulo": "Riego eficiente de áreas verdes",
     "descripcion": "Regar temprano por la mañana o al anochecer, usar riego por goteo y preferir plantas nativas que requieren menos agua."},
    {"rubro": "agua", "criterio": "BAJO", "titulo": "Campaña de uso responsable del agua",
     "descripcion": "Colocar señalización en sanitarios y bebederos, y difundir el consumo por persona del plantel para sensibilizar a la comunidad."},

    # ---------------- Electricidad ----------------
    {"rubro": "electricidad", "criterio": "ALTO", "titulo": "Apagar equipos fuera de horario",
     "descripcion": "Configurar el apagado automático de computadoras de laboratorio y proyectores al terminar la jornada, y desconectar equipos en periodos vacacionales para eliminar el consumo en espera."},
    {"rubro": "electricidad", "criterio": "ALTO", "titulo": "Migrar a iluminación LED",
     "descripcion": "Sustituir luminarias fluorescentes por LED (consumen entre 40 y 60 % menos) empezando por las áreas con más horas de uso, como pasillos, biblioteca y laboratorios."},
    {"rubro": "electricidad", "criterio": "ALTO", "titulo": "Optimizar aire acondicionado",
     "descripcion": "Fijar el termostato en 24-25 °C, mantener puertas y ventanas cerradas mientras opera y dar mantenimiento preventivo a filtros y equipos."},
    {"rubro": "electricidad", "criterio": "MEDIO", "titulo": "Sensores de presencia",
     "descripcion": "Instalar sensores de ocupación en sanitarios, pasillos y salones para que la iluminación se apague cuando no hay personas."},
    {"rubro": "electricidad", "criterio": "MEDIO", "titulo": "Aprovechar la luz natural",
     "descripcion": "Abrir persianas y reorganizar espacios de trabajo cerca de ventanas; apagar las luminarias de la fila junto a la ventana en horas de buena iluminación."},
    {"rubro": "electricidad", "criterio": "BAJO", "titulo": "Criterios de eficiencia en compras",
     "descripcion": "Exigir etiqueta de eficiencia energética (FIDE / Energy Star) al adquirir computadoras, monitores, refrigeradores y equipos de aire acondicionado."},

    # ---------------- Papel ----------------
    {"rubro": "papel", "criterio": "ALTO", "titulo": "Trámites y documentos digitales",
     "descripcion": "Priorizar firma electrónica, oficios digitales y formularios en línea en control escolar y áreas administrativas para reducir impresiones."},
    {"rubro": "papel", "criterio": "ALTO", "titulo": "Impresión a doble cara por defecto",
     "descripcion": "Configurar todas las impresoras y multifuncionales en dúplex y escala de grises como opción predeterminada."},
    {"rubro": "papel", "criterio": "MEDIO", "titulo": "Control de impresiones por usuario",
     "descripcion": "Usar impresión con liberación por credencial o PIN para evitar trabajos olvidados en bandeja y medir el consumo por área."},
    {"rubro": "papel", "criterio": "MEDIO", "titulo": "Papel reciclado o certificado",
     "descripcion": "Comprar papel con contenido reciclado o certificación FSC y reutilizar hojas impresas por una cara como borrador."},
    {"rubro": "papel", "criterio": "BAJO", "titulo": "Entregas académicas en línea",
     "descripcion": "Promover entre docentes la recepción de tareas, prácticas y reportes por plataformas digitales en lugar de impresos."},

    # ---------------- Residuos ----------------
    {"rubro": "residuos", "categoria": "ORGANICO", "criterio": "ALTO", "titulo": "Compostaje de residuos orgánicos",
     "descripcion": "Separar los orgánicos de cafeterías y áreas verdes y enviarlos a una composta del plantel; el composto puede usarse en jardinería. Aumenta directamente el % valorizado (Meta 1 PIECC-IPN)."},
    {"rubro": "residuos", "categoria": "RECICLABLE", "criterio": "ALTO", "titulo": "Separación en origen con contenedores rotulados",
     "descripcion": "Colocar estaciones con contenedores diferenciados (orgánicos, reciclables, no reciclables) con señalización clara en pasillos y cafeterías."},
    {"rubro": "residuos", "categoria": "RECICLABLE", "criterio": "ALTO", "titulo": "Convenios con centros de acopio",
     "descripcion": "Establecer convenios con recicladores autorizados para PET, cartón, papel y aluminio, y registrar los kilos entregados como evidencia del destino."},
    {"rubro": "residuos", "categoria": "NO_RECICLABLE", "criterio": "MEDIO", "titulo": "Reducir desechables de un solo uso",
     "descripcion": "Promover termos y recipientes reutilizables, instalar bebederos y acordar con las cafeterías la eliminación de unicel y popotes."},
    {"rubro": "residuos", "categoria": "MANEJO_ESPECIAL", "criterio": "MEDIO", "titulo": "Acopio de residuos electrónicos",
     "descripcion": "Organizar jornadas periódicas de acopio de RAEE (equipo de cómputo, cables, periféricos) y entregarlos a empresas autorizadas para su manejo."},
    {"rubro": "residuos", "categoria": "PELIGROSO", "criterio": "MEDIO", "titulo": "Manejo adecuado de residuos peligrosos",
     "descripcion": "Almacenar pilas, lámparas fluorescentes, tóneres y reactivos en un almacén temporal identificado y entregarlos a un gestor autorizado por SEMARNAT."},
    {"rubro": "residuos", "criterio": "BAJO", "titulo": "Campaña Cero Residuos",
     "descripcion": "Difundir los resultados del % valorizado del plantel y capacitar a personal de limpieza y comunidad estudiantil en separación correcta."},
]
# fmt: on
