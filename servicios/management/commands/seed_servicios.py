from django.core.management.base import BaseCommand

from servicios.models import ServicioAPI

# Datos de ejemplo basados en servicios reales usados por SpiderFoot y otros.
# Cada entrada describe la petición completa: método, endpoint, autenticación y
# el mapa de `inputs` (cómo consultar cada tipo de dato). El endpoint puede
# llevar {input} para incrustar el valor en la ruta.
SERVICIOS = [
    {
        'nombre': 'Shodan',
        'descripcion': 'Motor de búsqueda de dispositivos y servicios expuestos en Internet.',
        'url_base': 'https://api.shodan.io',
        'url_documentacion': 'https://developer.shodan.io/api',
        'metodo_http': ServicioAPI.MetodoHTTP.GET,
        'formato_body': ServicioAPI.FormatoBody.NINGUNO,
        'metodo_auth': ServicioAPI.MetodoAuth.QUERY_PARAM,
        'nombre_parametro_auth': 'key',
        'categoria': ServicioAPI.Categoria.IP,
        'descripcion_output': 'Puertos abiertos, banners, servicios y geolocalización de una IP.',
        'inputs': [
            {
                'tipo': 'ip',
                'endpoint': '/shodan/host/{input}',
                'ubicacion_valor': 'path',
                'nombre_parametro': '',
                'parametros_extra': [],
            },
        ],
    },
    {
        'nombre': 'VirusTotal',
        'descripcion': 'Análisis de ficheros, URLs, dominios e IPs frente a decenas de motores.',
        'url_base': 'https://www.virustotal.com/api/v3',
        'url_documentacion': 'https://docs.virustotal.com/reference/overview',
        'metodo_http': ServicioAPI.MetodoHTTP.GET,
        'formato_body': ServicioAPI.FormatoBody.NINGUNO,
        'metodo_auth': ServicioAPI.MetodoAuth.HEADER,
        'nombre_parametro_auth': 'x-apikey',
        'categoria': ServicioAPI.Categoria.MALWARE,
        'descripcion_output': 'Veredictos de reputación y detecciones de malware.',
        # VirusTotal v3 usa un endpoint distinto por tipo de indicador.
        'inputs': [
            {'tipo': 'ip', 'endpoint': '/ip_addresses/{input}', 'ubicacion_valor': 'path',
             'nombre_parametro': '', 'parametros_extra': []},
            {'tipo': 'dominio', 'endpoint': '/domains/{input}', 'ubicacion_valor': 'path',
             'nombre_parametro': '', 'parametros_extra': []},
            {'tipo': 'hash', 'endpoint': '/files/{input}', 'ubicacion_valor': 'path',
             'nombre_parametro': '', 'parametros_extra': []},
        ],
    },
    {
        'nombre': 'Hunter.io',
        'descripcion': 'Búsqueda de direcciones de correo asociadas a un dominio.',
        'url_base': 'https://api.hunter.io/v2',
        'url_documentacion': 'https://hunter.io/api-documentation/v2',
        'metodo_http': ServicioAPI.MetodoHTTP.GET,
        'formato_body': ServicioAPI.FormatoBody.NINGUNO,
        'metodo_auth': ServicioAPI.MetodoAuth.QUERY_PARAM,
        'nombre_parametro_auth': 'api_key',
        'categoria': ServicioAPI.Categoria.EMAIL,
        'descripcion_output': 'Correos, patrones de email y grado de confianza.',
        'inputs': [
            {'tipo': 'dominio', 'endpoint': '/domain-search', 'ubicacion_valor': 'query',
             'nombre_parametro': 'domain', 'parametros_extra': []},
            {'tipo': 'email', 'endpoint': '/email-verifier', 'ubicacion_valor': 'query',
             'nombre_parametro': 'email', 'parametros_extra': []},
        ],
    },
    {
        'nombre': 'AlienVault OTX',
        'descripcion': 'Plataforma de inteligencia de amenazas abierta.',
        'url_base': 'https://otx.alienvault.com/api/v1',
        'url_documentacion': 'https://otx.alienvault.com/api',
        'metodo_http': ServicioAPI.MetodoHTTP.GET,
        'formato_body': ServicioAPI.FormatoBody.NINGUNO,
        'metodo_auth': ServicioAPI.MetodoAuth.HEADER,
        'nombre_parametro_auth': 'X-OTX-API-KEY',
        'categoria': ServicioAPI.Categoria.IP,
        'descripcion_output': 'Indicadores de compromiso (IOCs) relacionados.',
        'inputs': [
            {'tipo': 'ip', 'endpoint': '/indicators/IPv4/{input}/general', 'ubicacion_valor': 'path',
             'nombre_parametro': '', 'parametros_extra': []},
            {'tipo': 'dominio', 'endpoint': '/indicators/domain/{input}/general', 'ubicacion_valor': 'path',
             'nombre_parametro': '', 'parametros_extra': []},
            {'tipo': 'hash', 'endpoint': '/indicators/file/{input}/general', 'ubicacion_valor': 'path',
             'nombre_parametro': '', 'parametros_extra': []},
        ],
    },
    {
        'nombre': 'IPinfo.io',
        'descripcion': 'Geolocalización y datos de red de direcciones IP.',
        'url_base': 'https://ipinfo.io',
        'url_documentacion': 'https://ipinfo.io/developers',
        'metodo_http': ServicioAPI.MetodoHTTP.GET,
        'formato_body': ServicioAPI.FormatoBody.NINGUNO,
        'metodo_auth': ServicioAPI.MetodoAuth.BEARER,
        'nombre_parametro_auth': 'Authorization',
        'categoria': ServicioAPI.Categoria.IP,
        'descripcion_output': 'País, ciudad, organización y ASN de una IP.',
        'inputs': [
            {'tipo': 'ip', 'endpoint': '/{input}', 'ubicacion_valor': 'path',
             'nombre_parametro': '', 'parametros_extra': []},
        ],
    },
    {
        'nombre': 'Leak-Lookup',
        'descripcion': 'Búsqueda de credenciales y datos filtrados en brechas conocidas.',
        'url_base': 'https://leak-lookup.com',
        'url_documentacion': 'https://leak-lookup.com/docs/search',
        # Caso POST con cuerpo x-www-form-urlencoded y la key como parámetro del
        # cuerpo. El campo `type` es un discriminador: cambia según el input.
        'metodo_http': ServicioAPI.MetodoHTTP.POST,
        'formato_body': ServicioAPI.FormatoBody.FORM,
        'endpoint': '/api/search',
        'metodo_auth': ServicioAPI.MetodoAuth.BODY_PARAM,
        'nombre_parametro_auth': 'key',
        'categoria': ServicioAPI.Categoria.PERSONA,
        'descripcion_output': 'Brechas en las que aparece el dato y campos filtrados.',
        'inputs': [
            {'tipo': 'usuario', 'endpoint': '', 'ubicacion_valor': 'body',
             'nombre_parametro': 'query',
             'parametros_extra': [{'nombre': 'type', 'ubicacion': 'body', 'valor': 'username'}]},
            {'tipo': 'email', 'endpoint': '', 'ubicacion_valor': 'body',
             'nombre_parametro': 'query',
             'parametros_extra': [{'nombre': 'type', 'ubicacion': 'body', 'valor': 'email_address'}]},
            {'tipo': 'dominio', 'endpoint': '', 'ubicacion_valor': 'body',
             'nombre_parametro': 'query',
             'parametros_extra': [{'nombre': 'type', 'ubicacion': 'body', 'valor': 'domain'}]},
            {'tipo': 'ip', 'endpoint': '', 'ubicacion_valor': 'body',
             'nombre_parametro': 'query',
             'parametros_extra': [{'nombre': 'type', 'ubicacion': 'body', 'valor': 'ipaddress'}]},
        ],
    },
]


class Command(BaseCommand):
    help = 'Carga/actualiza servicios OSINT de ejemplo (idempotente).'

    def handle(self, *args, **options):
        creados = 0
        actualizados = 0
        for datos in SERVICIOS:
            _, created = ServicioAPI.objects.update_or_create(
                nombre=datos['nombre'], defaults=datos
            )
            if created:
                creados += 1
            else:
                actualizados += 1
        self.stdout.write(
            self.style.SUCCESS(
                f'Seed completado: {creados} creados, {actualizados} actualizados.'
            )
        )
