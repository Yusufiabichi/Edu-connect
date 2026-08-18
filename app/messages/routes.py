from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_, select

from app.extensions import db
from app.models import Message, User


messages_bp = Blueprint("messages", __name__, url_prefix="/messages")


@messages_bp.get("/")
@login_required
def inbox():
    users = db.session.scalars(
        select(User)
        .where(User.id != current_user.id, User.is_active.is_(True))
        .order_by(User.full_name)
    ).all()
    return render_template("messages/inbox.html", users=users)


@messages_bp.get("/conversation/<int:user_id>")
@login_required
def conversation(user_id):
    other_user = message_recipient_or_404(user_id)
    messages = db.session.scalars(
        select(Message)
        .where(
            or_(
                (Message.sender_id == current_user.id) & (Message.recipient_id == other_user.id),
                (Message.sender_id == other_user.id) & (Message.recipient_id == current_user.id),
            )
        )
        .order_by(Message.sent_at.asc())
    ).all()
    unread_messages = [
        message
        for message in messages
        if message.sender_id == other_user.id and message.recipient_id == current_user.id
        and message.read_at is None
    ]
    if unread_messages:
        for message in unread_messages:
            message.read_at = datetime.utcnow()
        db.session.commit()
    return render_template("messages/conversation.html", other_user=other_user, messages=messages)


@messages_bp.post("/conversation/<int:user_id>")
@login_required
def send_message(user_id):
    other_user = message_recipient_or_404(user_id)
    body = request.form.get("content", "").strip()
    subject = request.form.get("subject", "").strip() or "Message"
    if not body:
        flash("Enter a message before sending.", "danger")
    elif len(subject) > 200:
        flash("The subject must be 200 characters or fewer.", "danger")
    else:
        db.session.add(
            Message(
                sender_id=current_user.id,
                recipient_id=other_user.id,
                subject=subject,
                body=body,
            )
        )
        db.session.commit()
        flash("Message sent.", "success")
    return redirect(url_for("messages.conversation", user_id=other_user.id))


def message_recipient_or_404(user_id):
    user = db.session.scalar(
        select(User).where(User.id == user_id, User.is_active.is_(True), User.id != current_user.id)
    )
    if user is None:
        abort(404)
    return user
