import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.conf import settings
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponse
from .forms import StudentRegisterForm, CourseForm, ModuleForm, LectureForm, ReviewForm
from .models import Course, Module, Lecture, Enrollment, LectureProgress, Review, Payment
from .decorators import admin_required, student_required
import razorpay
from django.utils import timezone
from django.db import models
from decimal import Decimal
from .forms import StudentRegisterForm, CourseForm, ModuleForm, LectureForm, ReviewForm
from .models import Course, Module, Lecture, Enrollment, LectureProgress, Review, Payment
from .decorators import admin_required, student_required

# ---------- Authentication ----------
def register_view(request):
    if request.method == 'POST':
        form = StudentRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            # create profile
            from .models import UserProfile
            UserProfile.objects.create(user=user, user_type='student')
            login(request, user)
            return redirect('learning:student_dashboard')
    else:
        form = StudentRegisterForm()
    return render(request, 'learning/auth/register.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        from django.contrib.auth import authenticate, login
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            profile = getattr(user, 'profile', None)
            if profile and profile.user_type == 'admin':
                return redirect('learning:admin_dashboard')
            return redirect('learning:student_dashboard')
        else:
            return render(request, 'learning/auth/login.html', {'error': 'Invalid credentials'})
    return render(request, 'learning/auth/login.html')


def logout_view(request):
    logout(request)
    return redirect('learning:home')


# ---------- Public / Home ----------
def home(request):
    courses = Course.objects.filter(is_published=True)
    return render(request, 'learning/home.html', {'courses': courses})


def course_list(request):
    courses = Course.objects.filter(is_published=True)
    return render(request, 'learning/student_panel/courses.html', {'courses': courses})


def course_detail(request, slug):
    course = get_object_or_404(Course, slug=slug, is_published=True)
    already_enrolled = False
    if request.user.is_authenticated:
        already_enrolled = Enrollment.objects.filter(student=request.user, course=course).exists()
    return render(request, 'learning/student_panel/course_detail.html', {
        'course': course,
        'already_enrolled': already_enrolled,
    })


# ---------- Student Dashboard ----------
@login_required
@student_required
def student_dashboard(request):
    enrollments = Enrollment.objects.filter(student=request.user).select_related('course')
    # compute completion for each
    data = []
    for enroll in enrollments:
        total = enroll.course.modules.aggregate(total_lectures=models.Count('lectures'))['total_lectures'] or 0
        completed = LectureProgress.objects.filter(enrollment=enroll, completed=True).count()
        percent = (completed / total * 100) if total else 0
        enroll.progress = percent
        enroll.save(update_fields=['progress'])
        data.append({'enroll': enroll, 'progress': percent})
    return render(request, 'learning/student_panel/dashboard.html', {'data': data})


@login_required
@student_required
def enroll_course(request, slug):
    course = get_object_or_404(Course, slug=slug, is_published=True)
    enrollment, created = Enrollment.objects.get_or_create(student=request.user, course=course)
    if created:
        # pre-create lecture progress entries (optional) as students start
        for module in course.modules.all():
            for lecture in module.lectures.all():
                LectureProgress.objects.get_or_create(enrollment=enrollment, lecture=lecture)
    return redirect('learning:course_learn', slug=course.slug)


@login_required
@student_required
def course_learn(request, slug):
    course = get_object_or_404(Course, slug=slug)
    enrollment = get_object_or_404(Enrollment, student=request.user, course=course)
    modules = course.modules.prefetch_related('lectures').all()
    return render(request, 'learning/student_panel/course_learn.html', {
        'course': course,
        'enrollment': enrollment,
        'modules': modules
    })


@login_required
@student_required
@require_POST
def mark_lecture_completed(request):
    """
    AJAX endpoint: receives JSON {'lecture_id': X} and marks progress, recomputes percentage.
    """
    payload = json.loads(request.body.decode('utf-8'))
    lecture_id = payload.get('lecture_id')
    try:
        lecture = Lecture.objects.get(id=lecture_id)
    except Lecture.DoesNotExist:
        return JsonResponse({'error': 'Lecture not found'}, status=404)
    enrollment = get_object_or_404(Enrollment, student=request.user, course=lecture.module.course)
    lp, _ = LectureProgress.objects.get_or_create(enrollment=enrollment, lecture=lecture)
    lp.completed = True
    lp.watched_at = timezone.now()
    lp.save()
    # recompute percent
    total = lecture.module.course.modules.aggregate(total_lectures=models.Count('lectures'))['total_lectures'] or 0
    completed = LectureProgress.objects.filter(enrollment=enrollment, completed=True).count()
    percent = (completed / total * 100) if total else 0
    enrollment.progress = percent
    enrollment.save(update_fields=['progress'])
    if percent >= 100:
        enrollment.completed = True
        enrollment.save(update_fields=['completed'])
    return JsonResponse({'progress': percent})


# ---------- Reviews ----------
@login_required
@student_required
def add_review(request, slug):
    course = get_object_or_404(Course, slug=slug)
    enrollment = Enrollment.objects.filter(student=request.user, course=course, completed=True).first()
    if not enrollment:
        return HttpResponseBadRequest("You can only review completed courses.")
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            rev = form.save(commit=False)
            rev.student = request.user
            rev.course = course
            rev.save()
            return redirect('learning:course_detail', slug=slug)
    else:
        form = ReviewForm()
    return render(request, 'learning/student_panel/add_review.html', {'form': form, 'course': course})


# ---------- Razorpay Payment ----------
@login_required
@student_required
def create_order(request, slug):
    course = get_object_or_404(Course, slug=slug, is_published=True)
    if course.price <= 0:
        # free course: enroll directly
        Enrollment.objects.get_or_create(student=request.user, course=course)
        return redirect('learning:course_learn', slug=slug)

    client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    amount_paisa = int(Decimal(course.price) * 100)
    DATA = {
        "amount": amount_paisa,
        "currency": "INR",
        "payment_capture": 1,
        "notes": {"course_id": str(course.id), "student": request.user.username}
    }
    order = client.order.create(data=DATA)
    payment = Payment.objects.create(
        student=request.user,
        course=course,
        razorpay_order_id=order['id'],
        amount=course.price,
        status='created'
    )
    # send order id to frontend to complete payment with Razorpay Checkout
    return JsonResponse({
        'order_id': order['id'],
        'amount': amount_paisa,
        'currency': 'INR',
        'key': settings.RAZORPAY_KEY_ID,
        'course_title': course.title,
    })


@require_POST
@login_required
@student_required
def verify_payment(request):
    """
    Expecting POST with: razorpay_payment_id, razorpay_order_id, razorpay_signature
    """
    data = request.POST
    payment_id = data.get('razorpay_payment_id')
    order_id = data.get('razorpay_order_id')
    signature = data.get('razorpay_signature')

    try:
        payment = Payment.objects.get(razorpay_order_id=order_id)
    except Payment.DoesNotExist:
        return JsonResponse({'error': 'Order not found'}, status=404)

    client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    params_dict = {
        'razorpay_order_id': order_id,
        'razorpay_payment_id': payment_id,
        'razorpay_signature': signature
    }
    try:
        client.utility.verify_payment_signature(params_dict)
    except Exception as e:
        payment.status = 'failed'
        payment.save()
        return JsonResponse({'error': 'Signature verification failed'}, status=400)

    # mark payment as paid
    payment.razorpay_payment_id = payment_id
    payment.razorpay_signature = signature
    payment.status = 'paid'
    payment.save()

    # enroll the student
    Enrollment.objects.get_or_create(student=request.user, course=payment.course)
    return JsonResponse({'status': 'success'})


# ---------- Admin views ----------
@login_required
@admin_required
def admin_dashboard(request):
    courses = Course.objects.all()
    payments = Payment.objects.order_by('-created_at')[:30]
    students_count = User.objects.filter(profile__user_type='student').count()
    return render(request, 'learning/admin_panel/dashboard.html', {
        'courses': courses, 'payments': payments, 'students_count': students_count
    })


@login_required
@admin_required
def admin_courses(request):
    courses = Course.objects.all()
    return render(request, 'learning/admin_panel/courses.html', {'courses': courses})


@login_required
@admin_required
def add_course(request):
    if request.method == 'POST':
        form = CourseForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('learning:admin_courses')
    else:
        form = CourseForm()
    return render(request, 'learning/admin_panel/add_course.html', {'form': form})


@login_required
@admin_required
def edit_course(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if request.method == 'POST':
        form = CourseForm(request.POST, request.FILES, instance=course)
        if form.is_valid():
            form.save()
            return redirect('learning:admin_courses')
    else:
        form = CourseForm(instance=course)
    return render(request, 'learning/admin_panel/edit_course.html', {'form': form, 'course': course})


@login_required
@admin_required
def delete_course(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if request.method == 'POST':
        course.delete()
        return redirect('learning:admin_courses')
    return render(request, 'learning/admin_panel/delete_course.html', {'course': course})


# add similar admin views for modules and lectures (omitted here for brevity)
# Add these imports at top if not present:
from django.contrib.auth import get_user_model
from django.views.decorators.http import require_http_methods

User = get_user_model()

# ----- ADMIN: Modules -----
@login_required
@admin_required
def admin_modules(request, course_pk):
    course = get_object_or_404(Course, pk=course_pk)
    modules = course.modules.all()
    return render(request, 'learning/admin_panel/modules.html', {'course': course, 'modules': modules})

@login_required
@admin_required
def add_module(request, course_pk):
    course = get_object_or_404(Course, pk=course_pk)
    if request.method == 'POST':
        form = ModuleForm(request.POST)
        if form.is_valid():
            mod = form.save(commit=False)
            mod.course = course
            mod.save()
            return redirect('learning:admin_modules', course_pk=course.pk)
    else:
        form = ModuleForm(initial={'course': course})
    return render(request, 'learning/admin_panel/add_module.html', {'form': form, 'course': course})

@login_required
@admin_required
def edit_module(request, pk):
    module = get_object_or_404(Module, pk=pk)
    if request.method == 'POST':
        form = ModuleForm(request.POST, instance=module)
        if form.is_valid():
            form.save()
            return redirect('learning:admin_modules', course_pk=module.course.pk)
    else:
        form = ModuleForm(instance=module)
    return render(request, 'learning/admin_panel/edit_module.html', {'form': form, 'module': module})

@login_required
@admin_required
def delete_module(request, pk):
    module = get_object_or_404(Module, pk=pk)
    course_pk = module.course.pk
    if request.method == 'POST':
        module.delete()
        return redirect('learning:admin_modules', course_pk=course_pk)
    return render(request, 'learning/admin_panel/delete_module.html', {'module': module})


# ----- ADMIN: Lectures -----
@login_required
@admin_required
def admin_lectures(request, module_pk):
    module = get_object_or_404(Module, pk=module_pk)
    lectures = module.lectures.all()
    return render(request, 'learning/admin_panel/lectures.html', {'module': module, 'lectures': lectures})

@login_required
@admin_required
def add_lecture(request, module_pk):
    module = get_object_or_404(Module, pk=module_pk)
    if request.method == 'POST':
        form = LectureForm(request.POST, request.FILES)
        if form.is_valid():
            lec = form.save(commit=False)
            lec.module = module
            lec.save()
            return redirect('learning:admin_lectures', module_pk=module.pk)
    else:
        form = LectureForm(initial={'module': module})
    return render(request, 'learning/admin_panel/add_lecture.html', {'form': form, 'module': module})

@login_required
@admin_required
def edit_lecture(request, pk):
    lecture = get_object_or_404(Lecture, pk=pk)
    if request.method == 'POST':
        form = LectureForm(request.POST, request.FILES, instance=lecture)
        if form.is_valid():
            form.save()
            return redirect('learning:admin_lectures', module_pk=lecture.module.pk)
    else:
        form = LectureForm(instance=lecture)
    return render(request, 'learning/admin_panel/edit_lecture.html', {'form': form, 'lecture': lecture})

@login_required
@admin_required
def delete_lecture(request, pk):
    lecture = get_object_or_404(Lecture, pk=pk)
    module_pk = lecture.module.pk
    if request.method == 'POST':
        lecture.delete()
        return redirect('learning:admin_lectures', module_pk=module_pk)
    return render(request, 'learning/admin_panel/delete_lecture.html', {'lecture': lecture})
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from .forms import ProfileForm, AvatarForm
from .models import Enrollment, Payment, Review

@login_required
def profile_view(request):
    user = request.user
    enrollments = Enrollment.objects.filter(student=user).select_related('course')
    payments = Payment.objects.filter(student=user).order_by('-created_at')[:10]
    reviews = Review.objects.filter(student=user).order_by('-created_at')[:10]
    return render(request, 'learning/student_panel/profile.html', {
        'enrollments': enrollments,
        'payments': payments,
        'reviews': reviews,
    })


@login_required
def edit_profile(request):
    user = request.user
    try:
        profile = user.profile
    except Exception:
        profile = None

    if request.method == 'POST':
        pform = ProfileForm(request.POST, instance=user)
        aform = AvatarForm(request.POST, request.FILES, instance=profile)
        if pform.is_valid() and aform.is_valid():
            pform.save()
            aform.save()
            return redirect('learning:profile')
    else:
        pform = ProfileForm(instance=user)
        aform = AvatarForm(instance=profile)

    return render(request, 'learning/student_panel/edit_profile.html', {
        'form': pform,
        'avatar_form': aform,
    })
