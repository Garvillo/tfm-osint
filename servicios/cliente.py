"""Cliente genérico para consultar cualquier ServicioAPI a partir de su
descriptor. Dada una fuente, un tipo de input y un valor, construye la petición
HTTP (método, ruta, autenticación, cuerpo y parámetros) y la ejecuta.

Es el núcleo que reutilizará la Fase 2 para enrutar búsquedas; aquí se estrena
como motor del botón "Probar" de cada API.
"""

import time
from urllib.parse import quote

import requests

# Algunas APIs tras un WAF (p.ej. AlienVault OTX) retienen o bloquean las
# peticiones con el User-Agent por defecto de `requests`, provocando cuelgues.
# Enviamos uno "de navegador"; cualquier cabecera configurada lo sobrescribe.
CABECERAS_POR_DEFECTO = {
    'User-Agent': (
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 '
        '(KHTML, like Gecko) Chrome/124.0 Safari/537.36'
    ),
    'Accept': 'application/json, */*',
}


class ErrorPeticion(Exception):
    """La petición no puede construirse (p.ej. la API no acepta ese input)."""


def construir_peticion(servicio, tipo, valor):
    """Traduce (servicio, tipo, valor) en los ingredientes de una petición HTTP.

    Devuelve un dict con: metodo, url, params (query), headers, body y
    formato_body. No realiza ninguna llamada de red.
    """
    descriptor = servicio.descriptor_para_input(tipo)
    if descriptor is None:
        raise ErrorPeticion(
            f'La API "{servicio.nombre}" no acepta inputs de tipo "{tipo}".'
        )

    params, headers, body = {}, {}, {}
    auth = None  # tupla (usuario, contraseña) para HTTP Basic

    def colocar(ubicacion, nombre, val):
        if not nombre:
            return
        if ubicacion == 'query':
            params[nombre] = val
        elif ubicacion == 'header':
            headers[nombre] = val
        elif ubicacion == 'body':
            body[nombre] = val

    # 1) Ruta: la propia del input o la general del servicio. {input} se
    #    sustituye por el valor (codificado) esté donde esté.
    endpoint = descriptor.get('endpoint') or servicio.endpoint or ''
    endpoint = endpoint.replace('{input}', quote(str(valor), safe=''))

    # 2) Valor de búsqueda cuando no viaja en la ruta.
    ubicacion_valor = descriptor.get('ubicacion_valor')
    if ubicacion_valor in ('query', 'body'):
        colocar(ubicacion_valor, descriptor.get('nombre_parametro'), valor)

    url = servicio.url_base.rstrip('/')
    if endpoint:
        url = url + '/' + endpoint.lstrip('/')

    # 3) Autenticación (la API key).
    key = servicio.api_key
    nombre_auth = servicio.nombre_parametro_auth
    metodo_auth = servicio.metodo_auth
    if metodo_auth == 'query_param':
        colocar('query', nombre_auth, key)
    elif metodo_auth == 'header':
        colocar('header', nombre_auth, key)
    elif metodo_auth == 'bearer':
        headers['Authorization'] = f'Bearer {key}'
    elif metodo_auth == 'body_param':
        colocar('body', nombre_auth, key)
    elif metodo_auth == 'basic':
        # api_key guarda "usuario:contraseña"; requests lo codifica en Base64.
        usuario, _, contrasena = key.partition(':')
        auth = (usuario, contrasena)
    # 'ninguno': sin autenticación.

    # 4) Parámetros fijos del servicio.
    for p in servicio.parametros_fijos or []:
        colocar(p.get('ubicacion'), p.get('nombre'), p.get('valor'))

    # 5) Parámetros extra propios de este input (p.ej. type=username).
    for p in descriptor.get('parametros_extra') or []:
        colocar(p.get('ubicacion'), p.get('nombre'), p.get('valor'))

    return {
        'metodo': (servicio.metodo_http or 'GET').upper(),
        'url': url,
        'params': params,
        'headers': headers,
        'body': body,
        'auth': auth,
        'formato_body': servicio.formato_body,
    }


def _enmascarar(receta, api_key):
    """Copia la receta ocultando la API key para mostrarla sin filtrarla."""
    def limpiar(d):
        return {
            k: ('••••••' if api_key and v == api_key else v) for k, v in d.items()
        }

    headers = limpiar(receta['headers'])
    if api_key and headers.get('Authorization', '').endswith(api_key):
        headers['Authorization'] = 'Bearer ••••••'
    preview = {
        'metodo': receta['metodo'],
        'url': receta['url'],
        'params': limpiar(receta['params']),
        'headers': headers,
        'body': limpiar(receta['body']),
        'formato_body': receta['formato_body'],
    }
    if receta.get('auth'):
        # Muestra el usuario pero oculta la contraseña.
        preview['auth'] = f'Basic {receta["auth"][0]}:••••••'
    return preview


def ejecutar(servicio, tipo, valor, timeout=25):
    """Construye y lanza la petición. Devuelve un dict apto para el frontend.

    Nunca lanza por errores de red o respuestas HTTP de error: los captura y los
    reporta en el resultado (`ok=False`). Solo `ErrorPeticion` sube al llamante.
    """
    receta = construir_peticion(servicio, tipo, valor)
    peticion = _enmascarar(receta, servicio.api_key)

    kwargs = {'timeout': timeout}
    if receta['params']:
        kwargs['params'] = receta['params']
    if receta.get('auth'):
        kwargs['auth'] = receta['auth']
    # Cabeceras por defecto + las configuradas (estas ganan si coinciden).
    kwargs['headers'] = {**CABECERAS_POR_DEFECTO, **receta['headers']}
    # El cuerpo solo se envía en métodos que lo admiten.
    if receta['metodo'] in ('POST', 'PUT', 'PATCH') and receta['body']:
        if receta['formato_body'] == 'json':
            kwargs['json'] = receta['body']
        elif receta['formato_body'] == 'form':
            kwargs['data'] = receta['body']

    inicio = time.monotonic()
    try:
        resp = requests.request(receta['metodo'], receta['url'], **kwargs)
    except requests.RequestException as exc:
        return {
            'ok': False,
            'peticion': peticion,
            'error': f'{type(exc).__name__}: {exc}',
            'duracion_ms': round((time.monotonic() - inicio) * 1000),
        }

    duracion_ms = round((time.monotonic() - inicio) * 1000)
    try:
        cuerpo = resp.json()
        cuerpo_json = True
    except ValueError:
        cuerpo = resp.text[:5000]
        cuerpo_json = False

    return {
        'ok': resp.ok,
        'status_code': resp.status_code,
        'peticion': peticion,
        'respuesta': cuerpo,
        'respuesta_es_json': cuerpo_json,
        'content_type': resp.headers.get('Content-Type', ''),
        'duracion_ms': duracion_ms,
    }
