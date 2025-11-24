from django.urls import path
from . import views

app_name = 'learning'

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # student
    path('courses/', views.course_list, name='courses'),
    path('course/<slug:slug>/', views.course_detail, name='course_detail'),
    path('course/<slug:slug>/enroll/', views.enroll_course, name='enroll_course'),
    path('course/<slug:slug>/learn/', views.course_learn, name='course_learn'),
    path('ajax/mark-complete/', views.mark_lecture_completed, name='mark_lecture_completed'),
    path('course/<slug:slug>/review/', views.add_review, name='add_review'),

    # payments
    path('course/<slug:slug>/create-order/', views.create_order, name='create_order'),
    path('verify-payment/', views.verify_payment, name='verify_payment'),

    # dashboards
    path('student/dashboard/', views.student_dashboard, name='student_dashboard'),
    path('admin/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin/courses/', views.admin_courses, name='admin_courses'),
    path('admin/course/add/', views.add_course, name='add_course'),
    path('admin/course/<int:pk>/edit/', views.edit_course, name='edit_course'),
    path('admin/course/<int:pk>/delete/', views.delete_course, name='delete_course'),
# modules
path('admin/course/<int:course_pk>/modules/', views.admin_modules, name='admin_modules'),
path('admin/course/<int:course_pk>/module/add/', views.add_module, name='add_module'),
path('admin/module/<int:pk>/edit/', views.edit_module, name='edit_module'),
path('admin/module/<int:pk>/delete/', views.delete_module, name='delete_module'),

# lectures
path('admin/module/<int:module_pk>/lectures/', views.admin_lectures, name='admin_lectures'),
path('admin/module/<int:module_pk>/lecture/add/', views.add_lecture, name='add_lecture'),
path('admin/lecture/<int:pk>/edit/', views.edit_lecture, name='edit_lecture'),
path('admin/lecture/<int:pk>/delete/', views.delete_lecture, name='delete_lecture'),
]
