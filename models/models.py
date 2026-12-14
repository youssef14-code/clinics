from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import ForeignKeyConstraint, PrimaryKeyConstraint

db = SQLAlchemy()


class Platform(db.Model):
    __tablename__ = 'platforms'

    id = db.Column(db.Integer, primary_key=True)  # Incremental ID for the platform
    name = db.Column(db.String(100), nullable=False)  # Name of the platform (e.g., Facebook, WhatsApp)

    # Relationships
    pages = db.relationship('Page', backref='platform', lazy=True, cascade="all, delete-orphan")


# Composite primary key for page_id and platform_id
class Page(db.Model):
    __tablename__ = 'pages'
    __table_args__ = (
        PrimaryKeyConstraint('page_id', 'platform_id'),
    )

    page_id = db.Column(db.String(100), nullable=False)  # Page ID used to identify the page (from Facebook Developer)
    token = db.Column(db.Text, nullable=False)  # Access token for page permissions (from Facebook Developer)
    platform_id = db.Column(db.Integer, db.ForeignKey('platforms.id'), nullable=False)  # Foreign Key linking to Platform

    # Relationships
    clients = db.relationship('Client', backref='page', lazy=True, cascade="all, delete-orphan")


# Composite primary key for sender_id, page_id, and platform_id
class Client(db.Model):
    __tablename__ = 'clients'
    __table_args__ = (
        PrimaryKeyConstraint('sender_id', 'page_id', 'platform_id'),
        ForeignKeyConstraint(
            ['page_id', 'platform_id'],
            ['pages.page_id', 'pages.platform_id']
        ),
    )

    sender_id = db.Column(db.String(100), nullable=False)  # Sender ID received from Facebook or WAHA request
    page_id = db.Column(db.String(100), nullable=False)  # Foreign Key linking to Page
    platform_id = db.Column(db.Integer, nullable=False)  # Foreign Key linking to Platform
    summary = db.Column(db.Text, nullable=True)  # Chat summary (used for agent memory)
    last_bot_reply = db.Column(db.Text, nullable=True)  # Last bot reply (used for agent memory)
    chat_history = db.Column(db.JSON, nullable=False, default=list)  # Chat history containing the last 7 pairs of messages and timestamps (used for agent memory)