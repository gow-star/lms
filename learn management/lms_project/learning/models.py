# learning/models.py
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.urls import reverse

User = settings.AUTH_USER_MODEL

class UserProfile(models.Model):
    USER_TYPE_CHOICES = (('admin', 'Admin'), ('student', 'Student'))
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    user_type = models.CharField(max_length=10, choices=USER_TYPE_CHOICES, default='student')
    avatar = models.ImageField(upload_to='profiles/', null=True, blank=True)

    def __str__(self):
        # safe access in case user is not available for some reason
        uname = getattr(self.user, 'username', 'Unknown')
        return f"{uname} ({self.user_type})"


class Course(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    description = models.TextField()
    thumbnail = models.ImageField(upload_to='course_thumbnails/', null=True, blank=True)
    price = models.DecimalField(max_digits=9, decimal_places=2, default=0.0)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    def get_absolute_url(self):
        return reverse('learning:course_detail', kwargs={'slug': self.slug})

    def __str__(self):
        return self.title


class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='modules')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ('order',)

    def __str__(self):
        return f"{self.course.title} - {self.title}"


class Lecture(models.Model):
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name='lectures')
    title = models.CharField(max_length=255)
    video = models.FileField(upload_to='lectures/videos/', null=True, blank=True)
    content = models.TextField(blank=True)  # HTML or notes
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ('order',)

    def __str__(self):
        return f"{self.module.title} - {self.title}"


class Enrollment(models.Model):
    # changed related_name to 'enrollments' to avoid clash with Payment.related_name
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='enrollments',  # <-- distinct name
        null=True, blank=True         # keep nullable to avoid interactive migration prompts
    )
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='enrollments')
    enrolled_at = models.DateTimeField(default=timezone.now)
    completed = models.BooleanField(default=False)
    progress = models.FloatField(default=0.0)  # 0-100 percentage

    class Meta:
        unique_together = ('student', 'course')

    def __str__(self):
        student_name = getattr(self.student, 'username', 'Unknown')
        course_title = getattr(self.course, 'title', 'Unknown Course')
        return f"{student_name} -> {course_title}"


class LectureProgress(models.Model):
    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name='lecture_progress')
    lecture = models.ForeignKey(Lecture, on_delete=models.CASCADE)
    completed = models.BooleanField(default=False)
    watched_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('enrollment', 'lecture')

    def __str__(self):
        student_name = getattr(self.enrollment.student, 'username', 'Unknown')
        return f"{student_name} - {self.lecture.title} - {self.completed}"


class Review(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(default=5)  # 1-5
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('student', 'course')

    def __str__(self):
        student_name = getattr(self.student, 'username', 'Unknown')
        return f"{self.course.title} - {student_name} ({self.rating})"


class Payment(models.Model):
    PAYMENT_STATUS = (('created', 'Created'), ('paid', 'Paid'), ('failed', 'Failed'), ('refunded', 'Refunded'))
    # Payment keeps related_name 'payments'
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='payments')
    course = models.ForeignKey(Course, on_delete=models.SET_NULL, null=True, blank=True)
    razorpay_order_id = models.CharField(max_length=255, blank=True, null=True)
    razorpay_payment_id = models.CharField(max_length=255, blank=True, null=True)
    razorpay_signature = models.CharField(max_length=255, blank=True, null=True)
    amount = models.DecimalField(max_digits=9, decimal_places=2)
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='created')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        student_name = getattr(self.student, 'username', 'Unknown')
        return f"{student_name} - {self.amount} - {self.status}"
