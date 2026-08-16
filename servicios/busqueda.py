"""Motor de búsqueda OSINT (Fase 2).

Dado un valor de entrada:
  1. Detecta su tipo (ip, dominio, email, hash, teléfono, url, usuario).
  2. Lanza EN PARALELO todas las APIs activas que aceptan ese tipo, reutilizando
     el cliente genérico (`cliente.ejecutar`).
  3. Extrae lo más relevante de cada respuesta para el informe resumido.
"""

import json
import re
from concurrent.futures import ThreadPoolExecutor

from .cliente import ErrorPeticion, ejecutar
from .models import ServicioAPI

# Etiquetas legibles de cada tipo (para el informe).
ETIQUETAS_TIPO = dict(ServicioAPI.TIPOS_INPUT)


def detectar_tipo(valor):
    """Deduce el tipo de input a partir del propio valor."""
    v = (valor or '').strip()
    if re.match(r'^https?://', v, re.I):
        return 'url'
    if re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', v):
        return 'email'
    if re.match(r'^\d{1,3}(\.\d{1,3}){3}$', v):
        return 'ip'
    if re.match(r'^[a-fA-F0-9]{32}$|^[a-fA-F0-9]{40}$|^[a-fA-F0-9]{64}$', v):
        return 'hash'
    if re.match(r'^\+?\d[\d\s\-]{6,}\d$', v):
        return 'telefono'
    if re.match(r'^([a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}$', v):
        return 'dominio'
    return 'usuario'


def servicios_para(tipo):
    """Servicios ACTIVOS que aceptan ese tipo de input."""
    return [
        s for s in ServicioAPI.objects.filter(activo=True)
        if tipo in (s.tipos_input or [])
    ]


def buscar(tipo, valor, max_workers=8):
    """Consulta en paralelo todas las fuentes activas del tipo dado."""
    servicios = servicios_para(tipo)
    if not servicios:
        return []

    def _run(servicio):
        try:
            resultado = ejecutar(servicio, tipo, valor, timeout=servicio.timeout)
        except ErrorPeticion as exc:
            resultado = {'ok': False, 'error': str(exc)}
        except Exception as exc:  # pragma: no cover - salvaguarda por hilo
            resultado = {'ok': False, 'error': f'{type(exc).__name__}: {exc}'}
        return {'servicio': servicio, 'resultado': resultado}

    with ThreadPoolExecutor(max_workers=min(max_workers, len(servicios))) as pool:
        return list(pool.map(_run, servicios))


def _corta(valor, limite=140):
    texto = str(valor)
    return texto if len(texto) <= limite else texto[:limite - 1] + '…'


def _aplanar(obj, prefijo='', profundidad=2, salida=None):
    """Aplana un JSON a pares (clave, valor) escalares, hasta cierta profundidad."""
    if salida is None:
        salida = []
    if len(salida) >= 30:
        return salida
    if isinstance(obj, dict):
        for k, v in obj.items():
            clave = f'{prefijo}{k}'
            if isinstance(v, (dict, list)):
                if profundidad > 0:
                    _aplanar(v, clave + '.', profundidad - 1, salida)
            elif v not in (None, '', []):
                salida.append((clave, _corta(v)))
            if len(salida) >= 30:
                break
    elif isinstance(obj, list):
        for idx, v in enumerate(obj[:5]):
            clave = f'{prefijo}[{idx}]'
            if isinstance(v, (dict, list)):
                if profundidad > 0:
                    _aplanar(v, clave + '.', profundidad - 1, salida)
            else:
                salida.append((clave, _corta(v)))
            if len(salida) >= 30:
                break
    return salida


def construir_items(resultados):
    """Transforma los resultados crudos en filas listas para el informe."""
    items = []
    for r in resultados:
        s = r['servicio']
        res = r['resultado']
        respuesta = res.get('respuesta')
        es_json = res.get('respuesta_es_json', False)

        campos = []
        if es_json and isinstance(respuesta, (dict, list)):
            campos = _aplanar(respuesta)[:15]

        if isinstance(respuesta, (dict, list)):
            texto = json.dumps(respuesta, indent=2, ensure_ascii=False)
        else:
            texto = '' if respuesta is None else str(respuesta)

        items.append({
            'nombre': s.nombre,
            'categoria': s.get_categoria_display(),
            'ok': bool(res.get('ok')),
            'status': res.get('status_code'),
            'duracion_ms': res.get('duracion_ms'),
            'error': res.get('error'),
            'campos': campos,
            'respuesta_texto': texto[:8000],
            'tiene_respuesta': bool(campos or texto),
        })
    # Primero los que respondieron OK, luego por nombre.
    items.sort(key=lambda i: (not i['ok'], i['nombre'].lower()))
    return items
