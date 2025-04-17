from django.db import models
from django.core.validators import RegexValidator, validate_email
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
import random
from django.utils.timezone import now

from datetime import timedelta
from django.utils import timezone
import random
# Create your models here.


class People(models.Model):
    GENDER_CHOICES = [
        ("Male", "Male"),
        ("Female", "Female"),
        ("Other", "Other"),
    ]

    user_id = models.OneToOneField(User, on_delete=models.CASCADE)

    # Enhanced email validation
    email = models.EmailField(
        unique=True,
        validators=[
            RegexValidator(
                regex=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$",
                message="Enter a valid email address (e.g., example@domain.com)",
            )
        ],
    )

    firstname = models.CharField(max_length=50)
    lastname = models.CharField(max_length=50)

    # Enhanced phone validation
    phone_regex = RegexValidator(
        regex=r"^\+?1?\d{9,15}$",
        message="Phone number must be entered in the format: '+999999999'. Up to 15 digits allowed.",
    )
    phone = models.CharField(
        validators=[phone_regex],
        max_length=17,
        blank=False,  # Changed from blank=True to enforce required field
        null=False,
        help_text="Format: +999999999 (up to 15 digits)",
    )

    # Sponsor phone validators
    sponsor_phone_regex = RegexValidator(
        regex=r"^\+?1?\d{9,15}$",
        message="Sponsor phone must be in the format: '+999999999'.",
    )
    sponsor_phone1 = models.CharField(
        validators=[sponsor_phone_regex], max_length=17, null=True, blank=True
    )
    sponsor_phone2 = models.CharField(
        validators=[sponsor_phone_regex], max_length=17, null=True, blank=True
    )

    # Rest of your fields remain the same...
    address = models.CharField(max_length=150)
    country = models.CharField(max_length=50)
    city = models.CharField(max_length=50)
    state = models.CharField(max_length=50)
    dob = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=10, choices=GENDER_CHOICES, null=True, blank=True
    )
    sponsor_name = models.CharField(max_length=100, null=True, blank=True)
    sponsor_contact = models.CharField(max_length=100, null=True, blank=True)
    sponsor_address = models.CharField(max_length=200, null=True, blank=True)
    profile_pic = models.ImageField(upload_to="profile_pics/", null=True, blank=True)
    is_active = models.BooleanField(default=False)

    def clean(self):
        """Additional model-wide validation"""
        super().clean()

        # Validate email format
        try:
            validate_email(self.email)
        except ValidationError as e:
            raise ValidationError({"email": e.message})

        # Ensure email matches user's email if user exists
        if self.user_id and self.email != self.user_id.email:
            raise ValidationError(
                {"email": "Candidate email must match user account email"}
            )

    def __str__(self):
        return f"{self.firstname} {self.lastname}"

    def get_full_name(self):
        return f"{self.firstname} {self.lastname}"


class Staff(models.Model):
    GENDER_CHOICES = [
        ("Male", "Male"),
        ("Female", "Female"),
        ("Other", "Other"),
    ]

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="staff_profile"
    )
    gender = models.CharField(
        max_length=10, choices=GENDER_CHOICES, null=True, blank=True
    )
    email = models.EmailField(
        unique=True,
        validators=[
            RegexValidator(
                regex=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$",
                message="Enter a valid email address",
            )
        ],
    )
    firstname = models.CharField(max_length=50)
    lastname = models.CharField(max_length=50)
    department = models.CharField(max_length=100)
    position = models.CharField(max_length=100)
    otp = models.CharField(max_length=6, null=True, blank=True)
    otp_expiry = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["email"], name="unique_staff_email"),
        ]

    class Meta:
        indexes = [
            models.Index(fields=['otp']),
            models.Index(fields=['otp_expiry']),
        ]
        
    def save(self, *args, **kwargs):
        # Ensure email matches user email
        if self.user and self.email != self.user.email:
            self.email = self.user.email
        super().save(*args, **kwargs)

    # @receiver(post_save, sender=User)
    # def update_profile_email(sender, instance, **kwargs):
    #     if hasattr(instance, 'staff_profile'):
    #         instance.staff_profile.email = instance.email
    #         instance.staff_profile.save()
    #     if hasattr(instance, 'ict_profile'):
    #         instance.ict_profile.email = instance.email
    #         instance.ict_profile.save()
    def generate_otp(self):
        self.otp = str(random.randint(100000, 999999))
        self.otp_expiry = timezone.now() + timedelta(minutes=30)
        self.save()
        return self.otp

    # In both Staff and ICT models
    def verify_otp(self, otp):
        """Verify OTP with proper null checks"""
        if not self.otp or not self.otp_expiry:
            return False
            
        if timezone.now() > self.otp_expiry:
            return False
            
        if self.otp == otp:
            self.otp = None
            self.otp_expiry = None
            self.save()
            return True
            
        return False

    def __str__(self):
        return f"{self.firstname} {self.lastname} ({self.position})"


class ICT(models.Model):
    GENDER_CHOICES = [
        ("Male", "Male"),
        ("Female", "Female"),
        ("Other", "Other"),
    ]
    gender = models.CharField(
        max_length=10, choices=GENDER_CHOICES, null=True, blank=True
    )
    # Enhanced email validation
    email = models.EmailField(
        unique=True,
        validators=[
            RegexValidator(
                regex=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$",
                message="Enter a valid email address (e.g., example@domain.com)",
            )
        ],
    )

    firstname = models.CharField(max_length=50)
    lastname = models.CharField(max_length=50)
    position = models.CharField(max_length=100)
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    otp = models.CharField(max_length=6, null=True, blank=True)
    otp_expiry = models.DateTimeField(null=True, blank=True)

    def generate_otp(self):
        self.otp = str(random.randint(100000, 999999))
        self.otp_expiry = timezone.now() + timedelta(minutes=30)
        self.save()
        return self.otp
    class Meta:
        indexes = [
            models.Index(fields=['otp']),
            models.Index(fields=['otp_expiry']),
        ]
    # In both Staff and ICT models
    def verify_otp(self, otp):
        """Verify OTP with proper null checks"""
        if not self.otp or not self.otp_expiry:
            return False
            
        if timezone.now() > self.otp_expiry:
            return False
            
        if self.otp == otp:
            self.otp = None
            self.otp_expiry = None
            self.save()
            return True
            
        return False


class Location(models.Model):
    name = models.CharField(max_length=100)
    Decription = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15, blank=True, null=True)
    date_created = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)


class Attendance(models.Model):
    date = models.CharField(max_length=100)
    time_in = models.CharField(max_length=100)
    time_out = models.EmailField(unique=True)
    location = models.ForeignKey(
        Location, on_delete=models.CASCADE, related_name="location_of_attendance"
    )
    purpose = models.ForeignKey(
        Location, on_delete=models.CASCADE, related_name="purpose_of_attendance"
    )

    date_created = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)
