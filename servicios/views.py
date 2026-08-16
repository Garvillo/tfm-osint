import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.clickjacking import xframe_options_sameorigin

from .busqueda import (
    ETIQUETAS_TIPO,
    buscar,
    construir_items,
    detectar_tipo,
    servicios_para,
)
from .cliente import ErrorPeticion, ejecutar
from .forms import ServicioAPIForm
from .models import Busqueda, ServicioAPI


# ---------------------------------------------------------------------------
# Interfaz web en Django templates.
# ---------------------------------------------------------------------------
def _guardar_resultado_test(servicio, resultado):
    """Persiste el veredicto de una prueba en el propio servicio.

    Si la prueba falla, el servicio se desactiva automáticamente para que no
    entre en las búsquedas posteriores.
    """
    servicio.ultimo_test = timezone.now()
    servicio.ultimo_test_ok = bool(resultado.get('ok'))
    servicio.ultimo_test_status = resultado.get('status_code')
    servicio.ultimo_test_detalle = (
        resultado.get('error') or f'HTTP {resultado.get("status_code")}'
    )[:300]
    campos = ['ultimo_test', 'ultimo_test_ok', 'ultimo_test_status', 'ultimo_test_detalle']
    if not servicio.ultimo_test_ok:
        servicio.activo = False
        campos.append('activo')
    servicio.save(update_fields=campos)


def _formatear_peticion(p):
    """Convierte la receta de la petición en texto legible para mostrarla."""
    lineas = [f'{p["metodo"]} {p["url"]}']
    if p.get('auth'):
        lineas.append(f'auth: {p["auth"]}')
    if p.get('params'):
        lineas.append('query: ' + json.dumps(p['params'], ensure_ascii=False))
    if p.get('headers'):
        lineas.append('headers: ' + json.dumps(p['headers'], ensure_ascii=False))
    if p.get('body'):
        lineas.append(f'body ({p["formato_body"]}): '
                      + json.dumps(p['body'], ensure_ascii=False))
    return '\n'.join(lineas)


@login_required
def lista(request):
    servicios = ServicioAPI.objects.all()
    return render(request, 'servicios/lista.html', {'servicios': servicios})


@login_required
def crear(request):
    return _formulario(request, None)


@login_required
def editar(request, pk):
    return _formulario(request, get_object_or_404(ServicioAPI, pk=pk))


def _formulario(request, servicio):
    """Alta y edición comparten formulario. Los campos escalares van por
    ModelForm; `inputs` y `parametros_fijos` llegan como JSON en campos ocultos."""
    form = ServicioAPIForm(request.POST or None, instance=servicio)

    # Datos de las secciones dinámicas para prerrellenar (edición) o conservar.
    fijos = servicio.parametros_fijos if servicio else []
    inputs = servicio.inputs if servicio else []
    if request.method == 'POST':
        try:
            fijos = json.loads(request.POST.get('parametros_fijos_json') or '[]')
            inputs = json.loads(request.POST.get('inputs_json') or '[]')
        except json.JSONDecodeError:
            fijos, inputs = [], []

    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.parametros_fijos = fijos
        obj.inputs = inputs
        obj.save()  # save() deriva tipos_input a partir de inputs
        messages.success(request, f'Servicio «{obj.nombre}» guardado.')
        return redirect('servicios:lista')

    return render(request, 'servicios/form.html', {
        'form': form,
        'servicio': servicio,
        'fijos_data': fijos,
        'inputs_data': inputs,
    })


@login_required
def eliminar(request, pk):
    servicio = get_object_or_404(ServicioAPI, pk=pk)
    if request.method == 'POST':
        nombre = servicio.nombre
        servicio.delete()
        messages.success(request, f'Servicio «{nombre}» eliminado.')
    return redirect('servicios:lista')


@login_required
def toggle_activo(request, pk):
    """Alterna activo/inactivo. No permite activar si la última prueba falló."""
    servicio = get_object_or_404(ServicioAPI, pk=pk)
    if request.method == 'POST':
        if not servicio.activo and servicio.test_fallido:
            messages.error(
                request,
                f'«{servicio.nombre}» no se puede activar: la última prueba falló.',
            )
        else:
            servicio.activo = not servicio.activo
            servicio.save(update_fields=['activo'])
            estado = 'activado' if servicio.activo else 'desactivado'
            messages.success(request, f'«{servicio.nombre}» {estado}.')
    return redirect('servicios:lista')


@login_required
def probar(request, pk):
    servicio = get_object_or_404(ServicioAPI, pk=pk)
    tipos = servicio.tipos_input or []
    tipo = request.POST.get('tipo') or (tipos[0] if tipos else '')
    valor = request.POST.get('valor', '')
    resultado = None

    if request.method == 'POST' and tipo and valor:
        try:
            resultado = ejecutar(servicio, tipo, valor, timeout=servicio.timeout)
        except ErrorPeticion as exc:
            messages.error(request, str(exc))
        else:
            _guardar_resultado_test(servicio, resultado)
            if not resultado.get('ok'):
                messages.warning(
                    request, f'La prueba falló; «{servicio.nombre}» se ha desactivado.'
                )
            resultado['peticion_texto'] = _formatear_peticion(resultado['peticion'])
            if resultado.get('error'):
                resultado['respuesta_texto'] = resultado['error']
            elif resultado.get('respuesta_es_json'):
                resultado['respuesta_texto'] = json.dumps(
                    resultado['respuesta'], indent=2, ensure_ascii=False
                )
            else:
                resultado['respuesta_texto'] = str(resultado.get('respuesta', ''))

    return render(request, 'servicios/probar.html', {
        'servicio': servicio,
        'tipos': tipos,
        'tipo': tipo,
        'valor': valor,
        'resultado': resultado,
    })


# ---------------------------------------------------------------------------
# Fase 2: búsqueda OSINT (fan-out por tipo de input + informe resumido).
# ---------------------------------------------------------------------------
def _contexto_busqueda(request):
    """Ejecuta la búsqueda y arma el contexto compartido por la página y el
    informe descargable. Devuelve None si no hay valor que buscar."""
    valor = request.GET.get('valor', '').strip()
    if not valor:
        return None

    tipo = request.GET.get('tipo', '').strip() or detectar_tipo(valor)
    items = construir_items(buscar(tipo, valor))
    return {
        'valor': valor,
        'tipo': tipo,
        'tipo_label': ETIQUETAS_TIPO.get(tipo, tipo),
        'items': items,
        'total': len(items),
        'n_ok': sum(1 for i in items if i['ok']),
        'generado': timezone.now(),
    }


@login_required
def buscar_view(request):
    contexto = {
        'tipos_input': ServicioAPI.TIPOS_INPUT,
        'valor': request.GET.get('valor', '').strip(),
        'tipo_sel': request.GET.get('tipo', '').strip(),
    }
    datos = _contexto_busqueda(request)
    if datos is not None:
        contexto.update(datos)
        contexto['ejecutado'] = True
        # Cuántas fuentes activas hay para ese tipo (aunque no respondieran).
        contexto['sin_fuentes'] = len(servicios_para(datos['tipo'])) == 0
        # Política: toda búsqueda con resultados se guarda automáticamente en el
        # histórico (el informe ya está renderizado, no se reconsultan las APIs).
        if datos['total'] > 0:
            Busqueda.objects.create(
                usuario=request.user,
                valor=datos['valor'],
                tipo=datos['tipo'],
                html=render_to_string('servicios/informe.html', datos),
                n_ok=datos['n_ok'],
                total=datos['total'],
            )
            contexto['guardada'] = True
    return render(request, 'servicios/buscar.html', contexto)


# ---------------------------------------------------------------------------
# Histórico de búsquedas.
# ---------------------------------------------------------------------------
@login_required
def historico(request):
    busquedas = list(Busqueda.objects.select_related('usuario').all())
    for b in busquedas:
        b.tipo_label = ETIQUETAS_TIPO.get(b.tipo, b.tipo)
    return render(request, 'servicios/historico.html', {'busquedas': busquedas})


@login_required
def ver_busqueda(request, pk):
    b = get_object_or_404(Busqueda, pk=pk)
    b.tipo_label = ETIQUETAS_TIPO.get(b.tipo, b.tipo)
    return render(request, 'servicios/ver_busqueda.html', {'b': b})


@login_required
@xframe_options_sameorigin
def raw_busqueda(request, pk):
    """Sirve el HTML guardado (para incrustarlo en un iframe del mismo sitio)."""
    b = get_object_or_404(Busqueda, pk=pk)
    return HttpResponse(b.html, content_type='text/html; charset=utf-8')


@login_required
def descargar_busqueda(request, pk):
    b = get_object_or_404(Busqueda, pk=pk)
    nombre = f'informe_{b.tipo}_{slugify(b.valor) or "osint"}.html'
    resp = HttpResponse(b.html, content_type='text/html; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="{nombre}"'
    return resp


@login_required
def eliminar_busqueda(request, pk):
    b = get_object_or_404(Busqueda, pk=pk)
    if request.method == 'POST':
        b.delete()
        messages.success(request, 'Búsqueda eliminada del histórico.')
    return redirect('servicios:historico')


@login_required
def descargar_informe(request):
    datos = _contexto_busqueda(request)
    if datos is None:
        return redirect('servicios:buscar')
    html = render_to_string('servicios/informe.html', datos)
    nombre = f"informe_{datos['tipo']}_{slugify(datos['valor']) or 'osint'}.html"
    resp = HttpResponse(html, content_type='text/html; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="{nombre}"'
    return resp
