"""Validation shared by the study routes."""


def validate_quiz_count(count, default=5, minimum=1, maximum=20):
    if count in (None, ""):
        return default, None
    try:
        count = int(count)
    except (TypeError, ValueError, OverflowError):
        return None, "Quiz count must be a number"
    return max(minimum, min(count, maximum)), None


def validate_flashcard_rating(value, field_name="rating", minimum=0, maximum=5):
    try:
        rating = int(value)
    except (TypeError, ValueError, OverflowError):
        return None, f"{field_name} must be a number"
    if rating < minimum or rating > maximum:
        return None, f"{field_name} must be between {minimum} and {maximum}"
    return rating, None


def validate_extracted_text(text, max_length=None):
    if not isinstance(text, str) or not text.strip():
        return False, "No text found for session"
    if max_length and len(text) > max_length:
        return False, "Extracted text is too large"
    return True, None
