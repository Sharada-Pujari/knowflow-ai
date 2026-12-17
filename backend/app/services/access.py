"""Who can read a document. Filtering happens before any text is returned."""

from app.db.models import Document, User


def can_read_document(user: User, document: Document) -> bool:
    if user.role == "admin":
        return True
    if document.access_level == "internal":
        return True
    if document.access_level == "restricted":
        return user.department == document.department
    return False
