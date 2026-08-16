from django import forms

from .models import ServicioAPI


class ServicioAPIForm(forms.ModelForm):
    """Campos escalares del servicio. Las estructuras dinámicas (`inputs` y
    `parametros_fijos`) se envían aparte como JSON y las procesa la vista."""

    class Meta:
        model = ServicioAPI
        fields = [
            'nombre', 'descripcion', 'url_base', 'endpoint', 'url_documentacion',
            'web_proveedor', 'metodo_http', 'formato_body', 'timeout', 'api_key', 'metodo_auth',
            'nombre_parametro_auth', 'categoria', 'descripcion_output',
            'notas_uso', 'activo',
        ]
        widgets = {
            'descripcion': forms.Textarea(attrs={'rows': 2}),
            'descripcion_output': forms.Textarea(attrs={'rows': 2}),
            'notas_uso': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Clases Bootstrap según el tipo de widget.
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs['class'] = 'form-check-input'
            elif isinstance(widget, forms.Select):
                widget.attrs['class'] = 'form-select'
            else:
                widget.attrs.setdefault('class', 'form-control')
