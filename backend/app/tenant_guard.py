from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from . import models


def resolve_establishment_id(
    current_user: models.User,
    requested_establishment_id: Optional[int] = None,
    require_for_super_admin: bool = False,
) -> Optional[int]:
    """
    Règle d'or SaaS : l'établissement provient toujours du token serveur,
    jamais d'un paramètre client non vérifié.
    - Pour admin/teacher/student/parent : retourne strictement current_user.establishment_id.
    - Pour super_admin : utilise requested_establishment_id s'il est fourni (sinon None = vue globale).
    """
    if current_user.role == "super_admin":
        if require_for_super_admin and requested_establishment_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Un établissement doit être sélectionné pour cette opération.",
            )
        return requested_establishment_id

    if (
        requested_establishment_id is not None
        and requested_establishment_id != current_user.establishment_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès interdit aux données d'un autre établissement.",
        )

    return current_user.establishment_id


def assert_same_establishment(
    resource_establishment_id: Optional[int],
    current_user: models.User,
) -> None:
    """
    Vérifie qu'une ressource lue/modifiée/supprimée par ID appartient bien
    à l'établissement de l'utilisateur. Retourne 404 pour masquer l'existence
    de la ressource aux autres établissements.
    """
    if current_user.role == "super_admin":
        return

    if resource_establishment_id != current_user.establishment_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ressource introuvable.",
        )


def get_authorized_student_ids(db: Session, current_user: models.User) -> Optional[list[int]]:
    """
    Retourne la liste des student_id autorisés pour l'utilisateur courant :
    - super_admin / admin : None (pas de restriction individuelle au sein de l'établissement)
    - student : uniquement son propre student.id
    - parent : uniquement les student.id de ses enfants
    - teacher : uniquement les student.id inscrits dans les classes où il enseigne
    """
    if current_user.role in ("super_admin", "admin"):
        return None

    if current_user.role == "student":
        student = (
            db.query(models.Student)
            .filter(
                models.Student.user_id == current_user.id,
                models.Student.establishment_id == current_user.establishment_id,
            )
            .first()
        )
        return [student.id] if student else []

    if current_user.role == "parent":
        parent = (
            db.query(models.Parent)
            .filter(
                models.Parent.user_id == current_user.id,
                models.Parent.establishment_id == current_user.establishment_id,
            )
            .first()
        )
        if not parent:
            return []
        students = (
            db.query(models.Student.id)
            .filter(
                models.Student.parent_id == parent.id,
                models.Student.establishment_id == current_user.establishment_id,
            )
            .all()
        )
        return [s.id for s in students]

    if current_user.role == "teacher":
        teacher = (
            db.query(models.Teacher)
            .filter(
                models.Teacher.user_id == current_user.id,
                models.Teacher.establishment_id == current_user.establishment_id,
            )
            .first()
        )
        if not teacher:
            return []

        # Classes où l'enseignant intervient (via emploi du temps, matières ou classe titulaire)
        class_ids = set()
        if hasattr(models, "Schedule"):
            sched_classes = (
                db.query(models.Schedule.class_id)
                .filter(models.Schedule.teacher_id == teacher.id)
                .all()
            )
            class_ids.update(c.class_id for c in sched_classes if c.class_id)

        if hasattr(models, "Subject") and hasattr(models.Subject, "teacher_id"):
            subj_classes = (
                db.query(models.Subject.class_id)
                .filter(models.Subject.teacher_id == teacher.id)
                .all()
            )
            class_ids.update(c.class_id for c in subj_classes if c.class_id)

        if hasattr(models, "SchoolClass") and hasattr(models.SchoolClass, "teacher_id"):
            main_classes = (
                db.query(models.SchoolClass.id)
                .filter(models.SchoolClass.teacher_id == teacher.id)
                .all()
            )
            class_ids.update(c.id for c in main_classes)

        if not class_ids:
            return []

        students = (
            db.query(models.Student.id)
            .filter(
                models.Student.class_id.in_(list(class_ids)),
                models.Student.establishment_id == current_user.establishment_id,
            )
            .all()
        )
        return [s.id for s in students]

    return []


def assert_teacher_can_manage(
    db: Session,
    current_user: models.User,
    class_id: Optional[int] = None,
    subject_id: Optional[int] = None,
) -> None:
    """
    Vérifie qu'un enseignant est bien autorisé à agir sur la classe et/ou la matière demandée.
    Les rôles admin et super_admin passent automatiquement (dans le respect de leur établissement).
    """
    if current_user.role in ("super_admin", "admin"):
        return

    if current_user.role != "teacher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Action réservée aux enseignants ou à l'administration.",
        )

    teacher = (
        db.query(models.Teacher)
        .filter(
            models.Teacher.user_id == current_user.id,
            models.Teacher.establishment_id == current_user.establishment_id,
        )
        .first()
    )
    if not teacher:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Profil enseignant introuvable dans cet établissement.",
        )

    if subject_id is not None and hasattr(models, "Subject"):
        subject = db.query(models.Subject).filter(models.Subject.id == subject_id).first()
        if not subject or subject.establishment_id != current_user.establishment_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Matière introuvable.")
        if hasattr(subject, "teacher_id") and subject.teacher_id and subject.teacher_id != teacher.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Vous n'êtes pas affecté à cette matière.",
            )

    if class_id is not None and hasattr(models, "SchoolClass"):
        school_class = db.query(models.SchoolClass).filter(models.SchoolClass.id == class_id).first()
        if not school_class or school_class.establishment_id != current_user.establishment_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classe introuvable.")