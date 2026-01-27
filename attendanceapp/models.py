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
from django.db.models.signals import pre_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
User = get_user_model()


class Department(models.Model):
    """Academic department (e.g., Computer Science)"""

    name = models.CharField(max_length=200, unique=True)

    def __str__(self):
        return self.name


class Faculty(models.Model):
    """Academic faculty (e.g., Science & Technology)"""

    name = models.CharField(max_length=200, unique=True)

    def __str__(self):
        return self.name



class People(models.Model):
    GENDER_CHOICES = [
        ("Male", "Male"),
        ("Female", "Female"),
        ("Other", "Other"),
    ]
    department = models.ForeignKey(Department, on_delete=models.CASCADE)
    user = models.OneToOneField(  # Changed from user_id to user
        User, 
        on_delete=models.CASCADE, 
        related_name="people_profile"
    )
    barcode_id = models.CharField(
        max_length=100, 
        unique=True, 
        blank=True, 
        null=True,
        verbose_name="Barcode ID"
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
    session = models.ForeignKey(
        "Session",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="people_members",
    )
    firstname = models.CharField(max_length=50)
    lastname = models.CharField(max_length=50)
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE)
    date_created = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)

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
        if self.user and self.email != self.user.email:
            raise ValidationError(
                {"email": "Candidate email must match user account email"}
            )

    def __str__(self):
        return f"{self.firstname} {self.lastname} {self.barcode_id}"

    def get_full_name(self):
        return f"{self.firstname} {self.lastname}"



class Session(models.Model):
    year = models.IntegerField()
    session = models.CharField(max_length=50, unique=True)
    status = models.CharField(
        max_length=20,
        choices=[("active", "Active"), ("inactive", "Inactive")],
        default="inactive",
    )

    def __str__(self):
        return f"{self.session} ({self.status})"

    def save(self, *args, **kwargs):
        # Ensure only one active session at a time
        if self.status == "active":
            Session.objects.exclude(pk=self.pk).update(status="inactive")
        super().save(*args, **kwargs)


@receiver(pre_save, sender=Session)
def enforce_one_active_session(sender, instance, **kwargs):
    if instance.status == "active":
        # Deactivate any other active sessions (system-wide)
        Session.objects.exclude(pk=instance.pk).filter(status="active").update(
            status="inactive"
        )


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
    session = models.ForeignKey(
        Session,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ict_members",
    )
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="ict_profile"
    )
    otp_code = models.CharField(max_length=6, null=True, blank=True)
    otp_code_expiry = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user.get_full_name()} (ICT Staff)"

    def generate_otp(self):
        """Generate OTP code for login"""
        import random
        from django.utils import timezone
        from datetime import timedelta
        
        # Generate 6-digit OTP
        self.otp_code = str(random.randint(100000, 999999))
        # Set expiry to 30 minutes from now
        self.otp_code_expiry = timezone.now() + timedelta(minutes=30)
        self.save()
        
        print(f"Generated OTP for ICT {self.email}: {self.otp_code}")
        print(f"OTP expires at: {self.otp_code_expiry}")
        
        return self.otp_code

    def verify_otp(self, otp_code):
        """Verify OTP code"""
        from django.utils import timezone
        
        if not self.otp_code or not self.otp_code_expiry:
            return False
        
        if timezone.now() > self.otp_code_expiry:
            return False
        
        if self.otp_code == otp_code:
            # Clear OTP after successful verification
            self.otp_code = None
            self.otp_code_expiry = None
            self.save()
            return True
        
        return False

    # KEEP ONLY ONE Meta CLASS - Remove any duplicate
    class Meta:
        indexes = [
            models.Index(fields=["otp_code"]),  # CORRECT field name
            models.Index(fields=["otp_code_expiry"]),  # CORRECT field name
        ]


class Staff(models.Model):
    """Staff member model (teaching/non-teaching)"""

    GENDER_CHOICES = [
        ("Male", "Male"),
        ("Female", "Female"),
        ("Other", "Other"),
    ]

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="staff_profile"
    )
    session = models.ForeignKey(
        Session,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="staff_members",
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
    faculty = models.ForeignKey(
        "Faculty",
        on_delete=models.SET_NULL,
        null=True,
        related_name="staff_members",
    )
    department = models.ForeignKey(
        "Department",
        on_delete=models.SET_NULL,
        null=True,
        related_name="staff_members",
    )

    position = models.CharField(max_length=100)
    otp_code = models.CharField(max_length=6, null=True, blank=True)
    otp_code_expiry = models.DateTimeField(null=True, blank=True)
    is_teaching = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.firstname} {self.lastname} ({self.position})"

    def save(self, *args, **kwargs):
        """Handle empty department assignment"""
        if hasattr(self, "department_id") and self.department_id == "":
            self.department_id = None

        # Ensure email matches user email
        if self.user and self.email != self.user.email:
            self.email = self.user.email
        super().save(*args, **kwargs)

    def generate_otp(self):
        """Generate OTP code for login"""
        import random
        from django.utils import timezone
        from datetime import timedelta
        
        # Generate 6-digit OTP
        self.otp_code = str(random.randint(100000, 999999))
        # Set expiry to 30 minutes from now
        self.otp_code_expiry = timezone.now() + timedelta(minutes=30)
        self.save()
        
        print(f"Generated OTP for Staff {self.email}: {self.otp_code}")
        print(f"OTP expires at: {self.otp_code_expiry}")
        
        return self.otp_code
                          
    def verify_otp(self, otp_code):
        """Verify OTP code with detailed debugging"""
        from django.utils import timezone
        
        print(f"\n=== DEBUG: Staff.verify_otp() called ===")
        print(f"Entered OTP: '{otp_code}'")
        print(f"Stored OTP: '{self.otp_code}'")
        print(f"OTP expiry: {self.otp_code_expiry}")
        print(f"Current time: {timezone.now()}")
        
        # Check if OTP exists
        if not self.otp_code:
            print("ERROR: No OTP stored in profile")
            return False
        
        if not self.otp_code_expiry:
            print("ERROR: No OTP expiry stored")
            return False
        
        # Check if OTP is expired
        if timezone.now() > self.otp_code_expiry:
            print("ERROR: OTP expired")
            print(f"Current time: {timezone.now()}")
            print(f"Expiry time: {self.otp_code_expiry}")
            print(f"Difference: {timezone.now() - self.otp_code_expiry}")
            return False
        
        # Compare OTPs
        print(f"Comparing: entered='{otp_code}' vs stored='{self.otp_code}'")
        print(f"Are they equal? {self.otp_code == otp_code}")
        print(f"Type of entered: {type(otp_code)}, Type of stored: {type(self.otp_code)}")
        
        if self.otp_code == otp_code:
            print("SUCCESS: OTP matches!")
            # Clear OTP after successful verification
            self.otp_code = None
            self.otp_code_expiry = None
            self.save()
            return True
        
        print("ERROR: OTP does not match")
        return False
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["email"], name="unique_staff_email"),
        ]
        indexes = [
            models.Index(fields=["otp_code"]),  # CORRECT field name
            models.Index(fields=["otp_code_expiry"]),  # CORRECT field name
        ]
    

class Location(models.Model):
    """Physical location where attendance is taken"""

    name = models.CharField(max_length=100, unique=True)

    date_created = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        """Automatically set creator based on user role"""
        if not self.pk:  # Only on creation
            user = self.date_created
            if hasattr(user, "ict_profile"):
                self.created_by_ict = user.ict_profile
            elif hasattr(user, "staff_profile"):
                self.created_by_staff = user.staff_profile
        super().save(*args, **kwargs)


class Course(models.Model):
    """Academic course (e.g., CSC211 - Introduction to Chemistry)"""

    code = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=200)
    department = models.ForeignKey(Department, on_delete=models.CASCADE)
    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.code} - {self.title}"


class AttendanceEvent(models.Model):
    """An event where attendance will be taken"""

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True)
    location = models.ForeignKey(Location, on_delete=models.CASCADE)

    # Time fields
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()

    # Track creator type and reference
    creator_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="created_events"
    )
    creator_staff = models.ForeignKey(
        "Staff",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_events",
    )
    creator_ict = models.ForeignKey(
        "ICT",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_events",
    )

    session = models.ForeignKey(Session, on_delete=models.CASCADE)
    is_active = models.BooleanField(default=True)
    date_created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} at {self.location} ({self.start_time}) ({self.session.session} - {self.start_time.date()})"

    def clean(self):
        if self.end_time <= self.start_time:
            raise ValidationError("End time must be after start time")

    def save(self, *args, **kwargs):
        """Automatically set creator based on user role"""
        if not self.pk:  # Only on creation
            user = self.creator_user
            if hasattr(user, "ict_profile"):
                self.creator_ict = user.ict_profile
            elif hasattr(user, "staff_profile"):
                self.creator_staff = user.staff_profile
        super().save(*args, **kwargs)


class AttendanceRecord(models.Model):
    """Records of individuals attending events"""
    
    event = models.ForeignKey(
        AttendanceEvent, on_delete=models.CASCADE, related_name="records"
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    barcode_id = models.CharField(max_length=100)  # Required - this is what you scan
    time_in = models.DateTimeField(auto_now_add=True)
    time_out = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        unique_together = ("event", "user", "barcode_id")  # Prevent duplicate scans
        ordering = ["-time_in"]
    
    def __str__(self):
        return f"{self.user} ({self.barcode_id}) at {self.event}"
    