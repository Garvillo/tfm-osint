from django.urls import path

from . import views

app_name = 'servicios'

urlpatterns = [
    path('', views.lista, name='lista'),
    path('buscar/', views.buscar_view, name='buscar'),
    path('buscar/informe/', views.descargar_informe, name='descargar_informe'),
    path('historico/', views.historico, name='historico'),
    path('historico/<int:pk>/', views.ver_busqueda, name='ver_busqueda'),
    path('historico/<int:pk>/raw/', views.raw_busqueda, name='raw_busqueda'),
    path('historico/<int:pk>/descargar/', views.descargar_busqueda, name='descargar_busqueda'),
    path('historico/<int:pk>/eliminar/', views.eliminar_busqueda, name='eliminar_busqueda'),
    path('nuevo/', views.crear, name='crear'),
    path('<int:pk>/editar/', views.editar, name='editar'),
    path('<int:pk>/eliminar/', views.eliminar, name='eliminar'),
    path('<int:pk>/estado/', views.toggle_activo, name='toggle_activo'),
    path('<int:pk>/probar/', views.probar, name='probar'),
]
