from django.db.models import Sum
from rest_framework import serializers
from .models import Instructor, Course, Lesson, Enrollment

class InstructorSerializer(serializers.ModelSerializer):
    total_courses = serializers.SerializerMethodField()
    total_students = serializers.SerializerMethodField()
    experience_level = serializers.SerializerMethodField()

    class Meta:
        model = Instructor
        fields = ['total_courses', 'total_students', "experience_level", 'expertise', 'user', 'bio', 'years_experience', 'rating']

    def get_total_courses(self, obj):
        return Course.objects.filter(instructor=obj).count()

    def get_total_students(self, obj):
        return Enrollment.objects.filter(course__instructor=obj).values('student').distinct().count()

    def get_experience_level(self, obj):
        if obj.years_experience < 2:
            return "Novice"
        elif 2 <= obj.years_experience <= 5:
            return "Experienced"
        else:
            return "Expert"

    def validate_rating(self, value):
        if not (0 <= value <= 5):
            raise serializers.ValidationError("Rating must be between 0 and 5.")
        return value
    

class LessonSerializer(serializers.ModelSerializer):
    is_accessible = serializers.SerializerMethodField()
    formatted_duration = serializers.SerializerMethodField()
    estimated_read_time = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields =['years_experience', 'formatted_duration', 'estimated_read_time', 'course', 'title', 'description', 'content_type', 'video_file', 'document_file', 'video_duration', 'order', 'is_free' ] 

    def to_representation(self, instance):
        rep = super().to_representation(instance)
        if instance.content_type == 'video':
            rep['video_file'] = rep.get('video_file')
            rep['duration'] = rep.get('duration')
            rep.pop('document_file', None)
            rep.pop('estimated_read_time', None)
        elif instance.content_type == 'document':
            rep['document_file'] = rep.get('document_file')
            rep['estimated_read_time'] = rep.get('estimated_read_time')
            rep.pop('video_file', None)
            rep.pop('duration', None)
            rep.pop('formatted_duration', None)
        return rep

    def get_is_accessible(self, obj):
        request = self.context.get('request')
        if getattr(obj, 'is_free', False):
            return True
        if not request or not hasattr(request, 'user') or not request.user.is_authenticated:
            return False
        return Enrollment.objects.filter(
            course=obj.course,
            student=request.user
        ).exists()
    
    def get_formatted_duration(self, obj):
        if obj.content_type == 'video' and obj.duration:
            minutes, seconds = divmod(obj.duration, 60)
            parts = []
            if minutes:
                parts.append(f"{minutes} min")
            if seconds or not parts:
                parts.append(f"{seconds} sec")
            return " ".join(parts)
        return None
    

class CourseSerializer(serializers.Serializer):
    total_courses = serializers.SerializerMethodField()
    class Meta:
        model = Course
        fields = ['total_courses', 'title', 'description', 'instructor', 'difficulty', 'duration_hours',  'price', 'is_published', 'created_at', 'thumbnail']




class CourseListSerializer(serializers.ModelSerializer):
    instructor_name = serializers.CharField(source="instructor.user.username", read_only=True)
    lessons_count = serializers.SerializerMethodField()
    total_duration = serializers.SerializerMethodField()
    price_display = serializers.SerializerMethodField()
    enrollment_count = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            "id", "title", "description", "thumbnail", "difficulty",
            "price", "price_display", "duration_hours",
            "instructor_name", "lessons_count", "total_duration",
            "enrollment_count",
        ]

    def get_lessons_count(self, obj):
        return obj.lessons.count()

    def get_total_duration(self, obj):
        total_duration = obj.lessons.aggregate(total=Sum("video_duration"))["total"]
        if total_duration:
            minutes, seconds = divmod(int(total_duration.total_seconds()), 60)
            return f"{minutes} min {seconds} sec"
        return "0 min"

    def get_price_display(self, obj):
        return "Free" if obj.price == 0 else f"${obj.price:.2f}"

    def get_enrollment_count(self, obj):
        return Enrollment.objects.filter(course=obj).count()


class LessonSerializer(serializers.ModelSerializer):
    is_accessible = serializers.SerializerMethodField()
    formatted_duration = serializers.SerializerMethodField()
    estimated_read_time = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = [
            "id", "title", "description", "content_type",
            "video_file", "document_file", "video_duration",
            "order", "is_free",
            "is_accessible", "formatted_duration", "estimated_read_time",
        ]

    def get_is_accessible(self, obj):
        request = self.context.get("request")
        user = request.user if request else None

        if obj.is_free:
            return True
        if user and user.is_authenticated:
            return Enrollment.objects.filter(course=obj.course, student=user).exists()
        return False

    def get_formatted_duration(self, obj):
        if obj.content_type == "video" and obj.video_duration:
            total_seconds = int(obj.video_duration.total_seconds())
            minutes, seconds = divmod(total_seconds, 60)
            return f"{minutes} min {seconds} sec"
        return None

    def get_estimated_read_time(self, obj):
        if obj.content_type == "document" and obj.description:
            word_count = len(obj.description.split())
            minutes = max(1, word_count // 200)  
            return f"{minutes} min read"
        return None

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.content_type == "video":
            data.pop("document_file", None)
            data.pop("estimated_read_time", None)
        elif instance.content_type == "document":
            data.pop("video_file", None)
            data.pop("video_duration", None)
            data.pop("formatted_duration", None)
        else:  
            data.pop("video_file", None)
            data.pop("video_duration", None)
            data.pop("formatted_duration", None)
            data.pop("document_file", None)
            data.pop("estimated_read_time", None)
        return data


class CourseDetailSerializer(serializers.ModelSerializer):
    instructor_name = serializers.CharField(source="instructor.user.username", read_only=True)
    lessons = LessonSerializer(many=True, read_only=True)
    is_enrolled = serializers.SerializerMethodField()
    completion_percentage = serializers.SerializerMethodField()
    estimated_completion_time = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = [
            "id", "title", "description", "thumbnail", "difficulty",
            "price", "duration_hours", "is_published",
            "instructor_name", "created_at",
            "lessons", "is_enrolled", "completion_percentage", "estimated_completion_time",
        ]

    def get_is_enrolled(self, obj):
        request = self.context.get("request")
        user = request.user if request else None
        if user and user.is_authenticated:
            return Enrollment.objects.filter(course=obj, student=user).exists()
        return False

    def get_completion_percentage(self, obj):
        request = self.context.get("request")
        user = request.user if request else None
        if user and user.is_authenticated:
            enrollment = Enrollment.objects.filter(course=obj, student=user).first()
            if enrollment:
                return enrollment.progress_percentage
        return None

    def get_estimated_completion_time(self, obj):
        avg_daily_minutes = 30
        total_duration = obj.lessons.aggregate(total=Sum("video_duration"))["total"]
        if total_duration:
            total_minutes = int(total_duration.total_seconds() // 60)
            days_needed = max(1, total_minutes // avg_daily_minutes)
            return f"~{days_needed} days"
        return None
