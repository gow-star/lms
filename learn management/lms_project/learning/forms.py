from django import forms
from django.contrib.auth import get_user_model
from .models import Course, Module, Lecture, Review
from django.contrib.auth.forms import UserCreationForm

User = get_user_model()

class StudentRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ('title', 'slug', 'description', 'thumbnail', 'price', 'is_published')


class ModuleForm(forms.ModelForm):
    class Meta:
        model = Module
        fields = ('course', 'title', 'description', 'order')


class LectureForm(forms.ModelForm):
    class Meta:
        model = Lecture
        fields = ('module', 'title', 'video', 'content', 'duration_seconds', 'order')


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ('rating', 'comment')
from django import forms
from django.contrib.auth import get_user_model

User = get_user_model()

class ProfileForm(forms.ModelForm):
    first_name = forms.CharField(required=False)
    last_name = forms.CharField(required=False)
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email')
# learning/forms.py  — ADD THIS

from django import forms
from .models import UserProfile

class AvatarForm(forms.ModelForm):
    """
    Simple form to edit the UserProfile.avatar field.
    Used together with ProfileForm in the edit_profile view.
    """
    class Meta:
        model = UserProfile
        fields = ('avatar',)
