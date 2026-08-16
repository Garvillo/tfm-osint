from django.conf import settings
from django.db import models


class ServicioAPI(models.Model):
    """Servicio OSINT de terceros y su configuración de acceso vía API.

    Cada registro no solo guarda las credenciales: describe *cómo se construye
    la petición* a la fuente, de forma que un único cliente genérico (Fase 2)
    pueda consultarla sin escribir código por servicio. Los ejes que varían de
    una API a otra están modelados explícitamente:

    - `metodo_http` + `endpoint`  → verbo y ruta.
    - `formato_body`              → cómo se serializa el cuerpo (form / json).
    - `metodo_auth` + `nombre_parametro_auth` → dónde viaja la API key.
    - `parametros_fijos`          → constantes que siempre se envían.
    - `inputs`                    → por cada tipo de input aceptado, cómo se
      manda el valor de búsqueda y qué parámetros extra hay que fijar. Este es
      el mapa que permite enrutar una búsqueda: el usuario marca un tipo de
      input y cada API sabe con qué parámetro concreto consultarlo.
    """

    class MetodoHTTP(models.TextChoices):
        GET = 'GET', 'GET'
        POST = 'POST', 'POST'
        PUT = 'PUT', 'PUT'

    class FormatoBody(models.TextChoices):
        NINGUNO = 'ninguno', 'Sin cuerpo (todo en la URL)'
        FORM = 'form', 'Formulario (x-www-form-urlencoded)'
        JSON = 'json', 'JSON'

    class MetodoAuth(models.TextChoices):
        QUERY_PARAM = 'query_param', 'Parámetro en la URL'
        HEADER = 'header', 'Cabecera HTTP'
        BEARER = 'bearer', 'Bearer token (cabecera Authorization)'
        BODY_PARAM = 'body_param', 'Parámetro dentro del cuerpo'
        BASIC = 'basic', 'HTTP Basic (usuario:contraseña en api_key)'
        NINGUNO = 'ninguno', 'Sin autenticación'

    class Categoria(models.TextChoices):
        IP = 'ip', 'Reputación / info de IP'
        DNS = 'dns', 'DNS / dominios'
        EMAIL = 'email', 'Correo electrónico'
        MALWARE = 'malware', 'Malware / hashes'
        PERSONA = 'persona', 'Personas / identidades'
        EMPRESA = 'empresa', 'Empresas'
        OTRO = 'otro', 'Otro'

    class Ubicacion(models.TextChoices):
        QUERY = 'query', 'Parámetro en la URL (query string)'
        HEADER = 'header', 'Cabecera HTTP'
        BODY = 'body', 'Campo del cuerpo'
        PATH = 'path', 'En la ruta (sustituye {input})'

    # Tipos de input que una fuente OSINT sabe consultar. La etiqueta de cada
    # tipo es la que verá el usuario al filtrar búsquedas en la Fase 2.
    TIPOS_INPUT = [
        ('ip', 'Dirección IP'),
        ('dominio', 'Dominio'),
        ('email', 'Email'),
        ('hash', 'Hash de fichero'),
        ('usuario', 'Nombre de usuario'),
        ('telefono', 'Teléfono'),
        ('url', 'URL'),
    ]

    # --- Identificación y documentación ---
    nombre = models.CharField(max_length=120, unique=True)
    descripcion = models.TextField(blank=True)
    url_base = models.URLField('URL base de la API')
    # Ruta que se añade a `url_base` (p.ej. '/api/search'). Puede contener el
    # marcador {input} para incrustar el valor de búsqueda en la propia ruta.
    endpoint = models.CharField(
        'Ruta / endpoint', max_length=255, blank=True,
        help_text="Se añade a la URL base. Usa {input} para incrustar el valor.",
    )
    url_documentacion = models.URLField('URL de documentación', blank=True)
    web_proveedor = models.URLField('Web del proveedor', blank=True)

    # --- Cómo se construye la petición ---
    metodo_http = models.CharField(
        max_length=10, choices=MetodoHTTP.choices, default=MetodoHTTP.GET
    )
    formato_body = models.CharField(
        max_length=10, choices=FormatoBody.choices, default=FormatoBody.NINGUNO
    )
    # Tiempo máximo de espera de la respuesta (algunas fuentes son lentas).
    timeout = models.PositiveIntegerField('Timeout (segundos)', default=25)

    # --- Autenticación (la API key) ---
    api_key = models.CharField(max_length=255, blank=True)
    metodo_auth = models.CharField(
        max_length=20, choices=MetodoAuth.choices, default=MetodoAuth.QUERY_PARAM
    )
    # Nombre del parámetro/cabecera donde viaja la key (p.ej. 'key', 'x-apikey').
    nombre_parametro_auth = models.CharField(max_length=60, blank=True)

    # --- Parámetros fijos: constantes que siempre acompañan a la petición ---
    # Lista de objetos {"nombre", "ubicacion" (query/header/body), "valor"}.
    parametros_fijos = models.JSONField(default=list, blank=True)

    # --- Mapa de inputs aceptados (corazón del enrutado de la Fase 2) ---
    # Lista de objetos, uno por tipo de input soportado:
    #   {
    #     "tipo": "ip",                       # clave de TIPOS_INPUT
    #     "endpoint": "/shodan/host/{input}", # opcional; sobrescribe el endpoint
    #     "ubicacion_valor": "path",          # dónde va el valor: path/query/body
    #     "nombre_parametro": "query",        # nombre del parámetro (si query/body)
    #     "parametros_extra": [               # constantes propias de este input
    #        {"nombre": "type", "ubicacion": "body", "valor": "ipaddress"}
    #     ]
    #   }
    inputs = models.JSONField(default=list, blank=True)

    # Lista plana de tipos aceptados, derivada de `inputs`. Se rellena sola en
    # save(); sirve para pintar la tabla y para filtrar rápido por input.
    tipos_input = models.JSONField(default=list, blank=True, editable=False)

    # --- Metadatos ---
    categoria = models.CharField(
        max_length=20, choices=Categoria.choices, default=Categoria.OTRO
    )
    descripcion_output = models.TextField('Qué devuelve la API', blank=True)
    # Documentación para el analista: cuándo conviene usar esta fuente.
    notas_uso = models.TextField('Cuándo usarla / casos de uso', blank=True)
    activo = models.BooleanField(default=True)

    # --- Resultado del último test (lo rellena la acción "probar") ---
    ultimo_test = models.DateTimeField('Último test', null=True, blank=True)
    # None = nunca probado; True/False = si la última prueba respondió bien.
    ultimo_test_ok = models.BooleanField(null=True, blank=True)
    ultimo_test_status = models.PositiveIntegerField(null=True, blank=True)
    ultimo_test_detalle = models.CharField(max_length=300, blank=True)

    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Servicio API'
        verbose_name_plural = 'Servicios API'
        ordering = ['nombre']

    def save(self, *args, **kwargs):
        # `tipos_input` es siempre derivado de `inputs`: única fuente de verdad.
        self.tipos_input = [
            i['tipo'] for i in (self.inputs or []) if isinstance(i, dict) and i.get('tipo')
        ]
        # update_or_create pasa update_fields solo con las columnas cambiadas;
        # si no incluimos el derivado, el UPDATE lo dejaría obsoleto.
        update_fields = kwargs.get('update_fields')
        if update_fields is not None:
            kwargs['update_fields'] = set(update_fields) | {'tipos_input'}
        super().save(*args, **kwargs)

    @property
    def test_fallido(self):
        """True si la última prueba falló. Un servicio así no puede activarse."""
        return self.ultimo_test_ok is False

    def descriptor_para_input(self, tipo):
        """Devuelve el descriptor de `inputs` para un tipo dado, o None.

        Puente para la Fase 2: dado el tipo de input que el usuario quiere
        buscar, localiza cómo debe consultarlo esta API en concreto.
        """
        for i in self.inputs or []:
            if isinstance(i, dict) and i.get('tipo') == tipo:
                return i
        return None

    def __str__(self):
        return self.nombre


class Busqueda(models.Model):
    """Histórico de búsquedas OSINT realizadas.

    Guarda quién buscó, cuándo, qué dato y de qué tipo, y el propio informe
    HTML generado (el mismo que se muestra y se exporta) para poder recuperarlo
    después sin volver a consultar las APIs.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='busquedas',
    )
    fecha = models.DateTimeField(auto_now_add=True)
    tipo = models.CharField(max_length=20)
    valor = models.CharField(max_length=500)
    n_ok = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    html = models.TextField()

    class Meta:
        verbose_name = 'Búsqueda'
        verbose_name_plural = 'Histórico de búsquedas'
        ordering = ['-fecha']

    def __str__(self):
        return f'{self.valor} ({self.tipo})'
